'use client';

import { useState } from 'react';
import {
  CERT_LEVEL_LABELS,
  CERT_STATUS_LABELS,
  CERT_TYPE_LABELS,
  Certification,
  CertificationStatus,
} from '@/types/certifications';

interface CertificationDetailProps {
  cert: Certification;
  onClose: () => void;
  onStatusChange: (id: string, status: CertificationStatus) => Promise<void>;
  onResetProgress: (id: string) => Promise<void>;
}

const formatCost = (cost: number | null, currency: string) => {
  if (cost === null) return 'non renseigné';
  if (cost === 0) return 'Gratuit';
  return `${cost} ${currency}`;
};

const formatDateShort = (value?: string | null) => {
  if (!value) return '';
  return value.slice(0, 10);
};

export default function CertificationDetail({
  cert,
  onClose,
  onStatusChange,
  onResetProgress,
}: CertificationDetailProps) {
  const [isSaving, setIsSaving] = useState(false);

  const handleStatusChange = async (status: CertificationStatus) => {
    setIsSaving(true);
    try {
      await onStatusChange(cert.id, status);
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    setIsSaving(true);
    try {
      await onResetProgress(cert.id);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="space-y-3">
      {/* Header */}
      <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white leading-snug">{cert.name}</p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {cert.publisher} · {CERT_TYPE_LABELS[cert.type]} · {CERT_LEVEL_LABELS[cert.level]}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-xs text-slate-400 hover:text-white px-1.5 py-0.5 rounded bg-slate-700/50 flex-shrink-0"
            title="Fermer"
          >
            ✕
          </button>
        </div>

        <div className="flex items-baseline justify-between pt-1 border-t border-slate-700/40">
          <span className="text-[11px] text-slate-400">Score d&apos;impact</span>
          <div className="text-right">
            <span className="text-lg font-bold text-blue-400">
              {cert.impact.total !== null ? cert.impact.total : '—'}
            </span>
            <span className="text-[10px] text-slate-500 ml-1">
              / 100 · sur {Math.round(cert.impact.coverage * 100)} % des critères
            </span>
          </div>
        </div>
      </div>

      {/* Progression */}
      <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-[11px] uppercase tracking-wider font-mono text-slate-400">
            Progression
          </span>
          {cert.progress && (
            <button
              type="button"
              disabled={isSaving}
              onClick={handleReset}
              className="text-[11px] text-slate-400 hover:text-red-400 disabled:opacity-50"
            >
              Réinitialiser
            </button>
          )}
        </div>
        <select
          value={cert.progress?.status ?? 'todo'}
          disabled={isSaving}
          onChange={(e) => handleStatusChange(e.target.value as CertificationStatus)}
          className="w-full bg-slate-900 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500 disabled:opacity-50"
        >
          {(Object.keys(CERT_STATUS_LABELS) as CertificationStatus[]).map((status) => (
            <option key={status} value={status}>
              {CERT_STATUS_LABELS[status]}
            </option>
          ))}
        </select>
        {cert.progress && (cert.progress.startedAt || cert.progress.obtainedAt) && (
          <p className="text-[11px] text-slate-500">
            {cert.progress.startedAt ? `Démarrée le ${cert.progress.startedAt}` : ''}
            {cert.progress.startedAt && cert.progress.obtainedAt ? ' · ' : ''}
            {cert.progress.obtainedAt ? `Obtenue le ${cert.progress.obtainedAt}` : ''}
          </p>
        )}
      </div>

      {/* Infos officielles */}
      <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 space-y-1.5 text-xs">
        <div className="flex justify-between gap-2">
          <span className="text-slate-400">Coût</span>
          <span className="text-slate-200 font-medium">
            {formatCost(cert.cost, cert.currency)}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-400">Durée</span>
          <span className="text-slate-200">
            {cert.durationHours !== null ? `${cert.durationHours} h` : 'non renseignée'}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-400">CPF</span>
          <span className={cert.cpfEligible ? 'text-emerald-400' : 'text-slate-400'}>
            {cert.cpfEligible ? 'Éligible CPF' : 'Non éligible'}
          </span>
        </div>
        <div className="pt-1 border-t border-slate-700/40 space-y-1">
          <a
            href={cert.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-400 hover:text-blue-300 underline block truncate"
          >
            Page officielle ↗
          </a>
          <p className="text-[11px] text-slate-400 break-words">
            Source :{' '}
            <a
              href={cert.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-400 hover:text-blue-300 underline"
            >
              {cert.sourceUrl}
            </a>{' '}
            — relevé le {cert.checkedAt}
          </p>
          {cert.notes && <p className="text-[11px] text-slate-400 italic pt-0.5">{cert.notes}</p>}
        </div>
      </div>

      {/* Décomposition du score */}
      <div className="space-y-2">
        <p className="text-[10px] uppercase tracking-wider font-mono text-slate-500">
          Décomposition du score
        </p>
        {cert.impact.components.map((comp) => (
          <div
            key={comp.key}
            className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 space-y-1.5"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="text-xs font-medium text-white truncate">{comp.label}</span>
                {comp.estimated && (
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30 flex-shrink-0">
                    estimation IA
                  </span>
                )}
              </div>
              <span className="text-[10px] text-slate-400 font-mono flex-shrink-0">
                poids {Math.round(comp.weight * 100)} %
              </span>
            </div>

            {comp.available && comp.value !== null ? (
              <div className="flex items-center gap-2">
                <div className="flex-1 h-1.5 bg-slate-700/70 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      comp.estimated ? 'bg-amber-400' : 'bg-blue-400'
                    }`}
                    style={{ width: `${comp.value}%` }}
                  />
                </div>
                <span className="text-xs font-semibold text-white w-12 text-right">
                  {comp.value}/100
                </span>
              </div>
            ) : (
              <p className="text-xs text-slate-500 italic">non disponible</p>
            )}

            <p className="text-[11px] text-slate-300 leading-snug">{comp.explanation}</p>

            <p className="text-[10px] text-slate-500 break-words">
              Source :{' '}
              {comp.sourceUrl ? (
                <a
                  href={comp.sourceUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-400 hover:text-blue-300 underline"
                >
                  {comp.source}
                </a>
              ) : (
                <span>{comp.source}</span>
              )}
              {comp.checkedAt ? ` — relevé le ${formatDateShort(comp.checkedAt)}` : ''}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
