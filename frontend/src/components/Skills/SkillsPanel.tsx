'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import { useCareerStore } from '@/store/career-store';
import { skillsApi } from '@/lib/api';
import { SKILL_CATEGORY_LABELS, SkillCategory } from '@/types/career';
import { SkillGap } from '@/types/simulation';
import SkillForm from './SkillForm';
import SkillLevelDots from './SkillLevelDots';

export default function SkillsPanel() {
  const { skills, objectives, updateSkill, removeSkill } = useCareerStore();
  const [gapObjectiveId, setGapObjectiveId] = useState('');
  const [gap, setGap] = useState<SkillGap | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState('');

  const byCategory = (Object.keys(SKILL_CATEGORY_LABELS) as SkillCategory[])
    .map((category) => ({ category, items: skills.filter((s) => s.category === category) }))
    .filter((g) => g.items.length > 0);

  const handleGapAnalysis = async () => {
    const objective = objectives.find((o) => o.id === gapObjectiveId);
    if (!objective) return;
    setError('');
    setIsAnalyzing(true);
    setGap(null);
    try {
      const result = await skillsApi.gapAnalysis(objective.title, objective.location);
      setGap(result);
    } catch {
      setError("Analyse impossible — le fournisseur IA est-il disponible ?");
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className="space-y-4">
      <SkillForm />

      {/* Skills list */}
      <div className="border-t border-slate-800/60 pt-3 space-y-3">
        {skills.length === 0 && (
          <p className="text-slate-600 text-xs text-center py-2">
            Ajoutez vos compétences pour des simulations et analyses plus précises
          </p>
        )}
        {byCategory.map(({ category, items }) => (
          <div key={category}>
            <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-1.5">
              {SKILL_CATEGORY_LABELS[category]}
            </p>
            <ul className="space-y-1.5">
              {items.map((skill) => (
                <li
                  key={skill.id}
                  className="flex items-center gap-2 bg-slate-800/60 rounded-lg px-3 py-2 border border-slate-700/50 group"
                >
                  <span className="flex-1 text-xs text-white truncate">{skill.name}</span>
                  <SkillLevelDots
                    level={skill.level}
                    targetLevel={skill.targetLevel}
                    onChange={(n) => updateSkill(skill.id, { level: n }).catch(console.error)}
                  />
                  <button
                    onClick={() => removeSkill(skill.id).catch(console.error)}
                    className="text-slate-700 hover:text-red-400 text-xs opacity-0 group-hover:opacity-100 transition-opacity"
                    title="Supprimer"
                  >
                    ✕
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* Gap analysis */}
      {objectives.length > 0 && (
        <div className="border-t border-slate-800/60 pt-3 space-y-2">
          <p className="text-xs text-slate-600 uppercase tracking-wider font-mono">
            Analyse d&apos;écart
          </p>
          <div className="flex gap-2">
            <select
              value={gapObjectiveId}
              onChange={(e) => setGapObjectiveId(e.target.value)}
              className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-2 py-2 text-xs text-white focus:outline-none focus:border-blue-500 transition-colors appearance-none"
            >
              <option value="">Choisir un objectif...</option>
              {objectives.map((o) => (
                <option key={o.id} value={o.id}>{o.title} ({o.location})</option>
              ))}
            </select>
            <button
              onClick={handleGapAnalysis}
              disabled={!gapObjectiveId || isAnalyzing}
              className="px-3 py-2 bg-violet-600 hover:bg-violet-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-medium rounded-lg transition-colors"
            >
              {isAnalyzing ? '...' : 'Analyser'}
            </button>
          </div>

          {error && <p className="text-red-400 text-xs">{error}</p>}

          {gap && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-2"
            >
              {gap.existing.length > 0 && (
                <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-lg p-2.5">
                  <p className="text-[10px] text-emerald-400 font-mono uppercase tracking-wider mb-1">
                    Déjà acquises
                  </p>
                  <p className="text-xs text-slate-300">{gap.existing.join(', ')}</p>
                </div>
              )}
              <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5">
                <p className="text-[10px] text-slate-500 font-mono uppercase tracking-wider mb-1.5">
                  À acquérir
                </p>
                <ul className="space-y-1">
                  {gap.missing.map((m) => (
                    <li key={m.skill} className="flex items-center gap-1.5 text-xs text-slate-300">
                      <span
                        className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                          m.priority === 'haute'
                            ? 'bg-red-400'
                            : m.priority === 'moyenne'
                            ? 'bg-amber-400'
                            : 'bg-slate-500'
                        }`}
                      />
                      <span className="flex-1 truncate">{m.skill}</span>
                      {m.timeToLearnMonths != null && (
                        <span className="text-slate-600 text-[10px]">~{m.timeToLearnMonths} mois</span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            </motion.div>
          )}
        </div>
      )}
    </div>
  );
}
