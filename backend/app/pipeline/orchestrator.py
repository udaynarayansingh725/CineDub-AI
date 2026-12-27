"""Chunked movie dubbing pipeline orchestrator.

Executes real processing stages without fake progress:
1. Extracting Audio (FFmpeg, lossless PCM from source without touching video)
2. Detecting Language & Transcribing Dialogues (chunked with overlap & retries)
3. Identifying Speakers (pyannote.audio or acoustic pause estimator)
4. Translating Dialogues (context-preserving LLM / translation API)
5. Generating AI Voices (ElevenLabs / Azure Speech / Edge Neural TTS)
6. Synchronizing Audio (FFmpeg atempo & timeline assembly)
7. Preserving Background & Mixing Audio (Demucs optional / FFmpeg fallback + loudnorm)
8. Generating Subtitles (SRT + VTT)
9. Rendering Final Movie (Original Video Quality Preservation Engine: -c:v copy first)
10. Validating Output (FFprobe resolution/FPS/duration/audio verification)
"""
from datetime import datetime, timezone
import logging
from pathlib import Path
import shutil
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.media.audio_processor import (
    check_audio_clipping,
    extract_full_audio,
    mix_dialogue_with_background,
    separate_background_audio,
    split_audio_into_chunks,
)
from app.media.ffprobe_inspector import inspect_media
from app.media.subtitle_generator import generate_srt, generate_vtt
from app.media.sync_engine import assemble_timeline_audio, fit_segment_to_duration
from app.media.video_preservation import render_final_movie, validate_output
from app.models import (
    DialogueSegment,
    ProcessingJob,
    Project,
    Speaker,
    Subtitle,
    UsageRecord,
    VideoFile,
)
from app.providers.base import TranscriptSegment
from app.providers.diarization import get_diarization_provider
from app.providers.stt import get_stt_provider
from app.providers.translation import get_translation_provider
from app.providers.tts import get_tts_provider
from app.storage import get_storage

logger = logging.getLogger("cinedub.pipeline")
settings = get_settings()


def _update_job(
    db: Session,
    job: ProcessingJob,
    stage: str,
    progress: float,
    status: Optional[str] = None,
    **kwargs,
) -> None:
    job.current_stage = stage
    job.progress_percent = round(max(0.0, min(100.0, progress)), 1)
    if status is not None:
        job.status = status
    for key, value in kwargs.items():
        setattr(job, key, value)
    db.commit()


def _is_cancelled(db: Session, job_id: str) -> bool:
    db.expire_all()
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    return job is None or job.status == "cancelled"


