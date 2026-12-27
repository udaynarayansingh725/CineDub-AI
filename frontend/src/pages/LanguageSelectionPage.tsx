import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Globe2 } from 'lucide-react';
import { api } from '../api/client';
import { Language, Project } from '../types';

export function LanguageSelectionPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [languages, setLanguages] = useState<Language[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [selected, setSelected] = useState('hi');

  useEffect(() => {
    api.get<Language[]>('/api/languages').then((res) => setLanguages(res.data));
    if (projectId) {
      api.get<Project>(`/api/projects/${projectId}`).then((res) => {
        setProject(res.data);
        if (res.data.target_language_code) setSelected(res.data.target_language_code);
      });
    }
  }, [projectId]);

  const src = project?.video_files.find((v) => v.kind === 'source');

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Select Target Language</h1>
        <p className="mt-1 text-sm text-slate-400">
          Step 2 of 4 — Original language is automatically detected during transcription.
        </p>
      </div>

      {src && (
        <div className="glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-4 text-xs text-slate-300">
          <div>
            <span className="text-slate-400">Uploaded Movie:</span>{' '}
            <strong className="text-white">{src.original_filename}</strong>
          </div>
          <div className="flex flex-wrap gap-3">
            <span>Resolution: <strong className="text-white">{src.width && src.height ? `${src.width}×${src.height}` : 'Pending FFprobe'}</strong></span>
            <span>FPS: <strong className="text-white">{src.fps ?? '—'}</strong></span>
            <span>Codec: <strong className="text-white uppercase">{src.video_codec ?? '—'}</strong></span>
          </div>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
        {languages.map((lang) => {
          const active = selected === lang.code;
          return (
            <button
              key={lang.code}
              onClick={() => setSelected(lang.code)}
              className={`glass-card flex items-center justify-between rounded-2xl p-4 text-left transition ${
                active ? '!border-violet-500 bg-violet-600/15 ring-1 ring-violet-500/40' : 'hover:border-slate-600'
              }`}
            >
              <div>
                <div className="flex items-center gap-2 font-semibold text-white">
                  <Globe2 className="h-4 w-4 text-blue-400" />
                  {lang.name}
                </div>
                <div className="mt-1 text-xs text-slate-400">{lang.native_name}</div>
              </div>
              {active && <CheckCircle2 className="h-5 w-5 text-violet-400" />}
            </button>
          );
        })}
      </div>

      <div className="flex justify-end">
        <button
          onClick={() => navigate(`/projects/${projectId}/settings?lang=${selected}`)}
          className="btn-primary px-6 py-3"
        >
          Continue to Conversion Settings <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
