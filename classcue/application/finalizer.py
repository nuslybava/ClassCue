
import json

from pathlib import Path

from classcue.application.analysis_models import FinalAnalysis
from classcue.application.assessment import TranscriptAssessmentResult
from classcue.application.scoring import calculate_score
from classcue.domain.contracts import AIProvider
from classcue.domain.models import (
    Assessment,
    Chapter,
    Dimension,
    DimensionScore,
    Evidence,
    LessonSummary,
    Recommendation,
)
from classcue.domain.rubric import Rubric


class AssessmentFinalizer:

    def __init__(
        self,
        provider: AIProvider,
        rubric: Rubric,
        prompt_path: Path,
    ):
        self._provider = provider
        self._rubric = rubric

        self._system_prompt = prompt_path.read_text(
            encoding="utf-8-sig"
        )

    @staticmethod
    def _select_evidence(
        evidence: list[Evidence],
        maximum: int = 24,
    ) -> list[Evidence]:

        groups = {
            dimension: sorted(
                [
                    item
                    for item in evidence
                    if item.dimension == dimension
                    and item.verified
                ],
                key=lambda item: item.start,
            )
            for dimension in Dimension
        }

        ordered_groups = {}

        for dimension, items in groups.items():

            ordered = []
            seen = set()

            def add(item):
                if item.id not in seen:
                    ordered.append(item)
                    seen.add(item.id)

            # Preserve both strengths and concerns.
            for kind in ("concern", "strength"):

                matching = [
                    item for item in items
                    if item.kind.value == kind
                ]

                if matching:
                    add(matching[0])
                    add(matching[-1])

            # Preserve evidence across the lesson.
            if items:
                add(items[0])
                add(items[len(items) // 2])
                add(items[-1])

            for item in items:
                add(item)

            ordered_groups[dimension] = ordered

        selected = []

        while len(selected) < maximum:

            added = False

            for group in ordered_groups.values():

                if group and len(selected) < maximum:
                    selected.append(group.pop(0))
                    added = True

            if not added:
                break

        return selected

    def _build_context(
        self,
        result: TranscriptAssessmentResult,
        evidence: list[Evidence],
    ) -> str:

        groups = {
            dimension.value: {
                "available_observations": 0,
                "evidence": [],
                "segment_scores": [],
            }
            for dimension in Dimension
        }

        for item in result.evidence:

            if item.verified:
                groups[item.dimension.value][
                    "available_observations"
                ] += 1

        for index, item in enumerate(evidence, start=1):

            groups[item.dimension.value]["evidence"].append({
                "id": f"E{index}",
                "dimension": item.dimension.value,
                "kind": item.kind.value,
                "start": round(item.start, 1),
                "end": round(item.end, 1),
                "observation": item.observation[:180],
                "quote": (item.quote or "")[:160],
            })

        for segment in result.segments:

            cue_ids = {
                cue.id for cue in segment.window.cues
            }

            for criterion in segment.analysis.criteria:

                if criterion.score is None:
                    continue

                if not criterion.cue_ids:
                    continue

                if not set(criterion.cue_ids) <= cue_ids:
                    continue

                groups[criterion.dimension.value][
                    "segment_scores"
                ].append({
                    "segment": segment.window.index,
                    "score": criterion.score,
                })

        # Compact provisional scores.
        for group in groups.values():

            scores = group["segment_scores"]

            if scores:

                values = [
                    item["score"] for item in scores
                ]

                group["segment_scores"] = {
                    "assessed_segments": len(values),
                    "minimum": min(values),
                    "maximum": max(values),
                    "mean": round(
                        sum(values) / len(values), 1
                    ),
                }

            else:
                group["segment_scores"] = None

        segments = [
            {
                "segment": item.window.index,
                "start": round(item.window.start, 1),
                "end": round(item.window.end, 1),
                "summary": item.analysis.summary[:120],
            }
            for item in result.segments
        ]

        # Preserve beginning, middle and end.
        if len(segments) > 6:

            indices = sorted({
                round(
                    index * (len(segments) - 1) / 5
                )
                for index in range(6)
            })

            segments = [
                segments[index] for index in indices
            ]

        payload = {
            "coverage": {
                "total_segments": result.total_segments,
                "completed_segments": result.completed_segments,
                "coverage_percentage": round(
                    result.segment_coverage, 2
                ),
            },
            "dimensions": groups,
            "representative_segments": segments,
            "limitations": result.limitations[:4],
        }

        def serialize():
            return json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
            )

        # Reduce context while retaining at least one
        # observation per represented dimension.
        while len(serialize()) > 12000:

            largest = max(
                groups.values(),
                key=lambda group: len(group["evidence"]),
            )

            if len(largest["evidence"]) > 1:
                largest["evidence"].pop()

            elif len(payload["representative_segments"]) > 3:
                current = payload["representative_segments"]
                payload["representative_segments"] = [
                    current[0],
                    current[len(current) // 2],
                    current[-1],
                ]

            elif payload["limitations"]:
                payload["limitations"].pop()

            else:
                break

        return serialize()

    @staticmethod
    def _build_lesson(
        result: TranscriptAssessmentResult,
    ) -> LessonSummary:

        chapters: list[Chapter] = []
        concepts: list[str] = []

        for item in result.segments:

            content = item.analysis.content

            concepts.extend(content.key_concepts)

            chapter_start = item.window.start

            if chapters:
                chapter_start = max(
                    chapter_start,
                    chapters[-1].end,
                )

            if item.window.end <= chapter_start:
                continue

            chapters.append(
                Chapter(
                    title=content.topic or "Classroom discussion",
                    start=chapter_start,
                    end=item.window.end,
                    summary=content.summary,
                    key_points=content.key_concepts,
                )
            )

        unique_concepts = list(
            dict.fromkeys(concepts)
        )

        title = (
            chapters[0].title
            if chapters
            else "Classroom lesson"
        )

        overview = " ".join(
            chapter.summary
            for chapter in chapters
        )

        return LessonSummary(
            title=title,
            overview=overview,
            key_concepts=unique_concepts,
            chapters=chapters,
        )

    def finalize(
        self,
        recording_id: str,
        result: TranscriptAssessmentResult,
    ) -> Assessment:

        if not result.segments:
            raise ValueError(
                "No completed classroom analysis is available."
            )

        selected = self._select_evidence(
            result.evidence
        )

        context = self._build_context(
            result,
            selected,
        )

        context_data = json.loads(context)

        allowed_ids = {
            item["id"]
            for group in context_data["dimensions"].values()
            for item in group["evidence"]
        }

        evidence_lookup = {
            f"E{index}": item
            for index, item in enumerate(selected, start=1)
            if f"E{index}" in allowed_ids
        }

        final = self._provider.generate(
            system_prompt=self._system_prompt,
            user_prompt=(
                "Evaluate the complete classroom using "
                "the following assessment data.\n\n"
                f"{context}"
            ),
            response_model=FinalAnalysis,
        )

        dimensions: list[DimensionScore] = []

        limitations = list(result.limitations)
        limitations.extend(final.limitations)

        for dimension in Dimension:

            matches = [
                item
                for item in final.criteria
                if item.dimension == dimension
            ]

            if len(matches) != 1:

                dimensions.append(
                    DimensionScore(
                        dimension=dimension,
                        score=None,
                        explanation=(
                            "No unique criterion assessment "
                            "was returned."
                        ),
                    )
                )

                continue

            candidate = matches[0]

            valid_ids = list(dict.fromkeys(
                evidence_lookup[evidence_id].id
                for evidence_id in candidate.evidence_ids
                if evidence_id in evidence_lookup
                and evidence_lookup[evidence_id].dimension
                == dimension
            ))

            score = candidate.score
            explanation = candidate.explanation

            if not valid_ids:
                score = None
                explanation = (
                    "Insufficient source-linked evidence "
                    "for a reliable score."
                )

            if dimension == Dimension.TECHNICAL:
                score = None
                explanation = (
                    "Audio and visual quality have not "
                    "been assessed in transcript-only mode."
                )

            dimensions.append(
                DimensionScore(
                    dimension=dimension,
                    score=score,
                    explanation=explanation,
                    evidence_ids=valid_ids,
                )
            )

        recommendations: list[Recommendation] = []

        for candidate in final.recommendations:

            valid_ids = list(dict.fromkeys(
                evidence_lookup[evidence_id].id
                for evidence_id in candidate.evidence_ids
                if evidence_id in evidence_lookup
                and evidence_lookup[evidence_id].dimension
                == candidate.dimension
            ))

            if not valid_ids:
                continue

            priority = candidate.priority.lower().strip()

            if priority not in {"low", "medium", "high"}:
                priority = "medium"

            recommendations.append(
                Recommendation(
                    dimension=candidate.dimension,
                    title=candidate.title,
                    action=candidate.action,
                    priority=priority,
                    evidence_ids=valid_ids,
                )
            )

        scoring = calculate_score(
            dimensions,
            self._rubric,
        )

        overall_score = scoring.score
        quality = scoring.quality

        if result.segment_coverage < 80:

            overall_score = None
            quality = None

            limitations.append(
                "Less than 80% of transcript analysis "
                "windows were completed. Overall "
                "classification has been withheld."
            )

        limitations.append(
            "Transcript-only assessment: audio and visual "
            "quality have not been evaluated."
        )

        limitations.append(
            "Source verification confirms dialogue references, "
            "not the correctness of every AI interpretation."
        )

        return Assessment(
            recording_id=recording_id,
            quality=quality,
            overall_score=overall_score,
            summary=final.summary,
            dimensions=dimensions,
            evidence=result.evidence,
            recommendations=recommendations,
            lesson=self._build_lesson(result),
            limitations=list(dict.fromkeys(limitations)),
            coverage=scoring.coverage,
        )