def run_dubbing_pipeline(job_id: str) -> None:
    """Execute the complete dubbing pipeline for a ProcessingJob."""
    db = SessionLocal()
    work_dir = Path(settings.temp_work_dir).resolve() / f"job_{job_id}"
    storage = get_storage()

    try:
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not job:
            logger.error("Job %s not found.", job_id)
            return
        if job.status == "cancelled":
            return

        project = db.query(Project).filter(Project.id == job.project_id).first()
        source_file = (
            db.query(VideoFile)
            .filter(VideoFile.project_id == job.project_id, VideoFile.kind == "source")
            .order_by(VideoFile.created_at.desc())
            .first()
        )
        if not project or not source_file:
            raise RuntimeError("Project or source video file is missing.")

        work_dir.mkdir(parents=True, exist_ok=True)
        project.status = "processing"
        job.started_at = datetime.now(timezone.utc)
        _update_job(db, job, "Extracting Audio", 5.0, status="running")

        # 1. Fetch source movie to local work path (no RAM buffering)
        source_ext = Path(source_file.original_filename).suffix or ".mp4"
        local_source = storage.get_local_path(
            source_file.storage_key,
            download_to=work_dir / f"source{source_ext}",
        )
        source_meta = inspect_media(local_source)
        if not source_meta.has_audio:
            raise RuntimeError("The uploaded video does not contain an audio stream to dub.")

        # 2. Extract original audio stream (video untouched)
        extracted_wav = work_dir / "original_audio.wav"
        extract_full_audio(local_source, extracted_wav, sample_rate=48000, channels=2)
        if _is_cancelled(db, job_id):
            return

        # 3. Split audio into overlapping chunks for long-movie processing
        chunks = split_audio_into_chunks(
            extracted_wav,
            work_dir / "chunks",
            total_duration=source_meta.duration_seconds,
            chunk_duration=settings.chunk_duration_seconds,
            overlap_seconds=settings.chunk_overlap_seconds,
        )
        job.total_chunks = len(chunks)
        job.completed_chunks = 0
        _update_job(db, job, "Detecting Language", 12.0)

        # 4. Transcribe each chunk with retry + checkpointing
        stt = get_stt_provider()
        diarizer = get_diarization_provider()
        detected_language = job.source_language
        all_segments: list[TranscriptSegment] = []
        checkpoint = dict(job.checkpoint_json or {})
        completed_chunk_map = dict(checkpoint.get("chunks", {}))

        _update_job(db, job, "Transcribing Dialogues", 18.0)
        for chunk in chunks:
            if _is_cancelled(db, job_id):
                return
            chunk_key = str(chunk.index)
            if chunk_key in completed_chunk_map:
                cached = completed_chunk_map[chunk_key]
                detected_language = detected_language or cached.get("language")
                for seg_d in cached.get("segments", []):
                    all_segments.append(TranscriptSegment(**seg_d))
                job.completed_chunks += 1
                continue

            last_err: Optional[Exception] = None
            result = None
            for attempt in range(1, settings.max_chunk_retries + 1):
                try:
                    result = stt.transcribe(chunk.wav_path, language_hint=detected_language)
                    break
                except Exception as exc:
                    last_err = exc
                    logger.warning("STT chunk %s attempt %s failed: %s", chunk.index, attempt, exc)
            if result is None:
                raise RuntimeError(f"Transcription failed on chunk {chunk.index}: {last_err}")

            if not detected_language:
                detected_language = result.language
                job.source_language = detected_language
                project.source_language_code = detected_language

            chunk_segments: list[TranscriptSegment] = []
            for seg in result.segments:
                abs_start = chunk.start_time + seg.start_time
                abs_end = chunk.start_time + seg.end_time
                # Deduplicate overlap boundary
                if abs_end <= chunk.effective_start or abs_start >= chunk.effective_end:
                    continue
                chunk_segments.append(
                    TranscriptSegment(
                        start_time=round(max(chunk.effective_start, abs_start), 3),
                        end_time=round(min(chunk.effective_end, abs_end), 3),
                        text=seg.text,
                    )
                )

            completed_chunk_map[chunk_key] = {
                "language": detected_language,
                "segments": [s.__dict__ for s in chunk_segments],
            }
            checkpoint["chunks"] = completed_chunk_map
            all_segments.extend(chunk_segments)
            job.completed_chunks += 1
            pct = 18.0 + (22.0 * (job.completed_chunks / max(1, len(chunks))))
            _update_job(db, job, "Transcribing Dialogues", pct, checkpoint_json=checkpoint)

        if not all_segments:
            raise RuntimeError("No dialogue speech was detected in the movie audio track.")

        # 5. Speaker identification
        _update_job(db, job, "Identifying Speakers", 44.0)
        all_segments = diarizer.diarize(extracted_wav, all_segments)
        if _is_cancelled(db, job_id):
            return

        # Persist speakers in DB
        speaker_map: dict[str, Speaker] = {}
        unique_labels = sorted({s.speaker_label or "SPEAKER_00" for s in all_segments})
        for idx, label in enumerate(unique_labels):
            spk = (
                db.query(Speaker)
                .filter(Speaker.project_id == project.id, Speaker.speaker_label == label)
                .first()
            )
            if not spk:
                spk = Speaker(
                    project_id=project.id,
                    speaker_label=label,
                    display_name=f"Character {idx + 1}",
                    gender_estimate="male" if idx % 2 == 0 else "female",
                )
                db.add(spk)
                db.flush()
            speaker_map[label] = spk
        db.commit()

        # 6. Translate dialogues in context batches
        _update_job(db, job, "Translating Dialogues", 52.0)
        translator = get_translation_provider()
        translated_texts: list[str] = []
        batch_size = 20
        prev_context = ""
        for i in range(0, len(all_segments), batch_size):
            if _is_cancelled(db, job_id):
                return
            batch = all_segments[i : i + batch_size]
            batch_out = translator.translate_batch(
                [s.text for s in batch],
                source_language=detected_language or "en",
                target_language=job.target_language,
                context=prev_context,
            )
            translated_texts.extend(batch_out)
            prev_context = " | ".join(s.text for s in batch[-3:])
            pct = 52.0 + (12.0 * (min(i + batch_size, len(all_segments)) / len(all_segments)))
            _update_job(db, job, "Translating Dialogues", pct)

        # Persist DialogueSegments
        db.query(DialogueSegment).filter(DialogueSegment.job_id == job.id).delete()
        db_segments: list[DialogueSegment] = []
        for idx, (seg, t_text) in enumerate(zip(all_segments, translated_texts)):
            spk = speaker_map.get(seg.speaker_label or "SPEAKER_00")
            ds = DialogueSegment(
                project_id=project.id,
                job_id=job.id,
                speaker_id=spk.id if spk else None,
                chunk_index=0,
                segment_index=idx,
                start_time=seg.start_time,
                end_time=seg.end_time,
                original_text=seg.text,
                translated_text=t_text,
            )
            db.add(ds)
            db_segments.append(ds)
        db.commit()

        # 7. Generate AI voices & fit each segment to its timestamp slot
        _update_job(db, job, "Generating AI Voices", 66.0)
        tts = get_tts_provider()
        voice_prefs = job.voice_preferences or {}
        tts_dir = work_dir / "tts"
        positioned_clips: list[tuple[float, Path]] = []

        for idx, (seg, t_text) in enumerate(zip(all_segments, translated_texts)):
            if _is_cancelled(db, job_id):
                return
            spk = speaker_map.get(seg.speaker_label or "SPEAKER_00")
            gender = spk.gender_estimate if spk else "neutral"
            preferred_voice = voice_prefs.get(seg.speaker_label or "") or voice_prefs.get("default")
            raw_clip = tts_dir / f"seg_{idx:05d}_raw.mp3"
            fit_clip = tts_dir / f"seg_{idx:05d}_fit.wav"
            tts.synthesize(
                text=t_text,
                output_path=raw_clip,
                language_code=job.target_language,
                voice_id=preferred_voice,
                gender=gender,
                speed=job.speech_speed,
            )
            slot_dur = max(0.3, seg.end_time - seg.start_time)
            fit_segment_to_duration(raw_clip, slot_dur, fit_clip, speech_speed=job.speech_speed)
            positioned_clips.append((seg.start_time, fit_clip))

            if idx % 5 == 0 or idx == len(all_segments) - 1:
                pct = 66.0 + (14.0 * ((idx + 1) / len(all_segments)))
                _update_job(db, job, "Generating AI Voices", pct)

        # 8. Synchronize dubbed timeline
        _update_job(db, job, "Synchronizing Audio", 82.0)
        dialogue_master = work_dir / "dialogue_master.wav"
        assemble_timeline_audio(positioned_clips, source_meta.duration_seconds, dialogue_master)

        # 9. Preserve background audio & mix
        _update_job(db, job, "Mixing Audio", 86.0)
        sep_method = "disabled"
        bg_wav: Optional[Path] = None
        if job.preserve_background_audio:
            bg_wav, sep_method = separate_background_audio(
                extracted_wav,
                work_dir,
                use_demucs=job.use_demucs or settings.enable_demucs,
            )
        final_mixed_wav = work_dir / "final_mixed.wav"
        mix_dialogue_with_background(
            dialogue_master,
            bg_wav,
            final_mixed_wav,
            preserve_background=job.preserve_background_audio,
        )
        clip_stats = check_audio_clipping(final_mixed_wav)

        # 10. Generate translated subtitles (SRT + VTT)
        seg_dicts = [
            {
                "start_time": s.start_time,
                "end_time": s.end_time,
                "original_text": s.original_text,
                "translated_text": s.translated_text,
            }
            for s in db_segments
        ]
        srt_text = generate_srt(seg_dicts)
        vtt_text = generate_vtt(seg_dicts)
        srt_path = work_dir / f"subtitles_{job.target_language}.srt"
        vtt_path = work_dir / f"subtitles_{job.target_language}.vtt"
        srt_path.write_text(srt_text, encoding="utf-8")
        vtt_path.write_text(vtt_text, encoding="utf-8")

        srt_key = f"projects/{project.id}/subtitles/{job.id}_{job.target_language}.srt"
        vtt_key = f"projects/{project.id}/subtitles/{job.id}_{job.target_language}.vtt"
        storage.put_local_file(srt_path, srt_key, "application/x-subrip")
        storage.put_local_file(vtt_path, vtt_key, "text/vtt")

        db.add(Subtitle(
            project_id=project.id,
            job_id=job.id,
            language_code=job.target_language,
            format="srt",
            storage_key=srt_key,
            content_preview=srt_text[:2000],
        ))
        db.add(Subtitle(
            project_id=project.id,
            job_id=job.id,
            language_code=job.target_language,
            format="vtt",
            storage_key=vtt_key,
            content_preview=vtt_text[:2000],
        ))
        db.commit()

        # 11. Render final movie with Original Video Quality Preservation Engine
        _update_job(db, job, "Rendering Final Movie", 92.0)
        output_mp4 = work_dir / f"{project.id}_{job.target_language}_dubbed.mp4"
        plan, src_meta, out_meta = render_final_movie(
            local_source,
            final_mixed_wav,
            output_mp4,
            quality_mode=job.quality_mode,
            subtitle_srt=srt_path,
        )

        # 12. Validate output BEFORE marking completed
        _update_job(db, job, "Validating Output", 97.0)
        validation = validate_output(src_meta, out_meta, plan)
        validation["audio_check"] = clip_stats
        validation["subtitle_count"] = len(seg_dicts)
        if not validation["passed"]:
            raise RuntimeError(f"Output validation failed: {validation}")

        # Persist output video in storage & DB
        out_stem = Path(source_file.original_filename).stem
        output_filename = f"{out_stem}_{job.target_language}_cinedub.mp4"
        output_key = f"projects/{project.id}/outputs/{job.id}_{output_filename}"
        output_size = storage.put_local_file(output_mp4, output_key, "video/mp4")

        db.add(VideoFile(
            project_id=project.id,
            kind="output",
            storage_key=output_key,
            original_filename=output_filename,
            mime_type="video/mp4",
            file_size_bytes=output_size,
            container_format=out_meta.container_format,
            video_codec=out_meta.video_codec,
            audio_codec=out_meta.audio_codec,
            pixel_format=out_meta.pixel_format,
            color_space=out_meta.color_space,
            color_primaries=out_meta.color_primaries,
            color_transfer=out_meta.color_transfer,
            width=out_meta.width,
            height=out_meta.height,
            fps=out_meta.fps,
            fps_rational=out_meta.fps_rational,
            aspect_ratio=out_meta.aspect_ratio,
            video_bitrate=out_meta.video_bitrate,
            audio_bitrate=out_meta.audio_bitrate,
            audio_sample_rate=out_meta.audio_sample_rate,
            audio_channels=out_meta.audio_channels,
            duration_seconds=out_meta.duration_seconds,
            stream_copied=plan.stream_copied,
            metadata_json=out_meta.to_dict(),
        ))

        db.add(UsageRecord(
            user_id=project.user_id,
            project_id=project.id,
            job_id=job.id,
            minutes_processed=round((source_meta.duration_seconds or 0.0) / 60.0, 2),
            storage_bytes_used=output_size,
            action="dubbing",
        ))

        job.provider_report = {
            "stt": stt.name,
            "diarization": diarizer.name,
            "translation": translator.name,
            "tts": tts.name,
            "background_separation": sep_method,
            "video_strategy": plan.strategy,
            "stream_copied": plan.stream_copied,
        }
        job.validation_report = validation
        job.completed_at = datetime.now(timezone.utc)
        project.status = "completed"
        project.target_language_code = job.target_language
        _update_job(db, job, "Completed", 100.0, status="completed")

    except Exception as exc:
        logger.exception("Dubbing job %s failed: %s", job_id, exc)
        db.rollback()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if job and job.status != "cancelled":
            job.status = "failed"
            job.current_stage = "Failed"
            job.error_message = str(exc)
            project = db.query(Project).filter(Project.id == job.project_id).first()
            if project:
                project.status = "failed"
            db.commit()
    finally:
        db.close()
        shutil.rmtree(work_dir, ignore_errors=True)
