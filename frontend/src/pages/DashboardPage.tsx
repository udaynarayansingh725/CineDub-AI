import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Clock, Film, Loader2, Upload, XCircle } from 'lucide-react';
import { api, formatBytes, formatDuration } from '../api/client';
import { Project } from '../types';

export function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<Project[]>('/api/projects')
      .then((res) => setProjects(res.data))
      .finally(() => setLoading(false));
  }, []);

  const completed = projects.filter((p) => p.status === 'completed').length;
  const processing = projects.filter((p) => p.status === 'processing').length;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white">Studio Dashboard</h1>
          <p className="mt-1 text-sm text-slate-400">Upload a movie, choose your language, convert, and download.</p>
        </div>
        <Link to="/upload" className="btn-primary">
          <Upload className="h-4 w-4" />
          Upload New Movie
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Total Projects</div>
          <div className="mt-1 text-3xl font-bold text-white">{projects.length}</div>
        </div>
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Completed Dubs</div>
          <div className="mt-1 text-3xl font-bold text-emerald-400">{completed}</div>
        </div>
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-slate-400">Active Processing</div>
          <div className="mt-1 text-3xl font-bold text-violet-400">{processing}</div>
        </div>
      </div>

      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-white">Recent Projects</h2>
        {loading ? (
          <div className="glass-card flex items-center gap-2 rounded-2xl p-8 text-sm text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading projects...
          </div>
        ) : projects.length === 0 ? (
          <div className="glass-card rounded-2xl p-12 text-center space-y-4">
            <Film className="mx-auto h-10 w-10 text-slate-500" />
            <p className="text-sm text-slate-300">No movies uploaded yet.</p>
            <Link to="/upload" className="btn-primary">
              Upload Your First Movie
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {projects.map((p) => {
              const src = p.video_files.find((v) => v.kind === 'source');
              const icon =
                p.status === 'completed' ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : p.status === 'failed' ? (
                  <XCircle className="h-4 w-4 text-red-400" />
                ) : (
                  <Clock className="h-4 w-4 text-violet-400" />
                );
              const nextLink =
                p.status === 'completed'
                  ? `/projects/${p.id}/download`
                  : p.latest_job && p.status === 'processing'
                  ? `/jobs/${p.latest_job.id}`
                  : `/projects/${p.id}/languages`;
              return (
                <div key={p.id} className="glass-card flex flex-col justify-between rounded-2xl p-5 gap-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-white">{p.title}</h3>
                      <p className="mt-1 text-xs text-slate-400">
                        {src
                          ? `${src.original_filename} · ${formatBytes(src.file_size_bytes)} · ${formatDuration(src.duration_seconds)}`
                          : 'No source file uploaded yet'}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-800/80 px-2.5 py-1 text-xs capitalize text-slate-200">
                      {icon} {p.status}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>
                      Target: <strong className="text-slate-200 uppercase">{p.target_language_code || '—'}</strong> · Mode:{' '}
                      <strong className="text-slate-200 capitalize">{p.quality_mode}</strong>
                    </span>
                    <Link to={nextLink} className="inline-flex items-center gap-1 text-violet-400 hover:text-violet-300 font-medium">
                      Open <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
