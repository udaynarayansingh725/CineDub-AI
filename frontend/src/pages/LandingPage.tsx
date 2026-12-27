import { ArrowRight, CheckCircle2, Film, Globe2, ShieldCheck, Sparkles, Volume2 } from 'lucide-react';
import { Link } from 'react-router-dom';

const LANGUAGES = ['Hindi', 'English', 'Spanish', 'French', 'German', 'Japanese', 'Korean', 'Chinese', 'Arabic', 'Portuguese', 'Russian', 'Italian'];

export function LandingPage() {
  return (
    <div className="space-y-20 py-6">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-800/80 bg-gradient-to-b from-slate-900/90 to-[#080c1a] px-6 py-20 text-center sm:px-12">
        <div className="mx-auto max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-violet-500/30 bg-violet-500/10 px-4 py-1.5 text-xs font-medium text-violet-200">
            <Sparkles className="h-3.5 w-3.5" />
            Original Video Quality Preservation Engine (-c:v copy)
          </div>
          <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl">
            Upload Any Movie.{' '}
            <span className="bg-gradient-to-r from-violet-400 to-blue-400 bg-clip-text text-transparent">
              Convert Into Your Language.
            </span>{' '}
            Download and Enjoy.
          </h1>
          <p className="mx-auto max-w-2xl text-base text-slate-300 sm:text-lg">
            AI-powered movie translation, multi-speaker dubbing, background music preservation, and
            translated subtitles—without unnecessarily re-encoding your 4K or 1080p video stream.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link to="/upload" className="btn-primary !px-7 !py-3 text-base">
              Convert a Movie <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/pricing" className="btn-secondary !px-7 !py-3 text-base">
              View Plans
            </Link>
          </div>
        </div>
      </section>

      {/* 4-Step Flow */}
      <section className="space-y-8">
        <h2 className="text-center text-2xl font-bold text-white">Simple 4-Step Studio Workflow</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { step: '01', title: 'Upload Movie', desc: 'Drag & drop MP4, MKV, MOV, or WebM with signed uploads and FFprobe inspection.' },
            { step: '02', title: 'Select Language', desc: 'Auto-detects source dialogue and supports 12 global dubbing languages.' },
            { step: '03', title: 'Convert', desc: 'Chunked Whisper transcription, speaker diarization, translation, TTS, and audio mixing.' },
            { step: '04', title: 'Download', desc: 'Stream-copied MP4 retaining original resolution & FPS plus SRT/VTT subtitles.' },
          ].map((item) => (
            <div key={item.step} className="glass-card rounded-2xl p-6">
              <div className="mb-3 text-xs font-bold tracking-widest text-violet-400">{item.step}</div>
              <h3 className="text-lg font-semibold text-white">{item.title}</h3>
              <p className="mt-2 text-sm text-slate-400">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Core Pillars */}
      <section className="grid gap-6 lg:grid-cols-3">
        <div className="glass-card rounded-2xl p-6 space-y-3">
          <Film className="h-7 w-7 text-violet-400" />
          <h3 className="text-lg font-semibold text-white">Zero Unnecessary Re-encoding</h3>
          <p className="text-sm text-slate-400">
            Default Original Quality mode copies your H.264/H.265/AV1 video stream directly using FFmpeg
            stream copy so resolution, FPS, color grading, and sharpness remain untouched.
          </p>
        </div>
        <div className="glass-card rounded-2xl p-6 space-y-3">
          <Volume2 className="h-7 w-7 text-blue-400" />
          <h3 className="text-lg font-semibold text-white">Background Audio Preservation</h3>
          <p className="text-sm text-slate-400">
            Separates dialogue from score and sound effects with optional Demucs integration and mixes
            dubbed voices with EBU R128 loudness normalization.
          </p>
        </div>
        <div className="glass-card rounded-2xl p-6 space-y-3">
          <ShieldCheck className="h-7 w-7 text-emerald-400" />
          <h3 className="text-lg font-semibold text-white">Built for Long Movies</h3>
          <p className="text-sm text-slate-400">
            Chunk-based processing with overlap deduplication, automatic retries, speaker continuity,
            and background Celery/Redis workers—never loads full movies into RAM.
          </p>
        </div>
      </section>

      {/* Languages */}
      <section className="glass-card rounded-3xl p-8 text-center space-y-5">
        <div className="inline-flex items-center gap-2 text-sm font-medium text-blue-300">
          <Globe2 className="h-4 w-4" />
          12 Supported Languages & Expandable Architecture
        </div>
        <div className="flex flex-wrap justify-center gap-2.5">
          {LANGUAGES.map((lang) => (
            <span
              key={lang}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-700/80 bg-slate-900/70 px-3.5 py-1.5 text-xs font-medium text-slate-200"
            >
              <CheckCircle2 className="h-3 w-3 text-violet-400" />
              {lang}
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}
