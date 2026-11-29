import { SourceStatus } from '@/types/resources';

export interface SourcedValue<T = unknown> {
  value: T | null;
  source: string | null;
  sourceUrl: string | null;
  checkedAt: string | null;
  estimated: boolean;
  note: string | null;
}

export interface SalaryValue {
  min: number;
  avg: number;
  max: number;
  currency: string;
  sample_size: number;
}

export interface CompetencesValue {
  common: string[];
  missing: string[];
}

export interface TimeValue {
  months: number | null;
  hours: number | null;
  certifications?: string[];
  covered?: number;
  total?: number;
}

export interface RomeMatchValue {
  code: string;
  label: string;
  score?: number;
}

export interface TrajectoryNode {
  id: string;
  label: string;
  romeCode: string | null;
  kind: 'current' | 'mobility' | 'ai_target';
  hops: number | null;
  parentId: string | null;
  aiTargetTitles: string[];
  romeMatch: SourcedValue<RomeMatchValue>;
  competences: SourcedValue<CompetencesValue>;
  estimatedTime: SourcedValue<TimeValue>;
  salary: SourcedValue<SalaryValue>;
  tension: SourcedValue<number>;
  offers: SourcedValue<number>;
  accessRate: SourcedValue<number>;
}

export interface TrajectoriesResponse {
  currentTitle: string | null;
  nodes: TrajectoryNode[];
  unavailableSources: SourceStatus[];
  message: string | null;
  generatedAt: string;
}
