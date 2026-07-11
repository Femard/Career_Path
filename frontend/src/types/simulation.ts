import { PathStep } from './career';

export type ScenarioStatus = 'draft' | 'ready' | 'error';

export interface SimulationSalary {
  currency: string;
  localMin?: number | null;
  localAvg?: number | null;
  localMax?: number | null;
  homeEquivalentAvg?: number | null;
  source: 'adzuna' | 'llm-estimate';
}

export interface CostOfLiving {
  monthlyBudgetSingle?: number | null;
  rentOneBedroomCenter?: number | null;
  comparisonNote?: string | null;
  isLlmEstimate: boolean;
}

export interface MissingSkill {
  skill: string;
  priority: 'haute' | 'moyenne' | 'basse';
  timeToLearnMonths?: number | null;
}

export interface SkillGap {
  existing: string[];
  missing: MissingSkill[];
}

export interface SimulationResult {
  salary: SimulationSalary;
  costOfLiving: CostOfLiving;
  skillGap: SkillGap;
  transitionPlan: PathStep[];
  timelineMonths?: number | null;
  risks: string[];
  feasibilityScore: number;
  summary: string;
}

export interface Scenario {
  id: string;
  name: string;
  targetRole: string;
  targetField?: string | null;
  country: string;
  city: string;
  params: Record<string, unknown>;
  status: ScenarioStatus;
  result?: SimulationResult | null;
  error?: string | null;
}

export interface ScenarioCreate {
  name: string;
  targetRole: string;
  targetField?: string;
  country: string;
  city: string;
  params?: Record<string, unknown>;
}

export interface ComparisonResult {
  scenarios: Scenario[];
  verdict?: string | null;
}
