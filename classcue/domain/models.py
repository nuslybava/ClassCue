
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class SourceType(StrEnum):
    UPLOAD = "upload"
    URL = "url"


class QualityLevel(StrEnum):
    POOR = "Poor"
    AVERAGE = "Average"
    GOOD = "Good"
    EXCELLENT = "Excellent"


class Dimension(StrEnum):
    ENGAGEMENT = "engagement"
    RAPPORT = "rapport"
    TEACHING = "teaching"
    STRUCTURE = "structure"
    REINFORCEMENT = "reinforcement"
    TECHNICAL = "technical"


class EvidenceType(StrEnum):
    STRENGTH = "strength"
    CONCERN = "concern"
    OBSERVATION = "observation"


class Recording(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    title: str
    source: SourceType
    path: Path
    duration: float = Field(gt=0)
    size_bytes: int = Field(gt=0)
    width: int = Field(default=0, ge=0)
    height: int = Field(default=0, ge=0)
    has_audio: bool = True


class TimeRange(BaseModel):
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def validate_range(self) -> "TimeRange":
        if self.end <= self.start:
            raise ValueError("End time must be greater than start time.")
        return self

    @property
    def duration(self) -> float:
        return self.end - self.start


class TranscriptSegment(TimeRange):
    text: str = Field(min_length=1)
    speaker: str | None = None


class Chapter(TimeRange):
    title: str
    summary: str
    key_points: list[str] = Field(default_factory=list)


class Evidence(TimeRange):
    id: str = Field(default_factory=lambda: uuid4().hex)
    dimension: Dimension
    kind: EvidenceType
    title: str
    observation: str
    reasoning: str
    quote: str | None = None
    source: str
    verified: bool = False


class DimensionScore(BaseModel):
    dimension: Dimension
    score: float | None = Field(default=None, ge=0, le=100)
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    dimension: Dimension
    title: str
    action: str
    priority: str
    evidence_ids: list[str] = Field(default_factory=list)


class LessonSummary(BaseModel):
    title: str
    overview: str
    learning_objectives: list[str] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)


class Assessment(BaseModel):
    recording_id: str
    quality: QualityLevel | None = None
    overall_score: float | None = Field(default=None, ge=0, le=100)
    summary: str

    dimensions: list[DimensionScore]
    evidence: list[Evidence] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)

    lesson: LessonSummary
    limitations: list[str] = Field(default_factory=list)
    coverage: float = Field(default=0, ge=0, le=100)


class AnalysisProgress(BaseModel):
    stage: str
    message: str
    percentage: float = Field(ge=0, le=100)
