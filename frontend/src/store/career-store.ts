import { create } from 'zustand';
import { CareerEvent, MarketInsight, Objective, OBJECTIVE_COLORS, Skill } from '@/types/career';
import { CertificationProgress, CertificationStatus } from '@/types/certifications';
import { SavedResource } from '@/types/resources';
import { ComparisonResult, Scenario, ScenarioCreate } from '@/types/simulation';
import {
  certificationsApi,
  eventsApi,
  objectivesApi,
  resourcesApi,
  simulationsApi,
  skillsApi,
} from '@/lib/api';
import { ResourceItem } from '@/types/resources';

const MIGRATED_FLAG = 'career-path-migrated';
const LEGACY_STORE_KEY = 'career-path-store';

interface LegacyState {
  events?: CareerEvent[];
  objectives?: Objective[];
}

interface CareerStore {
  isHydrated: boolean;
  events: CareerEvent[];
  objectives: Objective[];
  marketInsight: MarketInsight | null;
  isMarketLoading: boolean;
  savedResources: SavedResource[];
  scenarios: Scenario[];
  generatingScenarioIds: string[];
  comparison: ComparisonResult | null;
  isComparisonLoading: boolean;
  skills: Skill[];
  certificationProgress: CertificationProgress[];

  hydrate: () => Promise<void>;

  addEvent: (event: Omit<CareerEvent, 'id'>) => Promise<void>;
  removeEvent: (id: string) => Promise<void>;
  updateEvent: (id: string, event: Partial<Omit<CareerEvent, 'id'>>) => Promise<void>;

  addObjective: (objective: { title: string; location: string }) => Promise<Objective | null>;
  removeObjective: (id: string) => Promise<void>;
  setObjectivePath: (id: string, path: Objective['path']) => Promise<void>;
  setObjectiveLoading: (id: string, loading: boolean) => void;
  toggleObjectiveVisibility: (id: string) => Promise<void>;

  setMarketInsight: (insight: MarketInsight | null) => void;
  setMarketLoading: (loading: boolean) => void;

  saveResource: (item: ResourceItem, objectiveId?: string) => Promise<void>;
  unsaveResource: (id: string) => Promise<void>;

  addScenario: (scenario: ScenarioCreate) => Promise<Scenario | null>;
  removeScenario: (id: string) => Promise<void>;
  generateScenario: (id: string) => Promise<Scenario | null>;
  runComparison: (ids: string[]) => Promise<void>;
  clearComparison: () => void;

  addSkill: (skill: Omit<Skill, 'id'>) => Promise<void>;
  updateSkill: (id: string, patch: Partial<Omit<Skill, 'id'>>) => Promise<void>;
  removeSkill: (id: string) => Promise<void>;

  setCertificationStatus: (id: string, status: CertificationStatus) => Promise<CertificationProgress>;
  resetCertificationProgress: (id: string) => Promise<void>;
}

/**
 * Migration unique : les anciennes versions stockaient tout dans localStorage
 * (zustand persist). Si le serveur est vide et qu'un ancien état existe, on le
 * pousse vers l'API. localStorage n'est jamais effacé (sécurité anti-perte) —
 * seul un drapeau marque la migration comme faite.
 */
async function migrateLegacyLocalStorage(): Promise<boolean> {
  if (typeof window === 'undefined') return false;
  if (localStorage.getItem(MIGRATED_FLAG)) return false;

  const raw = localStorage.getItem(LEGACY_STORE_KEY);
  if (!raw) {
    localStorage.setItem(MIGRATED_FLAG, '1');
    return false;
  }

  let legacy: LegacyState;
  try {
    legacy = JSON.parse(raw)?.state ?? {};
  } catch {
    localStorage.setItem(MIGRATED_FLAG, '1');
    return false;
  }

  const events = legacy.events ?? [];
  const objectives = legacy.objectives ?? [];
  if (events.length === 0 && objectives.length === 0) {
    localStorage.setItem(MIGRATED_FLAG, '1');
    return false;
  }

  for (const event of events) {
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    const { id, ...payload } = event;
    await eventsApi.create(payload);
  }
  for (const objective of objectives) {
    const created = await objectivesApi.create({
      title: objective.title,
      location: objective.location,
      color: objective.color,
    });
    if (objective.path) {
      await objectivesApi.update(created.id, { pathData: objective.path });
    }
    if (objective.isVisible === false) {
      await objectivesApi.update(created.id, { isVisible: false });
    }
  }

  localStorage.setItem(MIGRATED_FLAG, '1');
  console.info(`Migration localStorage → serveur : ${events.length} événements, ${objectives.length} objectifs`);
  return true;
}

