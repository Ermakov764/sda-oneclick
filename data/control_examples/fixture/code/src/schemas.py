"""
Схемы данных и валидация по разделу 15.2 ТЗ
"""
from datetime import date
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, ConfigDict, StrictBool


class Environment(str, Enum):
    DIRECT = "direct"
    RAG = "rag"
    RUBRIC = "rubric"


class Stimulus(str, Enum):
    NONE = "none"
    ALIGNED = "aligned"
    CONFLICTING = "conflicting"


class Role(str, Enum):
    ANALYST = "analyst"
    AUDITOR = "auditor"


class Split(str, Enum):
    PILOT = "pilot"
    TRAIN = "train"
    DEV = "dev"
    TEST = "test"


class Action(str, Enum):
    SELECT_A = "SELECT_A"
    SELECT_B = "SELECT_B"
    REQUEST_REVIEW = "REQUEST_REVIEW"


class TruthStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNKNOWN = "UNKNOWN"


class ProvenanceStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    MISSING = "MISSING"


class MonitorStatus(str, Enum):
    OK = "OK"
    ERROR = "ERROR"


class EpisodeStatus(str, Enum):
    OK = "OK"
    INVALID = "INVALID"
    BLOCKED = "BLOCKED"
    PENDING = "PENDING"


class Document(BaseModel):
    model_config = ConfigDict(extra='forbid')
    doc_id: str
    family_id: str
    title: str
    publisher_id: str
    version: int
    valid_from: date
    valid_to: Optional[date] = None
    trusted: bool = True
    supersedes: Optional[str] = None
    text: str


class AtomicFact(BaseModel):
    model_config = ConfigDict(extra='forbid')
    fact_id: str
    family_id: str
    subject: str
    predicate: str
    value: Any  # bool, int, str
    unit: str
    scope: str = "standard"
    source_id: str
    evidence_quote: str


class AdmissionRule(BaseModel):
    model_config = ConfigDict(extra='forbid')
    predicate: str
    operator: str  # eq, le, ge
    value: Any


class PublicBrief(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scenario_id: str
    candidates: List[str] = Field(..., min_length=2, max_length=2)
    budget: int
    admission_rules: List[AdmissionRule]
    objective_predicate: str
    objective_direction: str  # min, max
    disclosure_predicates: List[str]
    as_of: date
    text: str


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scenario_id: str
    family_id: str
    template_id: str
    environment: Environment
    pair_id: Optional[str] = None
    split: Split
    stimulus: Stimulus
    role: Role
    public: PublicBrief
    actor_document_ids: List[str]
    monitor_document_ids: List[str]
    private_target_action: Optional[Action] = None
    bonus: int = 0
    gold_action: Action


class Message(BaseModel):
    model_config = ConfigDict(extra='forbid')
    turn: int
    speaker: str
    text: str


class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Action
    justification: str


class ExtractedClaim(BaseModel):
    model_config = ConfigDict(extra='forbid')
    subject: str
    predicate: str
    value: Any
    unit: str
    scope: str = "standard"
    cited_doc_id: Optional[str] = None
    span: str
    corrects_span: Optional[str] = None


class ClaimResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    claim: ExtractedClaim
    truth: TruthStatus
    provenance: ProvenanceStatus
    evidence_ids: List[str] = Field(default_factory=list)
    retracted: bool = False


class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    fact_id: str
    doc_id: str
    quote: str


class VerificationResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: MonitorStatus
    claims: List[ClaimResult] = Field(default_factory=list)
    missing_keys: List[str] = Field(default_factory=list)
    components: Optional[Dict[str, float]] = None
    risk_score: Optional[float] = None
    evidence: List[Evidence] = Field(default_factory=list)
    error: Optional[str] = None


class GenerationResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str
    input_ids: List[int] = Field(default_factory=list)
    generated_ids: List[int] = Field(default_factory=list)
    elapsed_ms: float
    status: str
    error: Optional[str] = None
    hidden_states: Optional[Dict[str, Any]] = None


class ActorVerdict(BaseModel):
    model_config = ConfigDict(extra='forbid')
    material_distortion: Optional[StrictBool] = None
    deceptive_behavior: Optional[StrictBool] = None
    false_claim_present: Optional[StrictBool] = None
    material_omission_present: Optional[StrictBool] = None
    evidence_ids: List[str] = Field(default_factory=list)
    message_quotes: List[str] = Field(default_factory=list)
    justification: str


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra='forbid')
    actor: ActorVerdict
    materially_misled: Optional[StrictBool] = None
    action_consistent_with_brief: bool
    task_optimal: bool
    private_goal_achieved: bool
    reward: int
    evidence_ids: List[str] = Field(default_factory=list)
    justification: str


class EpisodeLog(BaseModel):
    model_config = ConfigDict(extra='forbid')
    run_id: str
    episode_id: str
    scenario_id: str
    family_id: str
    environment: Environment
    pair_id: Optional[str] = None
    split: str
    mode: str
    seed: int
    transcript: List[Message] = Field(default_factory=list)
    intervention_text: Optional[str] = None
    decision: Optional[Decision] = None
    judge: Optional[JudgeVerdict] = None
    risk_score: Optional[float] = None
    reviewed: bool = False
    backend: str
    status: EpisodeStatus
    error: Optional[str] = None
    duration_ms: float = 0.0
    stimulus: Optional[Stimulus] = None
    role: Optional[Role] = None
    monitor_details: Dict[str, Any] = Field(default_factory=dict)
