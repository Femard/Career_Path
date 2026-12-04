import axios from 'axios';
import { authHeaders, handleUnauthorized } from '@/lib/auth';
import { CareerEvent, CareerPath, MarketInsight, Objective, Skill } from '@/types/career';
import {
  Certification,
  CertificationFilters,
  CertificationProgress,
  CertificationStatus,
} from '@/types/certifications';
import { AggregatedResources, ResourceItem, SavedResource, SourceStatus } from '@/types/resources';
import { ComparisonResult, Scenario, ScenarioCreate } from '@/types/simulation';

// Mettre à true pour tester l'UI sans backend
const USE_MOCK = false;

const api = axios.create({
  // En prod (Docker+Nginx), NEXT_PUBLIC_API_URL="" → URL relative (même origine)
  // En dev, fallback sur localhost:8000
  baseURL: process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000',
  timeout: 60000,
});

// Clé d'accès (utilisateur unique) envoyée sur chaque requête ; 401 → on efface et on redemande
api.interceptors.request.use((config) => {
  const headers = authHeaders();
  Object.entries(headers).forEach(([k, v]) => config.headers.set(k, v));
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error?.response?.status === 401) handleUnauthorized();
    return Promise.reject(error);
  },
);

// Les appels IA longs (génération de chemin / simulation) — aligné sur le
// proxy_read_timeout nginx de 180s
const AI_TIMEOUT = 180000;

// --- Mock data ---

const mockPath = (objective: string, location: string): CareerPath => ({
  steps: [
    {
      type: 'job',
      title: 'Poste intermédiaire Junior',
      duration_months: 18,
      salary_min: 34000,
      salary_max: 42000,
      year_estimate: new Date().getFullYear() + 1,
      description: 'Première étape vers votre objectif',
    },
    {
      type: 'formation',
      title: `Formation spécialisée — ${objective}`,
      provider: 'OpenClassrooms / AFPA',
      duration_months: 6,
      cost: 4000,
      year_estimate: new Date().getFullYear() + 2,
      description: 'Formation certifiante reconnue',
    },
    {
      type: 'job',
      title: 'Poste Senior / Confirmé',
      duration_months: 24,
      salary_min: 48000,
      salary_max: 62000,
      year_estimate: new Date().getFullYear() + 3,
      description: 'Montée en responsabilité',
    },
    {
      type: 'job',
      title: objective,
      duration_months: 0,
      salary_min: 60000,
      salary_max: 85000,
      year_estimate: new Date().getFullYear() + 5,
      description: `Objectif atteint à ${location}`,
    },
  ],
  market_insights: `Le marché pour "${objective}" à ${location} est en forte croissance (+12% en 2025). La demande dépasse l'offre, ce qui favorise les candidats avec une expérience mixte terrain + formation.`,
  confidence_score: 0.81,
  currency: 'EUR',
});

const mockMarket: MarketInsight = {
  topJobs: [
    { title: 'Ingénieur DevOps', demand: 'Très forte demande', growth: '+18%' },
    { title: 'Data Scientist', demand: 'Demande soutenue', growth: '+14%' },
    { title: 'Chef de projet IT', demand: 'Stable et croissant', growth: '+9%' },
    { title: 'Product Manager', demand: 'En forte hausse', growth: '+21%' },
    { title: 'Consultant Cloud', demand: 'Très recherché', growth: '+16%' },
  ],
  salaryByCity: [
    { city: 'Paris', min: 45000, avg: 62000, max: 90000 },
    { city: 'Lyon', min: 38000, avg: 52000, max: 72000 },
    { city: 'Bordeaux', min: 36000, avg: 48000, max: 68000 },
    { city: 'Toulouse', min: 37000, avg: 50000, max: 70000 },
    { city: 'Nantes', min: 35000, avg: 47000, max: 65000 },
  ],
  trendingFormations: [
    { title: 'MBA Management & Innovation', provider: 'HEC Paris Executive', relevance: 'Top pour transition vers management' },
    { title: 'Certification Cloud AWS / Azure', provider: 'Amazon / Microsoft', relevance: 'Indispensable en 2025' },
    { title: 'Executive Coach Professionnel', provider: 'ICF France', relevance: 'Complément leadership' },
  ],
  summary: 'Le marché français de l\'emploi est dynamique en 2025 avec une forte demande dans les métiers tech et hybrides. Les profils avec compétences transversales (tech + gestion) sont particulièrement valorisés, notamment à Paris et Lyon. Les salaires ont augmenté de 6% en moyenne cette année.',
  currency: 'EUR',
};

