'use client';

import { useState } from 'react';
import { trajectoriesApi } from '@/lib/api';
import { useCareerStore } from '@/store/career-store';
import { TrajectoriesResponse } from '@/types/trajectories';
import StarMap from './StarMap';
import TrajectoryDetail from './TrajectoryDetail';

export default function TrajectoriesPanel() {
  const [data, setData] = useState<TrajectoriesResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [creatingId, setCreatingId] = useState<string | null>(null);
  const [createdIds, setCreatedIds] = useState<string[]>([]);

  const handleCompute = async () => {
    setError('');
    setIsLoading(true);
    try {
      const res = await trajectoriesApi.get();
      setData(res);
      const current = res.nodes.find((n) => n.kind === 'current') ?? res.nodes[0];
      setSelectedId(current ? current.id : null);
    } catch {
      setError('Calcul impossible — le backend est-il disponible ?');
    } finally {
      setIsLoading(false);
    }
  };

  const selectedNode =
    data?.nodes.find((n) => n.id === selectedId) ?? null;

  const handleMakeObjective = async () => {
    if (!selectedNode) return;
    setError('');
    setCreatingId(selectedNode.id);
    try {
      await useCareerStore.getState().addObjective({
        title: selectedNode.label,
        location: 'France',
      });
      setCreatedIds((prev) =>
        prev.includes(selectedNode.id) ? prev : [...prev, selectedNode.id]
      );
    } catch {
      setError("Création de l'objectif impossible");
    } finally {
      setCreatingId(null);
    }
  };

  return (
    <div className="space-y-3">
      <button
        onClick={handleCompute}
        disabled={isLoading}
        className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-medium rounded-lg transition-colors"
      >
        {isLoading ? 'Calcul en cours...' : '🧭 Calculer mes trajectoires'}
      </button>

      {error && (
        <p className="text-red-400 text-xs">{error}</p>
      )}

      {data?.message && (
        <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-3 text-xs text-slate-300">
          {data.message}
        </div>
      )}

      {data?.unavailableSources && data.unavailableSources.length > 0 && (
        <div className="space-y-1">
          {data.unavailableSources.map((s) => (
            <div
              key={s.source}
              className="bg-amber-500/10 border border-amber-500/20 rounded-lg px-2.5 py-1.5 text-[11px] text-amber-300"
            >
              Source indisponible : {s.source}
              {s.reason ? ` — ${s.reason}` : ''}
            </div>
          ))}
        </div>
      )}

      {data && data.nodes.length > 0 && (
        <>
          <StarMap
            nodes={data.nodes}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
          {selectedNode && (
            <TrajectoryDetail
              node={selectedNode}
              onMakeObjective={handleMakeObjective}
              isCreating={creatingId === selectedNode.id}
              created={createdIds.includes(selectedNode.id)}
            />
          )}
        </>
      )}
    </div>
  );
}
