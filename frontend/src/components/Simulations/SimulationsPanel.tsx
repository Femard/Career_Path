'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import { useCareerStore } from '@/store/career-store';
import ScenarioForm from './ScenarioForm';
import ScenarioCard from './ScenarioCard';

export default function SimulationsPanel() {
  const {
    scenarios,
    generatingScenarioIds,
    removeScenario,
    generateScenario,
    runComparison,
    isComparisonLoading,
  } = useCareerStore();
  const [showForm, setShowForm] = useState(false);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [error, setError] = useState('');

  const toggleCompare = (id: string) => {
    setCompareIds((ids) =>
      ids.includes(id) ? ids.filter((x) => x !== id) : ids.length < 3 ? [...ids, id] : ids
    );
  };

  const handleGenerate = async (id: string) => {
    setError('');
    try {
      await generateScenario(id);
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail || 'Erreur de simulation — le serveur est-il démarré ?');
    }
  };

  const handleCompare = async () => {
    setError('');
    try {
      await runComparison(compareIds);
    } catch {
      setError('Comparaison impossible');
    }
  };

  return (
    <div className="space-y-4">
      {showForm ? (
        <ScenarioForm onDone={() => setShowForm(false)} />
      ) : (
        <button
          onClick={() => setShowForm(true)}
          className="w-full py-2 bg-orange-600 hover:bg-orange-500 text-white text-sm font-medium rounded-lg transition-colors"
        >
          + Nouveau scénario
        </button>
      )}

      <p className="text-slate-600 text-xs text-center">
        Simulez un changement de pays, ville, poste ou domaine : salaire, coût de la vie,
        compétences à acquérir et plan de transition
      </p>

      {error && <p className="text-red-400 text-xs">{error}</p>}

      {/* Compare bar */}
      {scenarios.filter((s) => s.status === 'ready').length >= 2 && (
        <button
          onClick={handleCompare}
          disabled={compareIds.length < 2 || isComparisonLoading}
          className="w-full py-2 bg-violet-600 hover:bg-violet-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
        >
          {isComparisonLoading ? (
            <>
              <motion.div
                className="w-3 h-3 border-2 border-white border-t-transparent rounded-full"
                animate={{ rotate: 360 }}
                transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
              />
              Comparaison en cours...
            </>
          ) : (
            `⚖ Comparer (${compareIds.length}/3 sélectionnés)`
          )}
        </button>
      )}

      {/* Scenario list */}
      <div className="space-y-2">
        {scenarios.length === 0 && !showForm && (
          <p className="text-slate-600 text-xs text-center py-2">Aucun scénario créé</p>
        )}
        {scenarios.map((scenario) => (
          <ScenarioCard
            key={scenario.id}
            scenario={scenario}
            isGenerating={generatingScenarioIds.includes(scenario.id)}
            compareChecked={compareIds.includes(scenario.id)}
            compareDisabled={compareIds.length >= 3}
            onToggleCompare={() => toggleCompare(scenario.id)}
            onGenerate={() => handleGenerate(scenario.id)}
            onDelete={() => {
              setCompareIds((ids) => ids.filter((x) => x !== scenario.id));
              removeScenario(scenario.id).catch(console.error);
            }}
          />
        ))}
      </div>
    </div>
  );
}
