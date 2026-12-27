import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Download } from 'lucide-react';
import { api, resolveMediaUrl } from '../api/client';
import { DownloadLink } from '../types';

export function PreviewPage() {
  const { projectId } = useParams();
  const [sourceLink, setSourceLink] = useState<DownloadLink | null>(null);
  const [outputLink, setOutputLink] = useState<DownloadLink | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!projectId) return;
    Promise.allSettled([
      api.get<DownloadLink>(`/api/download/${projectId}?kind=source`),
      api.get<DownloadLink>(`/api/download/${projectId}?kind=output`),
    ]).then(([s, o]) => {
      if (s.status === 'fulfilled') setSourceLink(s.value.data);
      if (o.status === 'fulfilled') setOutputLink(o.value.data);
      if (o.status === 'rejected') setError('Converted movie is not available yet.');
    });
  }, [projectId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white">Movie Preview</h1>
          <p className="mt-1 text-sm text-slate-400">Compare the original and dubbed movie side by side.</p>
        </div>
        <Link to={`/projects/${projectId}/download`} className="btn-primary">
          <Download className="h-4 w-4" /> Download Page
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-4 space-y-3">
          <div className="text-sm font-semibold text-white">Original Movie</div>
          {sourceLink ? (
            <video controls className="w-full rounded-xl bg-black" src={resolveMediaUrl(sourceLink.download_url)} />
          ) : (
            <div className="flex h-56 items-center justify-center rounded-xl bg-slate-950 text-xs text-slate-500">
              Loading original video...
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-white">Dubbed Movie</span>
            {outputLink?.stream_copied && (
              <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                Stream Copied (Lossless Video)
              </span>
            )}
          </div>
          {outputLink ? (
            <video controls className="w-full rounded-xl bg-black" src={resolveMediaUrl(outputLink.download_url)} />
          ) : (
            <div className="flex h-56 items-center justify-center rounded-xl bg-slate-950 text-xs text-slate-500">
              Awaiting completed output...
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
