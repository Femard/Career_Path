'use client';

import { useState } from 'react';
import { useCareerStore } from '@/store/career-store';
import { SKILL_CATEGORY_LABELS, SkillCategory } from '@/types/career';
import SkillLevelDots from './SkillLevelDots';

export default function SkillForm() {
  const { addSkill } = useCareerStore();
  const [name, setName] = useState('');
  const [category, setCategory] = useState<SkillCategory>('technical');
  const [level, setLevel] = useState(3);
  const [targetLevel, setTargetLevel] = useState<number | null>(null);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) { setError('Le nom est requis'); return; }
    try {
      await addSkill({ name: name.trim(), category, level, targetLevel });
      setName('');
      setTargetLevel(null);
      setError('');
    } catch (err) {
      const status = (err as { response?: { status?: number } })?.response?.status;
      setError(status === 409 ? 'Cette compétence existe déjà' : 'Sauvegarde impossible');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-2">
      <div className="flex gap-2">
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Ex: Python, Kubernetes, Anglais..."
          className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value as SkillCategory)}
          className="bg-slate-800 border border-slate-700 rounded-lg px-2 py-2 text-xs text-white focus:outline-none focus:border-blue-500 transition-colors appearance-none"
        >
          {(Object.keys(SKILL_CATEGORY_LABELS) as SkillCategory[]).map((c) => (
            <option key={c} value={c}>{SKILL_CATEGORY_LABELS[c]}</option>
          ))}
        </select>
      </div>

      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Niveau</span>
          <SkillLevelDots level={level} onChange={setLevel} />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Cible</span>
          <SkillLevelDots
            level={targetLevel ?? 0}
            onChange={(n) => setTargetLevel(n === targetLevel ? null : n)}
          />
        </div>
      </div>

      {error && <p className="text-red-400 text-xs">{error}</p>}

      <button
        type="submit"
        className="w-full py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-lg transition-colors"
      >
        + Ajouter la compétence
      </button>
    </form>
  );
}
