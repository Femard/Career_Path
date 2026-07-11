'use client';

import { useCareerStore } from '@/store/career-store';

const currentYear = new Date().getFullYear();

interface DashboardPanelProps {
  onNavigate: (tab: string) => void;
}

export default function DashboardPanel({ onNavigate }: DashboardPanelProps) {
  const { events, objectives, skills, scenarios, savedResources } = useCareerStore();

  const readyScenarios = scenarios.filter((s) => s.status === 'ready' && s.result);
  const bestScenario = [...readyScenarios].sort(
    (a, b) => (b.result?.feasibilityScore ?? 0) - (a.result?.feasibilityScore ?? 0)
  )[0];

  const tiles = [
    { label: 'événements', value: events.length, tab: 'events', color: 'text-blue-400' },
    { label: 'objectifs', value: objectives.length, tab: 'objectives', color: 'text-emerald-400' },
    { label: 'compétences', value: skills.length, tab: 'skills', color: 'text-violet-400' },
    { label: 'simulations', value: readyScenarios.length, tab: 'simulations', color: 'text-orange-400' },
  ];

  return (
    <div className="space-y-4">
      {/* Stat tiles */}
      <div className="grid grid-cols-2 gap-2">
        {tiles.map((tile) => (
          <button
            key={tile.tab}
            onClick={() => onNavigate(tile.tab)}
            className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 text-center hover:border-slate-500 transition-colors"
          >
            <p className={`text-xl font-bold ${tile.color}`}>{tile.value}</p>
            <p className="text-[10px] text-slate-600">{tile.label}</p>
          </button>
        ))}
      </div>

      {/* Objective progress */}
      {objectives.length > 0 && (
        <div>
          <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-2">
            Progression des objectifs
          </p>
          <div className="space-y-2">
            {objectives.map((obj) => {
              const steps = obj.path?.steps ?? [];
              const done = steps.filter(
                (s) => s.year_estimate != null && s.year_estimate <= currentYear
              ).length;
              const pct = steps.length > 0 ? Math.round((done / steps.length) * 100) : 0;
              return (
                <div key={obj.id} className="bg-slate-800/60 rounded-lg px-3 py-2 border border-slate-700/50">
                  <div className="flex items-center justify-between mb-1.5">
                    <p className="text-xs truncate" style={{ color: obj.color }}>{obj.title}</p>
                    <span className="text-[10px] text-slate-600 font-mono">
                      {steps.length > 0 ? `${done}/${steps.length} étapes` : 'pas de chemin'}
                    </span>
                  </div>
                  <div className="h-1.5 bg-slate-700/60 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{ width: `${pct}%`, backgroundColor: obj.color }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Best scenario */}
      {bestScenario && (
        <div>
          <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-2">
            Meilleur scénario simulé
          </p>
          <button
            onClick={() => onNavigate('simulations')}
            className="w-full text-left bg-orange-500/10 border border-orange-500/20 rounded-lg p-3 hover:border-orange-500/50 transition-colors"
          >
            <p className="text-xs text-white font-medium">{bestScenario.name}</p>
            <p className="text-[10px] text-slate-500 mt-0.5">
              {bestScenario.result!.salary.localAvg?.toLocaleString('fr-FR')}{' '}
              {bestScenario.result!.salary.currency}/an · faisabilité{' '}
              {Math.round(bestScenario.result!.feasibilityScore * 100)}%
            </p>
          </button>
        </div>
      )}

      {/* Latest saved resources */}
      {savedResources.length > 0 && (
        <div>
          <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-2">
            Dernières ressources
          </p>
          <ul className="space-y-1.5">
            {savedResources.slice(0, 3).map((r) => (
              <li key={r.id}>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block bg-slate-800/60 rounded-lg px-3 py-2 border border-slate-700/50 hover:border-slate-500 transition-colors"
                >
                  <p className="text-xs text-white truncate">{r.title}</p>
                  <p className="text-[10px] text-slate-600">{r.author ?? r.source}</p>
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Onboarding when empty */}
      {events.length === 0 && objectives.length === 0 && (
        <div className="text-xs text-slate-600 space-y-1.5 pt-2">
          <p>Bienvenue dans votre gestionnaire de carrière :</p>
          <p>1. Ajoutez votre parcours dans <button className="text-slate-400 underline" onClick={() => onNavigate('events')}>Parcours</button></p>
          <p>2. Définissez vos <button className="text-slate-400 underline" onClick={() => onNavigate('objectives')}>Objectifs</button> avec l&apos;IA</p>
          <p>3. Listez vos <button className="text-slate-400 underline" onClick={() => onNavigate('skills')}>Compétences</button></p>
          <p>4. Explorez <button className="text-slate-400 underline" onClick={() => onNavigate('resources')}>Ressources</button> et <button className="text-slate-400 underline" onClick={() => onNavigate('simulations')}>Simulations</button></p>
        </div>
      )}
    </div>
  );
}
