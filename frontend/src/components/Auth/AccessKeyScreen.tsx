'use client';

import { FormEvent, useState } from 'react';

interface AccessKeyScreenProps {
  onSubmit: (key: string) => void;
  error?: string | null;
}

export default function AccessKeyScreen({ onSubmit, error }: AccessKeyScreenProps) {
  const [key, setKey] = useState('');

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = key.trim();
    if (!trimmed) return;
    onSubmit(trimmed);
  };

  return (
    <div className="h-screen bg-[#0a0a0f] flex items-center justify-center p-4">
      <div className="w-full max-w-sm bg-[#0d1117] border border-slate-800/60 rounded-xl p-6 space-y-5">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 bg-blue-500 rounded-md flex items-center justify-center">
            <span className="text-sm">🗺️</span>
          </div>
          <div>
            <h1 className="text-base font-bold text-white tracking-tight">Career Path</h1>
            <p className="text-xs text-slate-400">
              Accès protégé — saisissez votre clé d&apos;accès
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <input
              type="password"
              autoFocus
              value={key}
              onChange={(e) => setKey(e.target.value)}
              placeholder="Clé d'accès"
              aria-label="Clé d'accès"
              className="w-full px-3 py-2 text-sm bg-[#0a0a0f] border border-slate-800 rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500/60"
            />
            {error && <p className="text-red-400 text-xs">{error}</p>}
          </div>

          <button
            type="submit"
            disabled={!key.trim()}
            className="w-full py-2 px-4 text-sm font-medium rounded-lg bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600 text-white transition-colors"
          >
            Entrer
          </button>
        </form>
      </div>
    </div>
  );
}
