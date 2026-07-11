'use client';

import { motion } from 'framer-motion';
import { Scenario } from '@/types/simulation';

const STATUS_STYLES: Record<Scenario['status'], { label: string; className: string }> = {
  draft: { label: 'Brouillon', className: 'bg-slate-700/50 text-slate-400 border-slate-600/50' },
  ready: { label: 'Prêt', className: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' },
  error: { label: 'Erreur', className: 'bg-red-500/10 text-red-400 border-red-500/20' },
};

interface ScenarioCardProps {
  scenario: Scenario;
  isGenerating: boolean;
  compareChecked: boolean;
  compareDisabled: boolean;
  onToggleCompare: () => void;
  onGenerate: () => void;
  onDelete: () => void;
}

export default function ScenarioCard({
  scenario,
  isGenerating,
  compareChecked,
  compareDisabled,
  onToggleCompare,
  onGenerate,
  onDelete,
}: ScenarioCardProps) {
  const status = STATUS_STYLES[scenario.status];
  const result = scenario.result;

  return (
    <div className="bg-slate-800/60 rounded-lg p-3 border border-slate-700/50 group space-y-2">
      <div className="flex items-start gap-2">
        {scenario.status === 'ready' && (
          <input
            type="checkbox"
            checked={compareChecked}
            disabled={compareDisabled && !compareChecked}
            onChange={onToggleCompare}
            className="mt-1 accent-orange-500"
            title="Sélectionner pour comparer"
          />
        )}
        <div className="flex-1 min-w-0">
          <p className="text-sm text-white font-medium truncate">{scenario.name}</p>
          <p className="text-xs text-slate-500">
            {scenario.targetRole} · 📍 {scenario.city}, {scenario.country}
          </p>
        </div>
        <span className={`text-[10px] px-1.5 py-0.5 rounded border font-mono flex-shrink-0 ${status.className}`}>
          {isGenerating ? 'Simulation...' : status.label}
        </span>
        <button
          onClick={onDelete}
          className="text-slate-700 hover:text-red-400 text-xs opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0"
          title="Supprimer"
        >
          ✕
        </button>
      </div>

      {scenario.status === 'error' && scenario.error && (
        <p className="text-[10px] text-red-400 line-clamp-2">{scenario.error}</p>
      )}

      {result && (
        <div className="space-y-1.5">
          <div className="flex items-center gap-3 text-xs">
            <span className="text-white font-mono">
              {result.salary.localAvg?.toLocaleString('fr-FR') ?? '—'} {result.salary.currency}
              <span className="text-slate-600">/an</span>
            </span>
            <span
              className={`text-[10px] px-1.5 py-0.5 rounded border ${
                result.salary.source === 'adzuna'
                  ? 'bg-sky-500/10 text-sky-400 border-sky-500/20'
                  : 'bg-violet-500/10 text-violet-400 border-violet-500/20'
              }`}
            >
              {result.salary.source === 'adzuna' ? 'Données Adzuna' : 'Estimation IA'}
            </span>
          </div>
          <div className="flex items-center gap-3 text-[10px] text-slate-500">
            <span>Faisabilité : {Math.round(result.feasibilityScore * 100)}%</span>
            {result.timelineMonths != null && <span>Transition : {result.timelineMonths} mois</span>}
            <span>{result.skillGap.missing.length} compétences à acquérir</span>
          </div>
          {result.summary && (
            <p className="text-[10px] text-slate-600 line-clamp-3">{result.summary}</p>
          )}
        </div>
      )}

      <button
        onClick={onGenerate}
        disabled={isGenerating}
        className="w-full py-1.5 bg-orange-600/80 hover:bg-orange-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
      >
        {isGenerating ? (
          <>
            <motion.div
              className="w-3 h-3 border-2 border-white border-t-transparent rounded-full"
              animate={{ rotate: 360 }}
              transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
            />
            Simulation en cours (peut prendre 1-2 min)...
          </>
        ) : scenario.status === 'ready' ? (
          '↻ Régénérer la simulation'
        ) : (
          '▶ Lancer la simulation'
        )}
      </button>
    </div>
  );
}
