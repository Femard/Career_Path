'use client';

import { motion } from 'framer-motion';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useCareerStore } from '@/store/career-store';
import { Scenario } from '@/types/simulation';

// Ramp séquentiel (min → max d'une même mesure), clarté croissante
const SALARY_COLORS = { min: '#1d4ed8', avg: '#60a5fa', max: '#93c5fd' };

const fmt = (n?: number | null) => (n != null ? n.toLocaleString('fr-FR') : '—');

function euroEquivalent(s: Scenario): number | null {
  const salary = s.result?.salary;
  if (!salary) return null;
  if (salary.currency === 'EUR') return salary.localAvg ?? null;
  return salary.homeEquivalentAvg ?? null;
}

export default function ComparisonView() {
  const { comparison, clearComparison } = useCareerStore();
  if (!comparison) return null;

  const scenarios = comparison.scenarios.filter((s) => s.result);
  const currencies = new Set(scenarios.map((s) => s.result!.salary.currency));
  const sameCurrency = currencies.size === 1;
  const currency = sameCurrency ? scenarios[0]?.result!.salary.currency : 'EUR (équivalent)';

  const chartData = scenarios.map((s) => {
    const salary = s.result!.salary;
    return sameCurrency
      ? {
          name: s.name,
          min: salary.localMin != null ? Math.round(salary.localMin / 1000) : null,
          avg: salary.localAvg != null ? Math.round(salary.localAvg / 1000) : null,
          max: salary.localMax != null ? Math.round(salary.localMax / 1000) : null,
        }
      : {
          name: s.name,
          avg: euroEquivalent(s) != null ? Math.round(euroEquivalent(s)! / 1000) : null,
        };
  });

  const rows: { label: string; value: (s: Scenario) => React.ReactNode }[] = [
    {
      label: 'Poste / lieu',
      value: (s) => (
        <span>
          {s.targetRole}
          <span className="text-slate-500"> · {s.city}, {s.country}</span>
        </span>
      ),
    },
    {
      label: 'Salaire (min / moy / max)',
      value: (s) => {
        const sal = s.result!.salary;
        return `${fmt(sal.localMin)} / ${fmt(sal.localAvg)} / ${fmt(sal.localMax)} ${sal.currency}`;
      },
    },
    {
      label: 'Source salaire',
      value: (s) =>
        s.result!.salary.source === 'adzuna' ? (
          <span className="text-sky-400">Données Adzuna (offres réelles)</span>
        ) : (
          <span className="text-violet-400">Estimation IA</span>
        ),
    },
    {
      label: 'Équivalent EUR (moyen)',
      value: (s) => (euroEquivalent(s) != null ? `${fmt(euroEquivalent(s))} €` : '—'),
    },
    {
      label: 'Budget mensuel (est. IA)',
      value: (s) => `${fmt(s.result!.costOfLiving.monthlyBudgetSingle)} ${s.result!.salary.currency}`,
    },
    {
      label: 'Loyer T1 centre (est. IA)',
      value: (s) => `${fmt(s.result!.costOfLiving.rentOneBedroomCenter)} ${s.result!.salary.currency}`,
    },
    {
      label: 'Durée de transition',
      value: (s) => (s.result!.timelineMonths != null ? `${s.result!.timelineMonths} mois` : '—'),
    },
    {
      label: 'Compétences à acquérir',
      value: (s) => s.result!.skillGap.missing.length,
    },
    {
      label: 'Faisabilité',
      value: (s) => `${Math.round(s.result!.feasibilityScore * 100)}%`,
    },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="max-w-5xl mx-auto space-y-6"
    >
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-white">
          ⚖ Comparaison de {scenarios.length} scénarios
        </h3>
        <button
          onClick={clearComparison}
          className="text-xs px-3 py-1.5 border border-slate-700 text-slate-400 hover:text-white rounded-lg transition-colors"
        >
          ✕ Fermer — retour à la frise
        </button>
      </div>

      {/* Verdict */}
      {comparison.verdict && (
        <div className="bg-violet-500/10 border border-violet-500/20 rounded-lg p-4">
          <p className="text-xs text-violet-300 font-mono uppercase tracking-wider mb-2">
            Verdict IA
          </p>
          <p className="text-sm text-slate-300 leading-relaxed">{comparison.verdict}</p>
        </div>
      )}

      {/* Salary chart */}
      <div className="bg-slate-800/40 border border-slate-700/50 rounded-lg p-4">
        <p className="text-xs text-slate-500 mb-1 font-mono uppercase tracking-wider">
          Salaires annuels (k{currency})
        </p>
        {!sameCurrency && (
          <p className="text-[10px] text-slate-600 mb-2">
            Devises différentes : comparaison sur le salaire moyen converti en EUR
          </p>
        )}
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={chartData} margin={{ top: 4, right: 0, left: -16, bottom: 0 }} barGap={2}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
            <XAxis
              dataKey="name"
              tick={{ fill: '#94a3b8', fontSize: 11 }}
              axisLine={{ stroke: '#1e293b' }}
              tickLine={false}
            />
            <YAxis
              tick={{ fill: '#64748b', fontSize: 10 }}
              axisLine={{ stroke: '#1e293b' }}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: '#1e293b40' }}
              contentStyle={{
                backgroundColor: '#111827',
                border: '1px solid #1e293b',
                borderRadius: 8,
                color: '#e2e8f0',
                fontSize: 12,
              }}
              formatter={(value: number | string | undefined, name: string | undefined) =>
                [
                  `${value}k`,
                  name === 'avg' ? 'Moyen' : name === 'min' ? 'Min' : 'Max',
                ] as [string, string]
              }
            />
            <Legend
              formatter={(value: string) =>
                value === 'avg' ? 'Moyen' : value === 'min' ? 'Min' : 'Max'
              }
              wrapperStyle={{ fontSize: 11 }}
            />
            {sameCurrency && <Bar dataKey="min" fill={SALARY_COLORS.min} radius={[3, 3, 0, 0]} />}
            <Bar dataKey="avg" fill={SALARY_COLORS.avg} radius={[3, 3, 0, 0]} />
            {sameCurrency && <Bar dataKey="max" fill={SALARY_COLORS.max} radius={[3, 3, 0, 0]} />}
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Comparison table */}
      <div className="bg-slate-800/40 border border-slate-700/50 rounded-lg overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-slate-700/50">
              <th className="text-left text-slate-500 font-mono uppercase tracking-wider p-3" />
              {scenarios.map((s) => (
                <th key={s.id} className="text-left text-white font-medium p-3">
                  {s.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label} className="border-b border-slate-800/60 last:border-0">
                <td className="text-slate-500 p-3 whitespace-nowrap">{row.label}</td>
                {scenarios.map((s) => (
                  <td key={s.id} className="text-slate-300 p-3">
                    {row.value(s)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Skill gaps side by side */}
      <div className="grid gap-4" style={{ gridTemplateColumns: `repeat(${scenarios.length}, minmax(0, 1fr))` }}>
        {scenarios.map((s) => (
          <div key={s.id} className="bg-slate-800/40 border border-slate-700/50 rounded-lg p-4">
            <p className="text-xs text-white font-medium mb-2 truncate">{s.name}</p>
            <p className="text-[10px] text-slate-500 font-mono uppercase tracking-wider mb-1.5">
              Compétences à acquérir
            </p>
            {s.result!.skillGap.missing.length === 0 && (
              <p className="text-[10px] text-slate-600">Aucune — profil déjà aligné</p>
            )}
            <ul className="space-y-1">
              {s.result!.skillGap.missing.map((m) => (
                <li key={m.skill} className="flex items-center gap-1.5 text-[11px] text-slate-400">
                  <span
                    className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                      m.priority === 'haute'
                        ? 'bg-red-400'
                        : m.priority === 'moyenne'
                        ? 'bg-amber-400'
                        : 'bg-slate-500'
                    }`}
                  />
                  <span className="truncate">{m.skill}</span>
                  {m.timeToLearnMonths != null && (
                    <span className="text-slate-600 flex-shrink-0">~{m.timeToLearnMonths} mois</span>
                  )}
                </li>
              ))}
            </ul>
            {s.result!.risks.length > 0 && (
              <>
                <p className="text-[10px] text-slate-500 font-mono uppercase tracking-wider mt-3 mb-1.5">
                  Risques
                </p>
                <ul className="space-y-1">
                  {s.result!.risks.map((r, i) => (
                    <li key={i} className="text-[11px] text-slate-500">
                      ⚠ {r}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        ))}
      </div>
    </motion.div>
  );
}
