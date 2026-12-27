"""Unit and integration tests for CineDub AI backend."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app
from app.media.ffprobe_inspector import MediaMetadata
from app.media.subtitle_generator import generate_srt, generate_vtt
from app.media.video_preservation import build_mux_command, build_render_plan, validate_output


def test_video_preservation_prefers_stream_copy():
    meta = MediaMetadata(
        video_codec="h264",
        width=3840,
        height=2160,
        fps=24.0,
        duration_seconds=120.0,
        has_audio=True,
    )
    plan = build_render_plan(meta, quality_mode="original")
    assert plan.stream_copied is True
    assert plan.strategy == "stream_copy"
    assert plan.video_args == ["-c:v", "copy"]

    cmd = build_mux_command(Path("in.mp4"), Path("dub.wav"), Path("out.mp4"), plan)
    assert "-c:v" in cmd and "copy" in cmd
    assert "-c:a" in cmd and "aac" in cmd


def test_video_preservation_fallback_for_incompatible_codec():
    meta = MediaMetadata(video_codec="theora", width=1920, height=1080, fps=30.0, duration_seconds=60.0)
    plan = build_render_plan(meta, quality_mode="original")
    assert plan.stream_copied is False
    assert plan.strategy == "high_quality_encode"
    assert "libx264" in plan.video_args
    assert "17" in plan.video_args


def test_validate_output_checks_resolution_and_fps():
    src = MediaMetadata(video_codec="h264", width=1920, height=1080, fps=24.0, duration_seconds=100.0, has_audio=True)
    out = MediaMetadata(video_codec="h264", width=1920, height=1080, fps=24.0, duration_seconds=100.2, has_audio=True)
    plan = build_render_plan(src, "original")
    report = validate_output(src, out, plan)
    assert report["passed"] is True
    assert report["resolution_preserved"] is True
    assert report["fps_preserved"] is True
    assert report["stream_copied"] is True


def test_subtitle_generation_srt_and_vtt():
    segments = [
        {"start_time": 0.5, "end_time": 2.75, "original_text": "Hello", "translated_text": "नमस्ते"},
        {"start_time": 3.0, "end_time": 5.2, "original_text": "Welcome", "translated_text": "स्वागत है"},
    ]
    srt = generate_srt(segments)
    vtt = generate_vtt(segments)
    assert "00:00:00,500 --> 00:00:02,750" in srt
    assert "नमस्ते" in srt
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.500 --> 00:00:02.750" in vtt


def test_auth_languages_projects_and_signed_upload_flow():
    with TestClient(app) as client:
        # Health
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        # Languages seeded
        langs = client.get("/api/languages")
        assert langs.status_code == 200
        codes = {item["code"] for item in langs.json()}
        assert {"hi", "en", "es", "fr", "de", "ja", "ko", "zh", "ar", "pt", "ru", "it"}.issubset(codes)

        # Register (unique email per run)
        import uuid
        email = f"test_{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={"full_name": "Test Director", "email": email, "password": "StrongPassword123!"},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # /me
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == email

        # Create project
        proj = client.post(
            "/api/projects",
            headers=headers,
            json={"title": "Sample Feature Film", "quality_mode": "original", "rights_confirmed": True},
        )
        assert proj.status_code == 201
        project_id = proj.json()["id"]

        # Initiate signed upload
        init = client.post(
            "/api/upload/initiate",
            headers=headers,
            json={
                "project_id": project_id,
                "filename": "sample.mp4",
                "file_size_bytes": 12,
                "content_type": "video/mp4",
                "rights_confirmed": True,
            },
        )
        assert init.status_code == 200
        upload_url = init.json()["upload_url"]
        object_key = init.json()["object_key"]

        # Upload bytes via signed URL
        put_res = client.put(upload_url, content=b"fake-mp4-bin")
        assert put_res.status_code == 200

        # Complete upload
        comp = client.post(
            "/api/upload/complete",
            headers=headers,
            json={"project_id": project_id, "object_key": object_key, "filename": "sample.mp4"},
        )
        assert comp.status_code == 200
        assert comp.json()["original_filename"] == "sample.mp4"

        # Cleanup
        del_res = client.delete(f"/api/projects/{project_id}", headers=headers)
        assert del_res.status_code == 204
