'use client';

import { useEffect, useState } from 'react';
import { certificationsApi } from '@/lib/api';
import { useCareerStore } from '@/store/career-store';
import {
  CERT_LEVEL_LABELS,
  CERT_STATUS_LABELS,
  CERT_TYPE_LABELS,
  Certification,
  CertificationFilters,
  CertificationLevel,
  CertificationStatus,
  CertificationType,
} from '@/types/certifications';
import CertificationDetail from './CertificationDetail';

const STATUS_BADGE_CLASSES: Record<CertificationStatus, string> = {
  todo: 'bg-slate-700/60 text-slate-300 border-slate-600/50',
  in_progress: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  obtained: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
};

export default function CertificationsPanel() {
  const { setCertificationStatus, resetCertificationProgress } = useCareerStore();
  const [filters, setFilters] = useState<CertificationFilters>({});
  const [items, setItems] = useState<Certification[]>([]);
  const [publishers, setPublishers] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setError('');
    certificationsApi
      .list(filters)
      .then((data) => {
        if (cancelled) return;
        setItems(data);
        if (!filters.publisher && data.length > 0) {
          const unique = Array.from(new Set(data.map((c) => c.publisher))).sort();
          setPublishers((prev) => (unique.length >= prev.length ? unique : prev));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError('Chargement impossible — le backend est-il démarré ?');
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [filters]);

  const handleStatusChange = async (id: string, status: CertificationStatus) => {
    const updated = await setCertificationStatus(id, status);
    setItems((prev) =>
      prev.map((c) => (c.id === id ? { ...c, progress: updated } : c))
    );
  };

  const handleResetProgress = async (id: string) => {
    await resetCertificationProgress(id);
    setItems((prev) =>
      prev.map((c) => (c.id === id ? { ...c, progress: null } : c))
    );
  };

  const selectedCert = selectedId ? items.find((c) => c.id === selectedId) ?? null : null;

  if (selectedCert) {
    return (
      <CertificationDetail
        cert={selectedCert}
        onClose={() => setSelectedId(null)}
        onStatusChange={handleStatusChange}
        onResetProgress={handleResetProgress}
      />
    );
  }

  return (
    <div className="space-y-3">
      {/* Filtres compacts */}
      <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 space-y-2">
        <div className="grid grid-cols-2 gap-1.5">
          <select
            value={filters.publisher ?? ''}
            onChange={(e) =>
              setFilters((f) => ({ ...f, publisher: e.target.value || undefined }))
            }
            className="bg-slate-900 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500"
          >
            <option value="">Tous éditeurs</option>
            {publishers.map((pub) => (
              <option key={pub} value={pub}>
                {pub}
              </option>
            ))}
          </select>

          <select
            value={filters.type ?? ''}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                type: (e.target.value || undefined) as CertificationType | undefined,
              }))
            }
            className="bg-slate-900 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500"
          >
            <option value="">Tous types</option>
            {(Object.keys(CERT_TYPE_LABELS) as CertificationType[]).map((t) => (
              <option key={t} value={t}>
                {CERT_TYPE_LABELS[t]}
              </option>
            ))}
          </select>

          <select
            value={filters.level ?? ''}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                level: (e.target.value || undefined) as CertificationLevel | undefined,
              }))
            }
            className="bg-slate-900 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500"
          >
            <option value="">Tous niveaux</option>
            {(Object.keys(CERT_LEVEL_LABELS) as CertificationLevel[]).map((lvl) => (
              <option key={lvl} value={lvl}>
                {CERT_LEVEL_LABELS[lvl]}
              </option>
            ))}
          </select>

          <input
            type="number"
            min={0}
            placeholder="Coût max"
            value={filters.maxCost ?? ''}
            onChange={(e) => {
              const val = e.target.value;
              setFilters((f) => ({
                ...f,
                maxCost: val === '' ? undefined : Number(val),
              }));
            }}
            className="bg-slate-900 border border-slate-700 rounded-md px-2 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
          />
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={Boolean(filters.cpf)}
            onChange={(e) =>
              setFilters((f) => ({ ...f, cpf: e.target.checked ? true : undefined }))
            }
            className="rounded border-slate-700 bg-slate-900 text-blue-500 focus:ring-0"
          />
          <span>CPF uniquement</span>
        </label>
      </div>

      {error && <p className="text-xs text-red-400">{error}</p>}

      {isLoading ? (
        <p className="text-xs text-slate-500 text-center py-4">Chargement des certifications…</p>
      ) : items.length === 0 && !error ? (
        <p className="text-xs text-slate-500 text-center py-4">
          Aucune certification ne correspond aux filtres.
        </p>
      ) : (
        <ul className="space-y-2">
          {items.map((cert) => {
            const hasEstimated = cert.impact.components.some(
              (c) => c.available && c.estimated
            );
            return (
              <li key={cert.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(cert.id)}
                  className="w-full text-left bg-slate-800/60 hover:bg-slate-800 border border-slate-700/50 hover:border-slate-600 rounded-lg p-2.5 transition-colors space-y-1.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-white leading-snug">
                        {cert.name}
                      </p>
                      <p className="text-[11px] text-slate-400 mt-0.5 truncate">
                        {cert.publisher}
                      </p>
                    </div>
                    <div className="text-right flex-shrink-0">
                      <p className="text-base font-bold text-blue-400 leading-none">
                        {cert.impact.total !== null ? cert.impact.total : '—'}
                      </p>
                      <p className="text-[10px] text-slate-500 mt-0.5">
                        sur {Math.round(cert.impact.coverage * 100)} % des critères
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-1">
                    <span className="px-1.5 py-0.5 rounded text-[10px] bg-slate-700/60 text-slate-300 border border-slate-600/40">
                      {CERT_TYPE_LABELS[cert.type]}
                    </span>
                    {hasEstimated && (
                      <span className="px-1.5 py-0.5 rounded text-[10px] bg-amber-500/15 text-amber-300 border border-amber-500/30">
                        estimation IA
                      </span>
                    )}
                    {cert.progress && (
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] border ${
                          STATUS_BADGE_CLASSES[cert.progress.status]
                        }`}
                      >
                        {CERT_STATUS_LABELS[cert.progress.status]}
                      </span>
                    )}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
