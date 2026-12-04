from datetime import date
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from typing import Optional, List, Literal


class CamelModel(BaseModel):
    """Base commune : attributs snake_case (ORM), JSON camelCase (frontend).

    populate_by_name=True accepte les deux casses en entrée (utile pour les
    réponses JSON des LLM qui produisent du snake_case).
    """
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


# --- Career Events ---

class CareerEventCreate(CamelModel):
    type: Literal["study", "work", "training", "other"]
    title: str
    institution: Optional[str] = None
    start_year: int
    end_year: Optional[int] = None
    is_current: bool = False
    description: Optional[str] = None


class CareerEventUpdate(CamelModel):
    type: Optional[Literal["study", "work", "training", "other"]] = None
    title: Optional[str] = None
    institution: Optional[str] = None
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    is_current: Optional[bool] = None
    description: Optional[str] = None


class CareerEventResponse(CareerEventCreate):
    id: str


# --- Objectives (persisted) ---

class ObjectiveCreate(CamelModel):
    title: str
    location: str
    color: str


class ObjectiveUpdate(CamelModel):
    title: Optional[str] = None
    location: Optional[str] = None
    color: Optional[str] = None
    is_visible: Optional[bool] = None
    path_data: Optional[dict] = None


class ObjectiveResponse(CamelModel):
    id: str
    title: str
    location: str
    color: str
    is_visible: bool = True
    path_data: Optional[dict] = None


# --- Career Path (AI-generated) ---

class PathStep(BaseModel):
    type: Literal["job", "formation"]
    title: str
    provider: Optional[str] = None
    duration_months: int
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    cost: Optional[int] = None
    year_estimate: Optional[int] = None
    description: Optional[str] = None


class CareerPath(BaseModel):
    steps: List[PathStep]
    market_insights: str
    confidence_score: float
    currency: Optional[str] = "EUR"


# --- Path Generation Request ---

class PathGenerateRequest(BaseModel):
    career_history: List[CareerEventCreate]
    objective_title: str
    location: str


# --- Market Insights ---

class JobDemand(BaseModel):
    title: str
    demand: str
    growth: str


class SalaryByCity(BaseModel):
    city: str
    min: int
    max: int
    avg: int


class TrendingFormation(BaseModel):
    title: str
    provider: str
    relevance: str


class MarketInsight(BaseModel):
    topJobs: List[JobDemand]
    salaryByCity: List[SalaryByCity]
    trendingFormations: List[TrendingFormation]
    summary: str
    currency: Optional[str] = "EUR"


class MarketInsightRequest(BaseModel):
    career_history: List[CareerEventCreate]
    objectives: List[dict]  # [{title, location}]


# --- Saved learning resources ---

class SavedResourceCreate(CamelModel):
    source: Literal["youtube", "arxiv", "adzuna", "llm"]
    resource_type: Literal["video", "paper", "course", "article", "job"]
    title: str
    url: str
    author: Optional[str] = None
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    extra: dict = {}
    objective_id: Optional[str] = None


class SavedResourceResponse(SavedResourceCreate):
    id: str


# --- Simulation scenarios ---

class ScenarioCreate(CamelModel):
    name: str
    target_role: str
    target_field: Optional[str] = None
    country: str
    city: str
    params: dict = {}


class ScenarioResponse(CamelModel):
    id: str
    name: str
    target_role: str
    target_field: Optional[str] = None
    country: str
    city: str
    params: dict = {}
    status: Literal["draft", "ready", "error"] = "draft"
    result: Optional[dict] = None
    error: Optional[str] = None


class SimulationSalary(CamelModel):
    currency: str = "EUR"
    local_min: Optional[int] = None
    local_avg: Optional[int] = None
    local_max: Optional[int] = None
    home_equivalent_avg: Optional[int] = None
    source: Literal["adzuna", "llm-estimate"] = "llm-estimate"


class CostOfLiving(CamelModel):
    monthly_budget_single: Optional[int] = None
    rent_one_bedroom_center: Optional[int] = None
    comparison_note: Optional[str] = None
    is_llm_estimate: bool = True


class MissingSkill(CamelModel):
    skill: str
    priority: Literal["haute", "moyenne", "basse"] = "moyenne"
    time_to_learn_months: Optional[int] = None


class SkillGap(CamelModel):
    existing: List[str] = []
    missing: List[MissingSkill] = []


class SimulationResult(CamelModel):
    salary: SimulationSalary
    cost_of_living: CostOfLiving
    skill_gap: SkillGap
    transition_plan: List[PathStep] = []
    timeline_months: Optional[int] = None
    risks: List[str] = []
    feasibility_score: float = 0.5
    summary: str = ""


class CompareRequest(CamelModel):
    ids: List[str] = Field(min_length=2, max_length=3)


class ComparisonResponse(CamelModel):
    scenarios: List[ScenarioResponse]
    verdict: Optional[str] = None


# --- Skills ---

SkillCategory = Literal["technical", "tool", "language", "soft"]


class SkillCreate(CamelModel):
    name: str
    category: SkillCategory = "technical"
    level: int = Field(default=1, ge=1, le=5)
    target_level: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = None


class SkillUpdate(CamelModel):
    name: Optional[str] = None
    category: Optional[SkillCategory] = None
    level: Optional[int] = Field(default=None, ge=1, le=5)
    target_level: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = None


class SkillResponse(SkillCreate):
    id: str


class GapAnalysisRequest(CamelModel):
    objective_title: str
    location: Optional[str] = None


# --- Certifications ---

class Certification(CamelModel):
    id: str
    name: str
    publisher: str
    type: Literal["certification", "badge", "formation", "titre_rncp"]
    cost: Optional[float] = None
    currency: str = "EUR"
    duration_hours: Optional[float] = None
    level: Literal["debutant", "intermediaire", "avance"]
    skills: List[str] = []
    roles: List[str] = []
    cpf_eligible: bool = False
    url: str
    source_url: str
    checked_at: str
    search_query: str
    notes: Optional[str] = None


class ScoreComponent(CamelModel):
    key: Literal["demand", "salary", "fit", "cost"]
    label: str
    value: Optional[int] = None
    weight: float
    available: bool
    estimated: bool = False
    explanation: str
    source: str
    source_url: Optional[str] = None
    checked_at: Optional[str] = None


class ImpactScore(CamelModel):
    total: Optional[int] = None
    coverage: float
    components: List[ScoreComponent]


CertificationStatus = Literal["todo", "in_progress", "obtained"]


class CertificationProgressUpdate(CamelModel):
    status: CertificationStatus
    started_at: Optional[date] = None
    obtained_at: Optional[date] = None
    notes: Optional[str] = None


class CertificationProgressResponse(CamelModel):
    certification_id: str
    name: Optional[str] = None
    status: CertificationStatus
    started_at: Optional[date] = None
    obtained_at: Optional[date] = None
    notes: Optional[str] = None


class CertificationResponse(Certification):
    impact: ImpactScore
    progress: Optional[CertificationProgressResponse] = None
