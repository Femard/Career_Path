export type ResourceSource = 'youtube' | 'arxiv' | 'adzuna' | 'llm';
export type ResourceType = 'video' | 'paper' | 'course' | 'article' | 'job';

export interface ResourceItem {
  source: ResourceSource;
  resourceType: ResourceType;
  title: string;
  url: string;
  author?: string | null;
  description?: string | null;
  thumbnailUrl?: string | null;
  publishedAt?: string | null;
  extra?: Record<string, unknown>;
}

export interface SourceStatus {
  source: string;
  available: boolean;
  reason?: string | null;
}

export interface AggregatedResources {
  videos: ResourceItem[];
  papers: ResourceItem[];
  courses: ResourceItem[];
  unavailableSources: SourceStatus[];
}

export interface SavedResource extends ResourceItem {
  id: string;
  objectiveId?: string | null;
}

export const SOURCE_LABELS: Record<string, string> = {
  youtube: 'YouTube',
  arxiv: 'arXiv',
  adzuna: 'Adzuna',
  llm: 'Suggestions IA',
};