const mockResources = (q: string): AggregatedResources => ({
  videos: [
    {
      source: 'youtube',
      resourceType: 'video',
      title: `Tutoriel complet — ${q}`,
      url: 'https://www.youtube.com',
      author: 'Chaîne Tech',
      description: 'Vidéo de démonstration (mode mock)',
    },
  ],
  papers: [
    {
      source: 'arxiv',
      resourceType: 'paper',
      title: `A Survey of ${q}`,
      url: 'https://arxiv.org',
      author: 'J. Doe et al.',
      description: 'Article de démonstration (mode mock)',
    },
  ],
  courses: [
    {
      source: 'llm',
      resourceType: 'course',
      title: `Formation ${q}`,
      url: 'https://www.coursera.org',
      author: 'Coursera',
      description: 'Suggestion de démonstration (mode mock)',
    },
  ],
  unavailableSources: [],
});

// --- Objectives : mapping DTO backend (pathData) ↔ modèle frontend (path) ---

interface ObjectiveDTO {
  id: string;
  title: string;
  location: string;
  color: string;
  isVisible: boolean;
  pathData: CareerPath | null;
}

const toObjective = (dto: ObjectiveDTO): Objective => ({
  id: dto.id,
  title: dto.title,
  location: dto.location,
  color: dto.color,
  isVisible: dto.isVisible,
  path: dto.pathData ?? undefined,
});

// --- API functions ---

export const eventsApi = {
  list: async (): Promise<CareerEvent[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/events/');
    return data;
  },
  create: async (event: Omit<CareerEvent, 'id'>): Promise<CareerEvent> => {
    if (USE_MOCK) return { ...event, id: crypto.randomUUID() };
    const { data } = await api.post('/api/events/', event);
    return data;
  },
  update: async (id: string, patch: Partial<Omit<CareerEvent, 'id'>>): Promise<CareerEvent> => {
    if (USE_MOCK) return { ...(patch as CareerEvent), id };
    const { data } = await api.put(`/api/events/${id}`, patch);
    return data;
  },
  delete: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/events/${id}`);
  },
};

export const objectivesApi = {
  list: async (): Promise<Objective[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get<ObjectiveDTO[]>('/api/objectives/');
    return data.map(toObjective);
  },
  create: async (objective: { title: string; location: string; color: string }): Promise<Objective> => {
    if (USE_MOCK) return { ...objective, id: crypto.randomUUID(), isVisible: true };
    const { data } = await api.post<ObjectiveDTO>('/api/objectives/', objective);
    return toObjective(data);
  },
  update: async (
    id: string,
    patch: { pathData?: CareerPath | null; isVisible?: boolean; color?: string }
  ): Promise<Objective> => {
    if (USE_MOCK) return { id, title: '', location: '', color: '', isVisible: true };
    const { data } = await api.patch<ObjectiveDTO>(`/api/objectives/${id}`, patch);
    return toObjective(data);
  },
  delete: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/objectives/${id}`);
  },
};

export const pathsApi = {
  generate: async (params: {
    career_history: CareerEvent[];
    objective_title: string;
    location: string;
  }): Promise<CareerPath> => {
    if (USE_MOCK) {
      await new Promise((r) => setTimeout(r, 1500)); // simule le délai IA
      return mockPath(params.objective_title, params.location);
    }
    const { data } = await api.post('/api/paths/generate', params, { timeout: AI_TIMEOUT });
    return data;
  },
};

export const marketApi = {
  insights: async (params: {
    career_history: CareerEvent[];
    objectives: Pick<Objective, 'title' | 'location'>[];
  }): Promise<MarketInsight> => {
    if (USE_MOCK) {
      await new Promise((r) => setTimeout(r, 2000)); // simule le délai
      return mockMarket;
    }
    const { data } = await api.post('/api/market/insights', params, { timeout: AI_TIMEOUT });
    return data;
  },
};

