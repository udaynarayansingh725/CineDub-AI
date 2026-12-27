import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Trash2 } from 'lucide-react';
import { api, formatBytes } from '../api/client';
import { Project } from '../types';

export function HistoryPage() {
  const [projects, setProjects] = useState<Project[]>([]);

  const load = () => {
    api.get<Project[]>('/api/projects').then((r) => setProjects(r.data));
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (id: string) => {
    if (!window.confirm('Delete this project and its stored files?')) return;
    await api.delete(`/api/projects/${id}`);
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Conversion History</h1>
        <p className="mt-1 text-sm text-slate-400">Manage all uploaded movies and completed dubs.</p>
      </div>
      <div className="glass-card overflow-x-auto rounded-2xl">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-5 py-3">Movie</th>
              <th className="px-5 py-3">Target</th>
              <th className="px-5 py-3">Quality</th>
              <th className="px-5 py-3">Size</th>
              <th className="px-5 py-3">Status</th>
              <th className="px-5 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {projects.map((p) => {
              const src = p.video_files.find((v) => v.kind === 'source');
              return (
                <tr key={p.id} className="hover:bg-slate-800/30">
                  <td className="px-5 py-3 font-medium text-white">{p.title}</td>
                  <td className="px-5 py-3 uppercase text-slate-300">{p.target_language_code || '—'}</td>
                  <td className="px-5 py-3 capitalize text-slate-300">{p.quality_mode}</td>
                  <td className="px-5 py-3 text-slate-400">{formatBytes(src?.file_size_bytes)}</td>
                  <td className="px-5 py-3 capitalize text-slate-200">{p.status}</td>
                  <td className="px-5 py-3 text-right space-x-3">
                    {p.status === 'completed' ? (
                      <Link to={`/projects/${p.id}/download`} className="text-violet-400 hover:text-violet-300 text-xs font-medium">
                        Download
                      </Link>
                    ) : (
                      <Link to={`/projects/${p.id}/languages`} className="text-blue-400 hover:text-blue-300 text-xs font-medium">
                        Configure
                      </Link>
                    )}
                    <button onClick={() => handleDelete(p.id)} className="text-slate-500 hover:text-red-400">
                      <Trash2 className="inline h-4 w-4" />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
