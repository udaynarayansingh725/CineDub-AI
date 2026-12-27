import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Download, FileText, Play } from 'lucide-react';
import { api, formatBytes, formatDuration, resolveMediaUrl } from '../api/client';
import { DownloadLink, SubtitleDownload } from '../types';

export function DownloadPage() {
  const { projectId } = useParams();
  const [movie, setMovie] = useState<DownloadLink | null>(null);
  const [srt, setSrt] = useState<SubtitleDownload | null>(null);
  const [vtt, setVtt] = useState<SubtitleDownload | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!projectId) return;
    api
      .get<DownloadLink>(`/api/download/${projectId}?kind=output`)
      .then((r) => setMovie(r.data))
      .catch(() => setError('No completed dubbed movie is available yet for this project.'));
    api.get<SubtitleDownload>(`/api/subtitles/${projectId}?format=srt`).then((r) => setSrt(r.data)).catch(() => {});
    api.get<SubtitleDownload>(`/api/subtitles/${projectId}?format=vtt`).then((r) => setVtt(r.data)).catch(() => {});
  }, [projectId]);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white">Download Converted Movie</h1>
          <p className="mt-1 text-sm text-slate-400">Step 4 of 4 — Secure expiring download links ready.</p>
        </div>
        <Link to={`/projects/${projectId}/preview`} className="btn-secondary">
          <Play className="h-4 w-4" /> Side-by-Side Preview
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
          {error}
        </div>
      )}

      {movie && (
        <div className="glass-card rounded-3xl p-8 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 text-lg font-bold text-white">
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                {movie.filename}
              </div>
              <p className="mt-1 text-xs text-slate-400">
                Link expires in {Math.round(movie.expires_in_seconds / 60)} minutes.
              </p>
            </div>
            <a href={resolveMediaUrl(movie.download_url)} className="btn-primary px-6 py-3">
              <Download className="h-4 w-4" /> Download Movie (MP4)
            </a>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-xl bg-slate-950/60 p-4">
              <div className="text-xs text-slate-400">Resolution</div>
              <div className="mt-1 font-semibold text-white">{movie.resolution || '—'}</div>
            </div>
            <div className="rounded-xl bg-slate-950/60 p-4">
              <div className="text-xs text-slate-400">Frame Rate</div>
              <div className="mt-1 font-semibold text-white">{movie.fps ? `${movie.fps} FPS` : '—'}</div>
            </div>
            <div className="rounded-xl bg-slate-950/60 p-4">
              <div className="text-xs text-slate-400">File Size</div>
              <div className="mt-1 font-semibold text-white">{formatBytes(movie.file_size_bytes)}</div>
            </div>
            <div className="rounded-xl bg-slate-950/60 p-4">
              <div className="text-xs text-slate-400">Duration</div>
              <div className="mt-1 font-semibold text-white">{formatDuration(movie.duration_seconds)}</div>
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            {srt && (
              <a href={resolveMediaUrl(srt.download_url)} className="btn-secondary">
                <FileText className="h-4 w-4" /> Download SRT Subtitles
              </a>
            )}
            {vtt && (
              <a href={resolveMediaUrl(vtt.download_url)} className="btn-secondary">
                <FileText className="h-4 w-4" /> Download VTT Subtitles
              </a>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
