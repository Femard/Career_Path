'use client';

import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import PathCanvas from '@/components/PathCanvas/PathCanvas';
import EventForm from '@/components/Forms/EventForm';
import ObjectiveForm from '@/components/Forms/ObjectiveForm';
import EventList from '@/components/Sidebar/EventList';
import ObjectiveList from '@/components/Sidebar/ObjectiveList';
import MarketPanel from '@/components/Market/MarketPanel';
import ResourcesPanel from '@/components/Resources/ResourcesPanel';
import SimulationsPanel from '@/components/Simulations/SimulationsPanel';
import ComparisonView from '@/components/Simulations/ComparisonView';
import SkillsPanel from '@/components/Skills/SkillsPanel';
import CertificationsPanel from '@/components/Certifications/CertificationsPanel';
import DashboardPanel from '@/components/Dashboard/DashboardPanel';
import AccessKeyScreen from '@/components/Auth/AccessKeyScreen';
import {
  authHeaders,
  clearAccessKey,
  getAccessKey,
  setAccessKey,
  UNAUTHORIZED_EVENT,
} from '@/lib/auth';
import { useCareerStore } from '@/store/career-store';

type Tab =
  | 'dashboard'
  | 'events'
  | 'objectives'
  | 'skills'
  | 'certifications'
  | 'resources'
  | 'simulations'
  | 'market';

const TABS: { id: Tab; label: string; emoji: string }[] = [
  { id: 'dashboard', label: 'Accueil', emoji: '🏠' },
  { id: 'events', label: 'Parcours', emoji: '📍' },
  { id: 'objectives', label: 'Objectifs', emoji: '🎯' },
  { id: 'skills', label: 'Compétences', emoji: '🛠️' },
  { id: 'certifications', label: 'Certifs', emoji: '🎓' },
  { id: 'resources', label: 'Ressources', emoji: '📚' },
  { id: 'simulations', label: 'Simulations', emoji: '🔀' },
  { id: 'market', label: 'Marché', emoji: '📊' },
];

type AiProvider = 'claude' | 'gemini' | 'ollama';

interface AiInfo {
  provider: AiProvider;
  model: string;
  base_url?: string;
}

