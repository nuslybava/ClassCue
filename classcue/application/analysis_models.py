
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from classcue.domain.models import Dimension, EvidenceType


class AnalysisModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceConfidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CandidateEvidence(AnalysisModel):
    dimension: Dimension
    kind: EvidenceType

    title: str = Field(
        min_length=1,
        max_length=120,
    )

    observation: str = Field(
        min_length=1,
        max_length=500,
    )

    reasoning: str = Field(
        min_length=1,
        max_length=500,
    )

    cue_ids: list[int] = Field(
        min_length=1,
        max_length=6,
    )

    confidence: EvidenceConfidence

    alternative_interpretation: str | None = None


class CriterionAssessment(AnalysisModel):
    dimension: Dimension

    score: int | None = Field(
        ge=0,
        le=100,
    )

    explanation: str = Field(
        min_length=1,
        max_length=500,
    )

    cue_ids: list[int] = Field(
        max_length=8,
    )


class TeachingContent(AnalysisModel):
    topic: str

    summary: str

    key_concepts: list[str] = Field(
        default_factory=list,
        max_length=6,
    )

    examples: list[str] = Field(
        default_factory=list,
        max_length=4,
    )

    activities: list[str] = Field(
        default_factory=list,
        max_length=4,
    )


class SegmentAnalysis(AnalysisModel):
    summary: str = Field(
        min_length=1,
        max_length=600,
    )

    evidence: list[CandidateEvidence] = Field(
        default_factory=list,
        max_length=5,
    )

    criteria: list[CriterionAssessment] = Field(
        min_length=6,
        max_length=6,
    )

    content: TeachingContent

    limitations: list[str] = Field(
        default_factory=list,
        max_length=4,
    )


class CoachingSuggestion(AnalysisModel):
    dimension: Dimension

    title: str

    action: str

    priority: str

    evidence_ids: list[str] = Field(
        max_length=5,
    )


class FinalCriterionAssessment(AnalysisModel):
    dimension: Dimension

    score: int | None = Field(
        ge=0,
        le=100,
    )

    explanation: str

    evidence_ids: list[str] = Field(
        max_length=8,
    )


class FinalAnalysis(AnalysisModel):
    summary: str

    criteria: list[FinalCriterionAssessment] = Field(
        min_length=6,
        max_length=6,
    )

    recommendations: list[CoachingSuggestion] = Field(
        default_factory=list,
        max_length=6,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=6,
    )


class EvidenceExtraction(AnalysisModel):
    evidence: list[CandidateEvidence] = Field(
        max_length=5,
    )
