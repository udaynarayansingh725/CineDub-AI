import { useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Play, ShieldCheck, SlidersHorizontal } from 'lucide-react';
import { api } from '../api/client';

const QUALITY_MODES = [
  {
    id: 'original' as const,
    label: 'Original Quality (Default)',
    badge: 'Stream Copy · Recommended',
    desc: 'Preserves the exact original video stream (`-c:v copy`). Zero unnecessary re-encoding, identical resolution, frame rate, and sharpness.',
  },
  {
    id: 'high' as const,
    label: 'High Quality',
    badge: 'CRF 17–19 Fallback',
    desc: 'Uses high-quality H.264/H.265 encoding when transcoding is required while preserving source resolution and FPS.',
  },
  {
    id: 'balanced' as const,
    label: 'Balanced Quality',
    badge: 'Smaller File',
    desc: 'Optimizes file size (CRF 23–24) while maintaining strong visual clarity and original resolution.',
  },
];

export function ConversionSettingsPage() {
  const { projectId } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();

  const targetLanguage = params.get('lang') || 'hi';
  const [qualityMode, setQualityMode] = useState<'original' | 'high' | 'balanced'>('original');
  const [preserveBg, setPreserveBg] = useState(true);
  const [useDemucs, setUseDemucs] = useState(false);
  const [speechSpeed, setSpeechSpeed] = useState(1.0);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');

  const handleStart = async () => {
    if (!projectId) return;
    setError('');
    setStarting(true);
    try {
      const { data } = await api.post('/api/dubbing/start', {
        project_id: projectId,
        target_language: targetLanguage,
        quality_mode: qualityMode,
        preserve_background_audio: preserveBg,
        use_demucs: useDemucs,
        speech_speed: speechSpeed,
      });
      navigate(`/jobs/${data.id}`);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to start conversion job.');
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Conversion Settings</h1>
        <p className="mt-1 text-sm text-slate-400">
          Step 3 of 4 — Target Language: <strong className="text-violet-300 uppercase">{targetLanguage}</strong>
        </p>
      </div>

      <div className="space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          Output Video Quality Mode
        </div>
        {QUALITY_MODES.map((mode) => (
          <button
            key={mode.id}
            onClick={() => setQualityMode(mode.id)}
            className={`glass-card block w-full rounded-2xl p-5 text-left transition ${
              qualityMode === mode.id
                ? '!border-violet-500 bg-violet-600/15 ring-1 ring-violet-500/40'
                : 'hover:border-slate-600'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-white">{mode.label}</span>
              <span className="rounded-full bg-violet-500/20 px-2.5 py-0.5 text-[11px] font-medium text-violet-200">
                {mode.badge}
              </span>
            </div>
            <p className="mt-1.5 text-xs text-slate-400">{mode.desc}</p>
          </button>
        ))}
      </div>

      <div className="glass-card rounded-2xl p-6 space-y-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <SlidersHorizontal className="h-4 w-4 text-blue-400" />
          Audio & Dubbing Controls
        </div>

        <label className="flex items-center justify-between cursor-pointer">
          <div>
            <div className="text-sm font-medium text-white">Preserve Background Music & SFX</div>
            <div className="text-xs text-slate-400">
              Separates ambience and mixes dubbed speech on top (note: separation is not completely lossless).
            </div>
          </div>
          <input
            type="checkbox"
            checked={preserveBg}
            onChange={(e) => setPreserveBg(e.target.checked)}
            className="h-4 w-4 accent-violet-600"
          />
        </label>

        <label className="flex items-center justify-between cursor-pointer">
          <div>
            <div className="text-sm font-medium text-white">Use Demucs Source Separation (GPU Recommended)</div>
            <div className="text-xs text-slate-400">
              Runs htdemucs when installed on the worker; otherwise falls back to FFmpeg attenuation.
            </div>
          </div>
          <input
            type="checkbox"
            checked={useDemucs}
            onChange={(e) => setUseDemucs(e.target.checked)}
            className="h-4 w-4 accent-violet-600"
          />
        </label>

        <div>
          <div className="mb-1.5 flex justify-between text-xs text-slate-300">
            <span>Speech Speed</span>
            <span>{speechSpeed.toFixed(2)}×</span>
          </div>
          <input
            type="range"
            min="0.8"
            max="1.25"
            step="0.05"
            value={speechSpeed}
            onChange={(e) => setSpeechSpeed(parseFloat(e.target.value))}
            className="w-full accent-violet-600"
          />
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          {error}
        </div>
      )}

      <div className="flex justify-end">
        <button onClick={handleStart} disabled={starting} className="btn-primary px-8 py-3 text-base">
          <Play className="h-4 w-4" />
          {starting ? 'Starting Pipeline...' : 'Convert Movie'}
        </button>
      </div>
    </div>
  );
}
