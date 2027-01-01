import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Loader2, Play, StopCircle, XCircle } from 'lucide-react';
import { api, WS_BASE_URL } from '../api/client';
import { ProcessingJob } from '../types';

const STAGES = [
  'Extracting Audio',
  'Detecting Language',
  'Transcribing Dialogues',
  'Identifying Speakers',
  'Translating Dialogues',
  'Generating AI Voices',
  'Synchronizing Audio',
  'Mixing Audio',
  'Rendering Final Movie',
  'Validating Output',
  'Completed',
];

export function ProcessingDashboardPage() {
  const { jobId } = useParams();
  const [job, setJob] = useState<ProcessingJob | null>(null);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    if (!jobId) return;
    let active = true;
    let ws: WebSocket | null = null;
    let timer: number | undefined;

    const fetchJob = async () => {
      try {
        const { data } = await api.get<ProcessingJob>(`/api/jobs/${jobId}`);
        if (active) setJob(data);
        if (data.status === 'completed' || data.status === 'failed' || data.status === 'cancelled') {
          if (timer) window.clearInterval(timer);
        }
      } catch {
        // ignore transient polling error
      }
    };

    void fetchJob();
    const token = localStorage.getItem('cinedub_token');
    if (token) {
      try {
        const wsUrl = `${WS_BASE_URL}/ws/jobs/${jobId}?token=${encodeURIComponent(token)}`;
        ws = new WebSocket(wsUrl);
        ws.onmessage = (evt) => {
          const payload = JSON.parse(evt.data);
          if (!payload.error && active) {
            setJob((prev) => ({ ...(prev || ({} as ProcessingJob)), ...payload }));
          }
        };
        ws.onerror = () => {
          if (!timer && active) {
            timer = window.setInterval(fetchJob, 2500);
          }
        };
        ws.onclose = (evt) => {
          if (evt.code === 1008 && !timer && active) {
            timer = window.setInterval(fetchJob, 2500);
          }
        };
      } catch {
        timer = window.setInterval(fetchJob, 2500);
      }
    } else {
      timer = window.setInterval(fetchJob, 2500);
    }

    return () => {
      active = false;
      ws?.close();
      if (timer) window.clearInterval(timer);
    };
  }, [jobId]);

  const handleCancel = async () => {
    if (!jobId) return;
    setCancelling(true);
    try {
      const { data } = await api.post<ProcessingJob>(`/api/jobs/${jobId}/cancel`);
      setJob(data);
    } finally {
      setCancelling(false);
    }
  };

  if (!job) {
    return (
      <div className="glass-card flex items-center gap-2 rounded-2xl p-8 text-sm text-slate-400">
        <Loader2 className="h-4 w-4 animate-spin" /> Connecting to AI processing pipeline...
      </div>
    );
  }

  const currentIndex = STAGES.indexOf(job.current_stage);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white">AI Processing Dashboard</h1>
          <p className="mt-1 text-sm text-slate-400">
            Real-time pipeline telemetry · Job <code className="text-slate-300">{job.id.slice(0, 8)}</code>
          </p>
        </div>
        {(job.status === 'queued' || job.status === 'running') && (
          <button onClick={handleCancel} disabled={cancelling} className="btn-secondary">
            <StopCircle className="h-4 w-4" /> Cancel Job
          </button>
        )}
      </div>

      <div className="glass-card rounded-3xl p-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-400">Current Stage</div>
            <div className="mt-1 text-xl font-bold text-white flex items-center gap-2">
              {job.status === 'completed' ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
              ) : job.status === 'failed' ? (
                <XCircle className="h-5 w-5 text-red-400" />
              ) : (
                <Loader2 className="h-5 w-5 animate-spin text-violet-400" />
              )}
              {job.current_stage}
            </div>
          </div>
          <div className="text-right">
            <div className="text-3xl font-extrabold text-violet-300">{Math.round(job.progress_percent)}%</div>
            <div className="text-xs text-slate-400">
              Chunks: {job.completed_chunks} / {job.total_chunks}
            </div>
          </div>
        </div>

        <div className="h-3 overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full bg-gradient-to-r from-violet-600 to-blue-500 transition-all duration-500"
            style={{ width: `${job.progress_percent}%` }}
          />
        </div>

        {job.error_message && (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-xs text-red-200">
            <strong>Pipeline Error:</strong> {job.error_message}
          </div>
        )}

        <div className="grid gap-2 sm:grid-cols-2">
          {STAGES.map((stage, idx) => {
            const done = job.status === 'completed' || (currentIndex > idx && currentIndex !== -1);
            const active = job.current_stage === stage && job.status === 'running';
            return (
              <div
                key={stage}
                className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs ${
                  done
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                    : active
                    ? 'border-violet-500/40 bg-violet-500/15 text-violet-100'
                    : 'border-slate-800 bg-slate-950/40 text-slate-500'
                }`}
              >
                {done ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                ) : active ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-violet-400" />
                ) : (
                  <div className="h-4 w-4 shrink-0 rounded-full border border-slate-700" />
                )}
                <span>{stage}</span>
              </div>
            );
          })}
        </div>

        {job.status === 'completed' && (
          <div className="flex flex-wrap justify-end gap-3 pt-2">
            <Link to={`/projects/${job.project_id}/preview`} className="btn-secondary">
              <Play className="h-4 w-4" /> Preview Comparison
            </Link>
            <Link to={`/projects/${job.project_id}/download`} className="btn-primary">
              Go to Download
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
