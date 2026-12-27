import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Film, UploadCloud, X } from 'lucide-react';
import { api, formatBytes, resolveMediaUrl } from '../api/client';

const ALLOWED_EXTS = ['.mp4', '.mkv', '.mov', '.webm'];

export function UploadPage() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [cancelSource, setCancelSource] = useState<AbortController | null>(null);

  const pickFile = (f: File) => {
    setError('');
    const ext = f.name.slice(f.name.lastIndexOf('.')).toLowerCase();
    if (!ALLOWED_EXTS.includes(ext)) {
      setError(`Unsupported format ${ext}. Please select MP4, MKV, MOV, or WebM.`);
      return;
    }
    setFile(f);
    if (!title) setTitle(f.name.replace(/\.[^.]+$/, ''));
  };

  const handleUpload = async () => {
    if (!file) return;
    if (!rightsConfirmed) {
      setError('Please confirm you have permission/authorization to process this movie.');
      return;
    }
    setError('');
    setUploading(true);
    setProgress(0);
    const controller = new AbortController();
    setCancelSource(controller);

    try {
      const projRes = await api.post('/api/projects', {
        title: title.trim() || file.name,
        quality_mode: 'original',
        rights_confirmed: true,
      });
      const projectId = projRes.data.id as string;

      const initRes = await api.post('/api/upload/initiate', {
        project_id: projectId,
        filename: file.name,
        file_size_bytes: file.size,
        content_type: file.type || 'video/mp4',
        multipart: false,
        rights_confirmed: true,
      });

      const { upload_url, object_key } = initRes.data;
      await axios.put(resolveMediaUrl(upload_url), file, {
        headers: { 'Content-Type': file.type || 'application/octet-stream' },
        signal: controller.signal,
        onUploadProgress: (evt) => {
          if (evt.total) setProgress(Math.round((evt.loaded / evt.total) * 100));
        },
      });

      await api.post('/api/upload/complete', {
        project_id: projectId,
        object_key,
        filename: file.name,
        file_size_bytes: file.size,
      });

      navigate(`/projects/${projectId}/languages`);
    } catch (err: any) {
      if (axios.isCancel(err)) {
        setError('Upload cancelled.');
      } else {
        setError(err?.response?.data?.detail || 'Upload failed. Please try again.');
      }
    } finally {
      setUploading(false);
      setCancelSource(null);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Upload Movie</h1>
        <p className="mt-1 text-sm text-slate-400">
          Step 1 of 4 — Supports MP4, MKV, MOV, and WebM with signed uploads and automatic FFprobe stream inspection.
        </p>
      </div>

      <div className="glass-card rounded-3xl p-8 space-y-6">
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (e.dataTransfer.files?.[0]) pickFile(e.dataTransfer.files[0]);
          }}
          onClick={() => inputRef.current?.click()}
          className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-700 bg-slate-950/50 p-12 text-center transition hover:border-violet-500/70"
        >
          <input
            ref={inputRef}
            type="file"
            accept=".mp4,.mkv,.mov,.webm,video/*"
            className="hidden"
            onChange={(e) => e.target.files?.[0] && pickFile(e.target.files[0])}
          />
          <UploadCloud className="mx-auto h-12 w-12 text-violet-400" />
          <p className="mt-4 text-sm font-medium text-white">
            Drag & drop your movie file here, or click to browse
          </p>
          <p className="mt-1 text-xs text-slate-500">MP4, MKV, MOV, WebM · Large file streaming enabled</p>
        </div>

        {file && (
          <div className="flex items-center justify-between rounded-xl border border-slate-700/80 bg-slate-900/70 px-4 py-3">
            <div className="flex items-center gap-3">
              <Film className="h-5 w-5 text-blue-400" />
              <div>
                <div className="text-sm font-medium text-white">{file.name}</div>
                <div className="text-xs text-slate-400">{formatBytes(file.size)}</div>
              </div>
            </div>
            {!uploading && (
              <button onClick={() => setFile(null)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        )}

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Project Title</label>
          <input
            className="input-field"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Indie Sci-Fi Short (Director's Cut)"
          />
        </div>

        <label className="flex items-start gap-2.5 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={rightsConfirmed}
            onChange={(e) => setRightsConfirmed(e.target.checked)}
            className="mt-0.5 rounded border-slate-600"
          />
          <span>
            I confirm that I own or am explicitly authorized to translate and dub this video content (and any cloned voices have explicit consent).
          </span>
        </label>

        {error && (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200">
            {error}
          </div>
        )}

        {uploading && (
          <div className="space-y-2">
            <div className="flex justify-between text-xs text-slate-300">
              <span>Uploading movie...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-gradient-to-r from-violet-600 to-blue-500 transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex items-center justify-end gap-3">
          {uploading && cancelSource && (
            <button onClick={() => cancelSource.abort()} className="btn-secondary">
              Cancel Upload
            </button>
          )}
          <button onClick={handleUpload} disabled={!file || uploading} className="btn-primary px-6 py-3">
            {uploading ? 'Uploading...' : 'Upload & Continue'}
          </button>
        </div>
      </div>
    </div>
  );
}
