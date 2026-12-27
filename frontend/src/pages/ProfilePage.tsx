import { useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [saved, setSaved] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    await api.patch('/api/auth/me', { full_name: fullName });
    await refreshUser();
    setSaved(true);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white">User Profile</h1>
        <p className="mt-1 text-sm text-slate-400">Manage your account settings.</p>
      </div>
      <div className="glass-card rounded-3xl p-8 space-y-5">
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs text-slate-400">Email</label>
            <input className="input-field opacity-70" value={user?.email || ''} disabled />
          </div>
          <div>
            <label className="mb-1.5 block text-xs text-slate-400">Full Name</label>
            <input className="input-field" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs text-slate-400">Role</label>
            <input className="input-field uppercase opacity-70" value={user?.role || 'user'} disabled />
          </div>
          <button type="submit" className="btn-primary">Save Changes</button>
          {saved && <span className="ml-3 text-xs text-emerald-400">Profile updated.</span>}
        </form>
      </div>
    </div>
  );
}
