
from dataclasses import dataclass
from collections.abc import Sequence

from classcue.domain.models import DimensionScore, QualityLevel
from classcue.domain.rubric import Rubric


@dataclass(frozen=True, slots=True)
class ScoreResult:
    score: float | None
    quality: QualityLevel | None
    coverage: float


def classify(score: float, rubric: Rubric) -> QualityLevel:
    if score >= rubric.excellent_threshold:
        return QualityLevel.EXCELLENT

    if score >= rubric.good_threshold:
        return QualityLevel.GOOD

    if score >= rubric.average_threshold:
        return QualityLevel.AVERAGE

    return QualityLevel.POOR


def calculate_score(
    scores: Sequence[DimensionScore],
    rubric: Rubric,
) -> ScoreResult:
    score_by_dimension = {
        item.dimension: item.score for item in scores
    }

    if len(score_by_dimension) != len(scores):
        raise ValueError("Duplicate dimension scores.")

    weighted_total = 0.0
    assessed_weight = 0.0

    for criterion in rubric.criteria:
        score = score_by_dimension.get(criterion.dimension)

        if score is None:
            continue

        weighted_total += score * criterion.weight
        assessed_weight += criterion.weight

    if (
        assessed_weight == 0
        or assessed_weight < rubric.minimum_coverage
    ):
        return ScoreResult(
            score=None,
            quality=None,
            coverage=assessed_weight,
        )

    overall = weighted_total / assessed_weight

    return ScoreResult(
        score=round(overall, 2),
        quality=classify(overall, rubric),
        coverage=assessed_weight,
    )
