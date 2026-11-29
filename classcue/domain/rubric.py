
from pydantic import BaseModel, Field, model_validator

from classcue.domain.models import Dimension


class Criterion(BaseModel):
    dimension: Dimension
    label: str
    weight: float = Field(gt=0, le=100)
    description: str
    indicators: tuple[str, ...]


class Rubric(BaseModel):
    name: str
    criteria: tuple[Criterion, ...]

    excellent_threshold: float = Field(default=85, ge=0, le=100)
    good_threshold: float = Field(default=70, ge=0, le=100)
    average_threshold: float = Field(default=50, ge=0, le=100)

    minimum_coverage: float = Field(default=60, ge=0, le=100)

    @model_validator(mode="after")
    def validate_rubric(self) -> "Rubric":
        total = sum(item.weight for item in self.criteria)

        if abs(total - 100) > 0.001:
            raise ValueError("Criterion weights must total 100.")

        dimensions = {item.dimension for item in self.criteria}

        if len(dimensions) != len(self.criteria):
            raise ValueError("Duplicate assessment dimensions.")

        if dimensions != set(Dimension):
            raise ValueError("All assessment dimensions are required.")

        if not (
            self.average_threshold
            < self.good_threshold
            < self.excellent_threshold
        ):
            raise ValueError("Invalid classification thresholds.")

        return self


def default_rubric() -> Rubric:
    return Rubric(
        name="8x8 Classroom Quality",
        criteria=(
            Criterion(
                dimension=Dimension.ENGAGEMENT,
                label="Engagement & Inclusion",
                weight=25,
                description=(
                    "Meaningful participation and individual "
                    "attention across the classroom."
                ),
                indicators=(
                    "Individual student interaction",
                    "Meaningful questions and responses",
                    "Inclusive participation",
                    "Checks for student understanding",
                ),
            ),
            Criterion(
                dimension=Dimension.RAPPORT,
                label="Rapport & Communication",
                weight=25,
                description=(
                    "Supportive, welcoming and clear communication."
                ),
                indicators=(
                    "Rapport building",
                    "Encouraging communication",
                    "Constructive feedback",
                    "Welcoming new students when applicable",
                ),
            ),
            Criterion(
                dimension=Dimension.TEACHING,
                label="Teaching Effectiveness",
                weight=20,
                description=(
                    "Clear explanations and appropriate "
                    "instructional techniques."
                ),
                indicators=(
                    "Concept clarity",
                    "Relevant examples",
                    "Appropriate learning activities",
                    "Response to student difficulties",
                ),
            ),
            Criterion(
                dimension=Dimension.STRUCTURE,
                label="Lesson Structure",
                weight=15,
                description=(
                    "Logical progression from introduction "
                    "to conclusion."
                ),
                indicators=(
                    "Effective introduction",
                    "Clear lesson progression",
                    "Relevant transitions",
                    "Meaningful conclusion",
                ),
            ),
            Criterion(
                dimension=Dimension.REINFORCEMENT,
                label="Learning Reinforcement",
                weight=5,
                description=(
                    "Opportunities to consolidate learning "
                    "where appropriate."
                ),
                indicators=(
                    "Revision",
                    "Practice exercises",
                    "Homework when applicable",
                    "Recap of key concepts",
                ),
            ),
            Criterion(
                dimension=Dimension.TECHNICAL,
                label="Technical Presentation",
                weight=10,
                description=(
                    "Recording and presentation conditions "
                    "that support effective learning."
                ),
                indicators=(
                    "Audio intelligibility",
                    "Visual clarity",
                    "Appropriate lighting",
                    "Presentation consistency",
                    "Institutional background when required",
                ),
            ),
        ),
    )