export const useCareerStore = create<CareerStore>()((set, get) => ({
  isHydrated: false,
  events: [],
  objectives: [],
  marketInsight: null,
  isMarketLoading: false,
  savedResources: [],
  scenarios: [],
  generatingScenarioIds: [],
  comparison: null,
  isComparisonLoading: false,
  skills: [],
  certificationProgress: [],

  hydrate: async () => {
    try {
      let [events, objectives] = await Promise.all([eventsApi.list(), objectivesApi.list()]);

      if (events.length === 0 && objectives.length === 0) {
        try {
          const migrated = await migrateLegacyLocalStorage();
          if (migrated) {
            [events, objectives] = await Promise.all([eventsApi.list(), objectivesApi.list()]);
          }
        } catch (err) {
          console.error('Migration localStorage → serveur échouée (les données locales sont conservées) :', err);
        }
      }

      const [savedResources, scenarios, skills, certificationProgress] = await Promise.all([
        resourcesApi.listSaved().catch(() => []),
        simulationsApi.list().catch(() => []),
        skillsApi.list().catch(() => []),
        certificationsApi.listProgress().catch(() => []),
      ]);

      set({
        events,
        objectives,
        savedResources,
        scenarios,
        skills,
        certificationProgress,
        isHydrated: true,
      });
    } catch (err) {
      console.error('Hydratation depuis le serveur échouée (backend hors ligne ?) :', err);
      set({ isHydrated: true });
    }
  },

  addEvent: async (event) => {
    const created = await eventsApi.create(event);
    set((state) => ({
      events: [...state.events, created].sort((a, b) => a.startYear - b.startYear),
    }));
  },

  removeEvent: async (id) => {
    await eventsApi.delete(id);
    set((state) => ({ events: state.events.filter((e) => e.id !== id) }));
  },

  updateEvent: async (id, patch) => {
    const updated = await eventsApi.update(id, patch);
    set((state) => ({
      events: state.events
        .map((e) => (e.id === id ? updated : e))
        .sort((a, b) => a.startYear - b.startYear),
    }));
  },

  addObjective: async (objective) => {
    const { objectives } = get();
    const color = OBJECTIVE_COLORS[objectives.length % OBJECTIVE_COLORS.length];
    const created = await objectivesApi.create({ ...objective, color });
    set((state) => ({ objectives: [...state.objectives, created] }));
    return created;
  },

  removeObjective: async (id) => {
    await objectivesApi.delete(id);
    set((state) => ({ objectives: state.objectives.filter((o) => o.id !== id) }));
  },

  setObjectivePath: async (id, path) => {
    // Mise à jour optimiste : le chemin vient d'être généré, on l'affiche tout de suite
    set((state) => ({
      objectives: state.objectives.map((o) => (o.id === id ? { ...o, path } : o)),
    }));
    try {
      await objectivesApi.update(id, { pathData: path ?? null });
    } catch (err) {
      console.error('Sauvegarde du chemin échouée :', err);
    }
  },

  setObjectiveLoading: (id, isLoading) =>
    set((state) => ({
      objectives: state.objectives.map((o) => (o.id === id ? { ...o, isLoading } : o)),
    })),

  toggleObjectiveVisibility: async (id) => {
    const objective = get().objectives.find((o) => o.id === id);
    if (!objective) return;
    const isVisible = !objective.isVisible;
    set((state) => ({
      objectives: state.objectives.map((o) => (o.id === id ? { ...o, isVisible } : o)),
    }));
    try {
      await objectivesApi.update(id, { isVisible });
    } catch (err) {
      console.error('Sauvegarde de la visibilité échouée :', err);
    }
  },

  setMarketInsight: (marketInsight) => set({ marketInsight }),
  setMarketLoading: (isMarketLoading) => set({ isMarketLoading }),

  saveResource: async (item, objectiveId) => {
    const saved = await resourcesApi.save(item, objectiveId);
    set((state) => ({ savedResources: [saved, ...state.savedResources] }));
  },

  unsaveResource: async (id) => {
    await resourcesApi.unsave(id);
    set((state) => ({ savedResources: state.savedResources.filter((r) => r.id !== id) }));
  },

  addScenario: async (scenario) => {
    const created = await simulationsApi.create(scenario);
    set((state) => ({ scenarios: [...state.scenarios, created] }));
    return created;
  },

  removeScenario: async (id) => {
    await simulationsApi.delete(id);
    set((state) => ({ scenarios: state.scenarios.filter((s) => s.id !== id) }));
  },

  generateScenario: async (id) => {
    set((state) => ({ generatingScenarioIds: [...state.generatingScenarioIds, id] }));
    try {
      const updated = await simulationsApi.generate(id);
      set((state) => ({
        scenarios: state.scenarios.map((s) => (s.id === id ? updated : s)),
      }));
      return updated;
    } catch (err) {
      // Le backend a persisté status="error" — on recharge pour l'afficher
      try {
        const scenarios = await simulationsApi.list();
        set({ scenarios });
      } catch {
        /* backend injoignable */
      }
      throw err;
    } finally {
      set((state) => ({
        generatingScenarioIds: state.generatingScenarioIds.filter((x) => x !== id),
      }));
    }
  },

  runComparison: async (ids) => {
    set({ isComparisonLoading: true });
    try {
      const comparison = await simulationsApi.compare(ids);
      set({ comparison });
    } finally {
      set({ isComparisonLoading: false });
    }
  },

  clearComparison: () => set({ comparison: null }),

  addSkill: async (skill) => {
    const created = await skillsApi.create(skill);
    set((state) => ({ skills: [...state.skills, created] }));
  },

  updateSkill: async (id, patch) => {
    const updated = await skillsApi.update(id, patch);
    set((state) => ({ skills: state.skills.map((s) => (s.id === id ? updated : s)) }));
  },

  removeSkill: async (id) => {
    await skillsApi.delete(id);
    set((state) => ({ skills: state.skills.filter((s) => s.id !== id) }));
  },

  setCertificationStatus: async (id, status) => {
    const updated = await certificationsApi.updateProgress(id, { status });
    set((state) => {
      const exists = state.certificationProgress.some((p) => p.certificationId === id);
      return {
        certificationProgress: exists
          ? state.certificationProgress.map((p) => (p.certificationId === id ? updated : p))
          : [updated, ...state.certificationProgress],
      };
    });
    return updated;
  },

  resetCertificationProgress: async (id) => {
    await certificationsApi.resetProgress(id);
    set((state) => ({
      certificationProgress: state.certificationProgress.filter((p) => p.certificationId !== id),
    }));
  },
}));