const PROVIDER_BADGE: Record<AiProvider, { label: string; className: string }> = {
  claude: { label: 'Claude', className: 'bg-blue-500/10 text-blue-400 border border-blue-500/20' },
  gemini: { label: 'Gemini', className: 'bg-violet-500/10 text-violet-400 border border-violet-500/20' },
  ollama: { label: 'Ollama', className: 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' },
};

export default function Home() {
  const [activeTab, setActiveTab] = useState<Tab>('dashboard');
  const [aiInfo, setAiInfo] = useState<AiInfo | null>(null);
  const [needsKey, setNeedsKey] = useState(false);
  const [keyError, setKeyError] = useState<string | null>(null);
  const [hasKey, setHasKey] = useState(false);
  const { events, objectives, isHydrated, hydrate, comparison } = useCareerStore();

  const bootstrap = () => {
    setHasKey(!!getAccessKey());
    const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';
    fetch(`${apiUrl}/api/config`, { headers: authHeaders() })
      .then((r) => {
        if (r.status === 401) {
          const hadKey = !!getAccessKey();
          clearAccessKey();
          setHasKey(false);
          setKeyError(hadKey ? 'Clé invalide' : null);
          setNeedsKey(true);
          return;
        }
        hydrate();
        if (!r.ok) return;
        return r.json().then((data: AiInfo) => setAiInfo(data));
      })
      .catch(() => hydrate()); // backend offline → pas d'indicateur, mode démo inchangé
  };

  useEffect(() => {
    bootstrap();
    const onUnauthorized = () => {
      setHasKey(false);
      setKeyError(null);
      setNeedsKey(true);
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleKeySubmit = (key: string) => {
    setAccessKey(key);
    setNeedsKey(false);
    setKeyError(null);
    bootstrap();
  };

  const handleLogout = () => {
    clearAccessKey();
    window.location.reload();
  };

  if (needsKey) {
    return <AccessKeyScreen onSubmit={handleKeySubmit} error={keyError} />;
  }

  return (
    <div className="flex h-screen overflow-hidden bg-[#0a0a0f]">
      {/* Sidebar */}
      <div className="w-80 flex-shrink-0 flex flex-col bg-[#0d1117] border-r border-slate-800/60">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-800/60">
          <div className="flex items-center gap-2 mb-1">
            <div className="w-6 h-6 bg-blue-500 rounded-md flex items-center justify-center">
              <span className="text-xs">🗺️</span>
            </div>
            <h1 className="text-sm font-bold text-white tracking-tight">Career Path</h1>
            {!isHydrated && (
              <motion.div
                className="w-3 h-3 border border-slate-600 border-t-blue-400 rounded-full ml-auto"
                animate={{ rotate: 360 }}
                transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
                title="Synchronisation..."
              />
            )}
          </div>
          <p className="text-xs text-slate-500">Votre gestionnaire de carrière personnel</p>
        </div>

        {/* Tabs — grille 2 lignes */}
        <div className="grid grid-cols-4 gap-0.5 p-1.5 border-b border-slate-800/60">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`py-1.5 px-0.5 text-[10px] font-medium rounded-md transition-colors flex flex-col items-center gap-0.5 ${
                activeTab === tab.id
                  ? 'bg-blue-500/15 text-white border border-blue-500/40'
                  : 'text-slate-500 hover:text-slate-300 border border-transparent'
              }`}
            >
              <span className="text-sm leading-none">{tab.emoji}</span>
              <span>{tab.label}</span>
            </button>
          ))}
        </div>

        {/* Tab content */}
        <div className="flex-1 overflow-y-auto px-4 py-4">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.15 }}
            >
              {activeTab === 'dashboard' && (
                <DashboardPanel onNavigate={(tab) => setActiveTab(tab as Tab)} />
              )}

              {activeTab === 'events' && (
                <div className="space-y-4">
                  <EventForm />
                  <div className="border-t border-slate-800/60 pt-3">
                    <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-2">
                      Votre parcours
                    </p>
                    <EventList />
                  </div>
                </div>
              )}

              {activeTab === 'objectives' && (
                <div className="space-y-4">
                  <ObjectiveForm />
                  <div className="border-t border-slate-800/60 pt-3">
                    <p className="text-xs text-slate-600 uppercase tracking-wider font-mono mb-2">
                      Chemins définis
                    </p>
                    <ObjectiveList />
                  </div>
                </div>
              )}

              {activeTab === 'skills' && <SkillsPanel />}
              {activeTab === 'certifications' && <CertificationsPanel />}
              {activeTab === 'resources' && <ResourcesPanel />}
              {activeTab === 'simulations' && <SimulationsPanel />}
              {activeTab === 'market' && <MarketPanel />}
            </motion.div>
          </AnimatePresence>
        </div>

        {/* Footer — AI provider badge */}
        <div className="px-5 py-3 border-t border-slate-800/40 flex items-center justify-center gap-2">
          {aiInfo ? (
            <span
              className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-md text-xs font-mono ${PROVIDER_BADGE[aiInfo.provider].className}`}
            >
              <span className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
              {`${PROVIDER_BADGE[aiInfo.provider].label} · ${aiInfo.model}`}
            </span>
          ) : (
            <span className="text-xs text-slate-700">Mode démo</span>
          )}
          {hasKey && (
            <button
              onClick={handleLogout}
              className="text-[10px] text-slate-600 hover:text-slate-400"
              title="Effacer la clé d'accès"
            >
              Se déconnecter
            </button>
          )}
        </div>
      </div>

      {/* Main area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top bar */}
        <div className="px-6 py-3 border-b border-slate-800/40 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-medium text-slate-300">
              {comparison ? 'Comparaison de scénarios' : 'Frise chronologique'}
            </h2>
            {!comparison && events.length > 0 && (
              <span className="text-xs text-slate-600 font-mono">
                {events[0]?.startYear} → {events[events.length - 1]?.isCurrent ? 'maintenant' : events[events.length - 1]?.endYear ?? events[events.length - 1]?.startYear}
              </span>
            )}
          </div>

          {/* Legend */}
          {!comparison && (
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-1.5">
                <div className="w-8 h-0.5 bg-blue-400 rounded" />
                <span className="text-xs text-slate-500">Parcours</span>
              </div>
              {objectives.slice(0, 3).map((obj) => (
                <div key={obj.id} className="flex items-center gap-1.5">
                  <div
                    className="w-8 h-0.5 rounded"
                    style={{
                      background: `repeating-linear-gradient(90deg, ${obj.color} 0, ${obj.color} 6px, transparent 6px, transparent 12px)`,
                    }}
                  />
                  <span className="text-xs text-slate-500 max-w-16 truncate">{obj.title}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Canvas / Comparison */}
        <div className="flex-1 overflow-auto p-6">
          {comparison ? (
            <ComparisonView />
          ) : (
            <div className="min-h-full flex items-center">
              <div className="w-full">
                <PathCanvas />
              </div>
            </div>
          )}
        </div>

        {/* Bottom info bar */}
        {!comparison && events.length === 0 && isHydrated && (
          <div className="px-6 py-4 border-t border-slate-800/40">
            <div className="flex items-center gap-6 justify-center">
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <span>1.</span>
                <span>Ajoutez vos événements dans l&apos;onglet <strong className="text-slate-500">Parcours</strong></span>
              </div>
              <div className="w-px h-4 bg-slate-800" />
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <span>2.</span>
                <span>Définissez vos <strong className="text-slate-500">Objectifs</strong> avec l&apos;IA</span>
              </div>
              <div className="w-px h-4 bg-slate-800" />
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <span>3.</span>
                <span>Simulez et explorez les <strong className="text-slate-500">Ressources</strong></span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
