'use client';

import { useState } from 'react';
import { useCareerStore } from '@/store/career-store';

// Pays couverts par Adzuna → salaires réels ; les autres → estimation IA
const COUNTRY_SUGGESTIONS = [
  'France', 'Allemagne', 'Royaume-Uni', 'Suisse', 'Pays-Bas', 'Belgique',
  'Espagne', 'Italie', 'Autriche', 'Pologne', 'Canada', 'États-Unis',
  'Australie', 'Nouvelle-Zélande', 'Singapour', 'Japon', 'Inde', 'Brésil',
];

const SENIORITY_OPTIONS = ['Junior', 'Confirmé', 'Senior', 'Lead / Staff'];

interface ScenarioFormProps {
  onDone: () => void;
}

export default function ScenarioForm({ onDone }: ScenarioFormProps) {
  const { addScenario } = useCareerStore();
  const [name, setName] = useState('');
  const [targetRole, setTargetRole] = useState('');
  const [targetField, setTargetField] = useState('');
  const [country, setCountry] = useState('France');
  const [city, setCity] = useState('');
  const [seniority, setSeniority] = useState('Confirmé');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetRole.trim()) { setError('Le poste cible est requis'); return; }
    if (!city.trim()) { setError('La ville est requise'); return; }

    try {
      await addScenario({
        name: name.trim() || `${targetRole.trim()} @ ${city.trim()}`,
        targetRole: targetRole.trim(),
        targetField: targetField.trim() || undefined,
        country: country.trim(),
        city: city.trim(),
        params: { seniority },
      });
      onDone();
    } catch {
      setError('Sauvegarde impossible — le serveur est-il démarré ?');
    }
  };

  const inputClass =
    'w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-orange-500 transition-colors';

  return (
    <form onSubmit={handleSubmit} className="space-y-2">
      <input
        type="text"
        value={targetRole}
        onChange={(e) => setTargetRole(e.target.value)}
        placeholder="Poste cible (ex: ML Engineer, CTO...)"
        className={inputClass}
      />
      <input
        type="text"
        value={targetField}
        onChange={(e) => setTargetField(e.target.value)}
        placeholder="Domaine (optionnel — ex: fintech, IA...)"
        className={inputClass}
      />
      <div className="flex gap-2">
        <input
          type="text"
          value={country}
          onChange={(e) => setCountry(e.target.value)}
          placeholder="Pays"
          list="country-suggestions"
          className={inputClass}
        />
        <datalist id="country-suggestions">
          {COUNTRY_SUGGESTIONS.map((c) => (
            <option key={c} value={c} />
          ))}
        </datalist>
        <input
          type="text"
          value={city}
          onChange={(e) => setCity(e.target.value)}
          placeholder="Ville"
          className={inputClass}
        />
      </div>
      <select
        value={seniority}
        onChange={(e) => setSeniority(e.target.value)}
        className={inputClass + ' appearance-none'}
      >
        {SENIORITY_OPTIONS.map((s) => (
          <option key={s} value={s}>Ancienneté visée : {s}</option>
        ))}
      </select>
      <input
        type="text"
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="Nom du scénario (optionnel)"
        className={inputClass}
      />

      {error && <p className="text-red-400 text-xs">{error}</p>}

      <div className="flex gap-2">
        <button
          type="submit"
          className="flex-1 py-2 bg-orange-600 hover:bg-orange-500 text-white text-sm font-medium rounded-lg transition-colors"
        >
          + Créer le scénario
        </button>
        <button
          type="button"
          onClick={onDone}
          className="px-3 py-2 border border-slate-700 text-slate-400 hover:text-white text-sm rounded-lg transition-colors"
        >
          Annuler
        </button>
      </div>
    </form>
  );
}