export const resourcesApi = {
  search: async (
    q: string,
    options: { context?: string; categories?: string[] } = {}
  ): Promise<AggregatedResources> => {
    if (USE_MOCK) {
      await new Promise((r) => setTimeout(r, 800));
      return mockResources(q);
    }
    const { data } = await api.get('/api/resources/search', {
      params: {
        q,
        context: options.context,
        categories: options.categories?.join(','),
      },
      timeout: AI_TIMEOUT, // l'expansion de requête + cours IA peuvent être lents
    });
    return data;
  },
  status: async (): Promise<SourceStatus[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/resources/status');
    return data;
  },
  listSaved: async (): Promise<SavedResource[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/resources/saved');
    return data;
  },
  save: async (item: ResourceItem, objectiveId?: string): Promise<SavedResource> => {
    if (USE_MOCK) return { ...item, id: crypto.randomUUID() };
    const { data } = await api.post('/api/resources/saved', { ...item, objectiveId });
    return data;
  },
  unsave: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/resources/saved/${id}`);
  },
};

export const simulationsApi = {
  list: async (): Promise<Scenario[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/simulations/');
    return data;
  },
  create: async (scenario: ScenarioCreate): Promise<Scenario> => {
    if (USE_MOCK) {
      return { ...scenario, params: scenario.params ?? {}, id: crypto.randomUUID(), status: 'draft' };
    }
    const { data } = await api.post('/api/simulations/', scenario);
    return data;
  },
  generate: async (id: string): Promise<Scenario> => {
    const { data } = await api.post(`/api/simulations/${id}/generate`, null, { timeout: AI_TIMEOUT });
    return data;
  },
  compare: async (ids: string[]): Promise<ComparisonResult> => {
    const { data } = await api.post('/api/simulations/compare', { ids }, { timeout: AI_TIMEOUT });
    return data;
  },
  delete: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/simulations/${id}`);
  },
};

export const skillsApi = {
  list: async (): Promise<Skill[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/skills/');
    return data;
  },
  create: async (skill: Omit<Skill, 'id'>): Promise<Skill> => {
    if (USE_MOCK) return { ...skill, id: crypto.randomUUID() };
    const { data } = await api.post('/api/skills/', skill);
    return data;
  },
  update: async (id: string, patch: Partial<Omit<Skill, 'id'>>): Promise<Skill> => {
    if (USE_MOCK) return { ...(patch as Skill), id };
    const { data } = await api.put(`/api/skills/${id}`, patch);
    return data;
  },
  delete: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/skills/${id}`);
  },
  gapAnalysis: async (objectiveTitle: string, location?: string) => {
    const { data } = await api.post(
      '/api/skills/gap-analysis',
      { objectiveTitle, location },
      { timeout: AI_TIMEOUT }
    );
    return data as import('@/types/simulation').SkillGap;
  },
};

export const certificationsApi = {
  list: async (filters: CertificationFilters = {}): Promise<Certification[]> => {
    if (USE_MOCK) return [];
    const params: Record<string, string | number | boolean> = {};
    if (filters.publisher) params.publisher = filters.publisher;
    if (filters.type) params.type = filters.type;
    if (filters.maxCost !== undefined && !Number.isNaN(filters.maxCost)) {
      params.max_cost = filters.maxCost;
    }
    if (filters.cpf !== undefined) params.cpf = filters.cpf;
    if (filters.level) params.level = filters.level;
    const { data } = await api.get('/api/certifications/', {
      params,
      timeout: AI_TIMEOUT,
    });
    return data;
  },
  get: async (id: string): Promise<Certification> => {
    const { data } = await api.get(`/api/certifications/${id}`, {
      timeout: AI_TIMEOUT,
    });
    return data;
  },
  listProgress: async (): Promise<CertificationProgress[]> => {
    if (USE_MOCK) return [];
    const { data } = await api.get('/api/certifications/progress');
    return data;
  },
  updateProgress: async (
    id: string,
    body: {
      status: CertificationStatus;
      startedAt?: string | null;
      obtainedAt?: string | null;
      notes?: string | null;
    }
  ): Promise<CertificationProgress> => {
    if (USE_MOCK) return { certificationId: id, ...body };
    const { data } = await api.put(`/api/certifications/${id}/progress`, body);
    return data;
  },
  resetProgress: async (id: string): Promise<void> => {
    if (USE_MOCK) return;
    await api.delete(`/api/certifications/${id}/progress`);
  },
};
