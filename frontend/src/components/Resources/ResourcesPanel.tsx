'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import { useCareerStore } from '@/store/career-store';
import { resourcesApi } from '@/lib/api';
import { AggregatedResources, ResourceItem, SOURCE_LABELS } from '@/types/resources';
import ResourceCard from './ResourceCard';

export default function ResourcesPanel() {
  const { objectives, savedResources, saveResource, unsaveResource } = useCareerStore();
  const [query, setQuery] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [results, setResults] = useState<AggregatedResources | null>(null);
  const [error, setError] = useState('');
  const [showSaved, setShowSaved] = useState(false);

  const savedByUrl = new Map(savedResources.map((r) => [r.url, r.id]));

  const runSearch = async (q: string, context?: string) => {
    if (!q.trim()) return;
    setError('');
    setIsSearching(true);
    setShowSaved(false);
    try {
      const data = await resourcesApi.search(q.trim(), { context });
      setResults(data);
    } catch {
      setError('Recherche impossible — le serveur est-il démarré ?');
    } finally {
      setIsSearching(false);
    }
  };

  const toggleSave = async (item: ResourceItem) => {
    try {
      const savedId = savedByUrl.get(item.url);
      if (savedId) {
        await unsaveResource(savedId);
      } else {
        await saveResource(item);
      }
    } catch (err) {
      console.error('Sauvegarde de la ressource échouée :', err);
    }
  };

  const section = (label: string, items: ResourceItem[]) =>
    items.length > 0 && (
      <div>
        <p className="text-xs text-slate-500 mb-2 font-mono uppercase tracking-wider">{label}</p>
        <div className="space-y-2">
          {items.map((item) => (
            <ResourceCard
              key={item.url || item.title}
              item={item}
              isSaved={savedByUrl.has(item.url)}
              onToggleSave={() => toggleSave(item)}
            />
          ))}
        </div>
      </div>
    );

  return (
    <div className="space-y-4">
      {/* Search */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          runSearch(query);
        }}
        className="space-y-2"
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ex: Kubernetes, system design, Rust..."
          className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors"
        />
        <button
          type="submit"
          disabled={isSearching || !query.trim()}
          className="w-full py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
        >
          {isSearching ? (
            <>
              <motion.div
                className="w-3 h-3 border-2 border-white border-t-transparent rounded-full"
                animate={{ rotate: 360 }}
                transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
              />
              Recherche en cours...
            </>
          ) : (
            '🔎 Chercher des ressources'
          )}
        </button>
      </form>

      {/* Quick chips from objectives */}
      {objectives.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {objectives.map((obj) => (
            <button
              key={obj.id}
              onClick={() => {
                setQuery(obj.title);
                runSearch(obj.title, `Objectif de carrière : ${obj.title} à ${obj.location}`);
              }}
              disabled={isSearching}
              className="text-[10px] px-2 py-1 rounded-full border transition-colors disabled:opacity-50"
              style={{ borderColor: obj.color + '60', color: obj.color }}
            >
              🎯 {obj.title}
            </button>
          ))}
        </div>
      )}

      {/* Saved toggle */}
      <button
        onClick={() => setShowSaved(!showSaved)}
        className={`w-full py-1.5 text-xs rounded-lg border transition-colors ${
          showSaved
            ? 'bg-amber-500/10 border-amber-500/40 text-amber-400'
            : 'border-slate-700 text-slate-500 hover:text-slate-300'
        }`}
      >
        ★ Enregistrés ({savedResources.length})
      </button>

      {error && <p className="text-red-400 text-xs">{error}</p>}

      {/* Saved list */}
      {showSaved && (
        <div className="space-y-2">
          {savedResources.length === 0 && (
            <p className="text-slate-600 text-xs text-center py-2">
              Aucune ressource enregistrée — cliquez sur ☆ pour en garder une
            </p>
          )}
          {savedResources.map((r) => (
            <ResourceCard
              key={r.id}
              item={r}
              isSaved
              onToggleSave={() => unsaveResource(r.id).catch(console.error)}
            />
          ))}
        </div>
      )}

      {/* Results */}
      {!showSaved && results && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-4"
        >
          {/* Unavailable sources banner */}
          {results.unavailableSources.length > 0 && (
            <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-2.5">
              {results.unavailableSources.map((s) => (
                <p key={s.source} className="text-[10px] text-amber-400">
                  ⚠ Source {SOURCE_LABELS[s.source] ?? s.source} indisponible
                  {s.reason ? ` : ${s.reason}` : ''}
                </p>
              ))}
            </div>
          )}

          {section('🎬 Vidéos', results.videos)}
          {section('📄 Articles de recherche', results.papers)}
          {section('🎓 Formations (suggestions IA)', results.courses)}

          {results.videos.length + results.papers.length + results.courses.length === 0 && (
            <p className="text-slate-600 text-xs text-center py-2">Aucun résultat</p>
          )}
        </motion.div>
      )}

      {!showSaved && !results && !isSearching && (
        <p className="text-slate-600 text-xs text-center">
          Cherchez des vidéos YouTube, articles arXiv et formations pour progresser vers vos
          objectifs
        </p>
      )}
    </div>
  );
}
