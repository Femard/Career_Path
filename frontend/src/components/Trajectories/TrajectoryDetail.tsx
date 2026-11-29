'use client';

import { SourcedValue, TrajectoryNode } from '@/types/trajectories';

interface TrajectoryDetailProps {
  node: TrajectoryNode;
  onMakeObjective: () => void;
  isCreating: boolean;
  created: boolean;
}

function formatDateFr(iso: string | null): string | null {
  if (!iso) return null;
  const parts = iso.slice(0, 10).split('-');
  if (parts.length !== 3) return iso;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

function SourceLine({ v }: { v: SourcedValue }) {
  if (v.value == null) {
    return (
      <p className="text-[10px] text-slate-500 mt-1">
        non disponible{v.note ? ` · ${v.note}` : ''}
      </p>
    );
  }

  const formattedDate = formatDateFr(v.checkedAt);

  return (
    <div className="flex flex-wrap items-center gap-1.5 mt-1 text-[10px] text-slate-400">
      {v.source &&
        (v.sourceUrl ? (
          <a
            href={v.sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-400 hover:text-blue-300 underline"
          >
            {v.source}
          </a>
        ) : (
          <span>{v.source}</span>
        ))}
      {formattedDate && <span>· relevé le {formattedDate}</span>}
      {v.estimated && (
        <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 font-medium">
          estimation IA
        </span>
      )}
    </div>
  );
}

export default function TrajectoryDetail({
  node,
  onMakeObjective,
  isCreating,
  created,
}: TrajectoryDetailProps) {
  const romeScore = node.romeMatch.value?.score;
  const comps = node.competences.value;
  const missingShown = comps?.missing.slice(0, 12) ?? [];
  const extraMissing = Math.max(0, (comps?.missing.length ?? 0) - 12);
  const timeVal = node.estimatedTime.value;
  const sal = node.salary.value;

  return (
    <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 space-y-3 text-xs">
      {/* En-tête */}
      <div className="space-y-1 border-b border-slate-700/50 pb-2">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-sm font-semibold text-white leading-snug">
            {node.label}
          </h3>
          {node.aiTargetTitles.length > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[10px] flex-shrink-0">
              Cible IA
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400 font-mono">
          <span>
            {node.romeCode ? `ROME ${node.romeCode}` : 'code ROME non disponible'}
          </span>
          {typeof romeScore === 'number' && (
            <span>· confiance {Math.round(romeScore * 100)} %</span>
          )}
        </div>
        {node.aiTargetTitles.length > 0 && (
          <p className="text-[10px] text-amber-300/80">
            Vise : {node.aiTargetTitles.join(', ')}
          </p>
        )}
        <SourceLine v={node.romeMatch} />
      </div>

      {/* Compétences */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-1">
          Compétences
        </p>
        {comps ? (
          <div className="space-y-2">
            {comps.common.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {comps.common.map((skill) => (
                  <span
                    key={`c-${skill}`}
                    className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[10px]"
                  >
                    {skill}
                  </span>
                ))}
              </div>
            )}
            {missingShown.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {missingShown.map((skill) => (
                  <span
                    key={`m-${skill}`}
                    className="px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 text-[10px]"
                  >
                    {skill}
                  </span>
                ))}
                {extraMissing > 0 && (
                  <span className="px-1.5 py-0.5 rounded bg-slate-700/60 text-slate-300 text-[10px]">
                    +{extraMissing}
                  </span>
                )}
              </div>
            )}
            {comps.common.length === 0 && comps.missing.length === 0 && (
              <p className="text-slate-400">Aucune compétence répertoriée</p>
            )}
          </div>
        ) : null}
        <SourceLine v={node.competences} />
      </div>

      {/* Temps estimé */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-0.5">
          Temps estimé
        </p>
        {timeVal && (
          <p className="text-slate-200">
            {timeVal.hours != null
              ? `≈ ${timeVal.hours} h de formation · ${timeVal.covered ?? 0}/${timeVal.total ?? 0} compétences couvertes · ${(timeVal.certifications ?? []).join(', ')}`
              : timeVal.months != null
                ? `≈ ${timeVal.months} mois`
                : 'non disponible'}
          </p>
        )}
        <SourceLine v={node.estimatedTime} />
      </div>

      {/* Salaires */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-0.5">
          Salaires
        </p>
        {sal && (
          <p className="text-slate-200">
            {sal.min.toLocaleString('fr-FR')}–{sal.max.toLocaleString('fr-FR')}{' '}
            {sal.currency}/an · moyenne {sal.avg.toLocaleString('fr-FR')} ·{' '}
            {sal.sample_size} offres
          </p>
        )}
        <SourceLine v={node.salary} />
      </div>

      {/* Tension */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-0.5">
          Tension du marché
        </p>
        {node.tension.value != null && (
          <p className="text-slate-200">{node.tension.value}</p>
        )}
        <SourceLine v={node.tension} />
      </div>

      {/* Volume d'offres */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-0.5">
          Volume d&apos;offres
        </p>
        {node.offers.value != null && (
          <p className="text-slate-200">
            {node.offers.value.toLocaleString('fr-FR')} offres
          </p>
        )}
        <SourceLine v={node.offers} />
      </div>

      {/* Taux d'accès à l'emploi */}
      <div>
        <p className="text-[10px] text-slate-500 uppercase tracking-wider font-mono mb-0.5">
          Taux d&apos;accès à l&apos;emploi
        </p>
        {node.accessRate.value != null && (
          <p className="text-slate-200">{node.accessRate.value} %</p>
        )}
        <SourceLine v={node.accessRate} />
      </div>

      {/* Action */}
      <button
        onClick={onMakeObjective}
        disabled={isCreating || created || node.kind === 'current'}
        className="w-full py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-medium rounded-lg transition-colors"
      >
        {created
          ? 'Objectif créé ✓'
          : isCreating
            ? 'Création...'
            : '🎯 En faire un objectif'}
      </button>
    </div>
  );
}
