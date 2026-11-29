export type CertificationType = 'certification' | 'badge' | 'formation' | 'titre_rncp';
export type CertificationLevel = 'debutant' | 'intermediaire' | 'avance';
export type CertificationStatus = 'todo' | 'in_progress' | 'obtained';

export interface ScoreComponent {
  key: 'demand' | 'salary' | 'fit' | 'cost';
  label: string;
  value: number | null;
  weight: number;
  available: boolean;
  estimated: boolean;
  explanation: string;
  source: string;
  sourceUrl?: string | null;
  checkedAt?: string | null;
}

export interface ImpactScore {
  total: number | null;
  coverage: number;
  components: ScoreComponent[];
}

export interface CertificationProgress {
  certificationId: string;
  name?: string | null;
  status: CertificationStatus;
  startedAt?: string | null;
  obtainedAt?: string | null;
  notes?: string | null;
}

export interface Certification {
  id: string;
  name: string;
  publisher: string;
  type: CertificationType;
  cost: number | null;
  currency: string;
  durationHours: number | null;
  level: CertificationLevel;
  skills: string[];
  roles: string[];
  cpfEligible: boolean;
  url: string;
  sourceUrl: string;
  checkedAt: string;
  searchQuery: string;
  notes?: string | null;
  impact: ImpactScore;
  progress?: CertificationProgress | null;
}

export interface CertificationFilters {
  publisher?: string;
  type?: CertificationType;
  maxCost?: number;
  cpf?: boolean;
  level?: CertificationLevel;
}

export const CERT_TYPE_LABELS: Record<CertificationType, string> = {
  certification: 'Certification',
  badge: 'Badge',
  formation: 'Formation',
  titre_rncp: 'Titre RNCP',
};

export const CERT_LEVEL_LABELS: Record<CertificationLevel, string> = {
  debutant: 'Débutant',
  intermediaire: 'Intermédiaire',
  avance: 'Avancé',
};

export const CERT_STATUS_LABELS: Record<CertificationStatus, string> = {
  todo: 'À faire',
  in_progress: 'En cours',
  obtained: 'Obtenue',
};
