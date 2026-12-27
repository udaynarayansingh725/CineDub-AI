import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { AdminOverview } from '../types';

export function AdminDashboardPage() {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .get<AdminOverview>('/api/admin/overview')
      .then((r) => setOverview(r.data))
      .catch((err) => setError(err?.response?.data?.detail || 'Admin access required.'));
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-6 text-sm text-red-200">{error}</div>
    );
  }
  if (!overview) {
    return <div className="text-sm text-slate-400">Loading admin metrics...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Admin Dashboard</h1>
        <p className="mt-1 text-sm text-slate-400">System health, toolchain status, and configured AI providers.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-4">
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Users</div>
          <div className="mt-1 text-2xl font-bold text-white">{overview.total_users}</div>
        </div>
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Projects</div>
          <div className="mt-1 text-2xl font-bold text-white">{overview.total_projects}</div>
        </div>
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Completed Jobs</div>
          <div className="mt-1 text-2xl font-bold text-emerald-400">{overview.completed_jobs}</div>
        </div>
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Minutes Processed</div>
          <div className="mt-1 text-2xl font-bold text-violet-300">{overview.total_minutes_processed}</div>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="glass-card rounded-2xl p-6 space-y-2 text-sm">
          <h2 className="font-semibold text-white">Media Toolchain</h2>
          <p className="text-slate-300">FFmpeg available: <strong>{overview.ffmpeg_available ? 'Yes' : 'No'}</strong></p>
          <p className="text-slate-300">FFprobe available: <strong>{overview.ffprobe_available ? 'Yes' : 'No'}</strong></p>
          <p className="text-slate-300">Storage backend: <strong className="uppercase">{overview.storage_backend}</strong></p>
        </div>
        <div className="glass-card rounded-2xl p-6 space-y-2 text-sm">
          <h2 className="font-semibold text-white">Configured AI Providers</h2>
          <pre className="overflow-x-auto rounded-xl bg-slate-950 p-3 text-xs text-slate-300">
            {JSON.stringify(overview.configured_providers, null, 2)}
          </pre>
        </div>
      </div>
    </div>
  );
}
