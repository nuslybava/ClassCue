
from pathlib import Path

from classcue.application.analysis_models import (
    CandidateEvidence,
    EvidenceConfidence,
    EvidenceExtraction,
    SegmentAnalysis,
)
from classcue.application.segmentation import AnalysisWindow
from classcue.domain.contracts import AIProvider
from classcue.domain.models import Dimension
from classcue.domain.rubric import Rubric


class SegmentAnalyzer:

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

        self._extraction_prompt = (
            prompt_path.parent / "evidence_extraction.txt"
        ).read_text(encoding="utf-8-sig")

        if not self._system_prompt.strip():
            raise ValueError(
                "Assessment prompt cannot be empty."
            )

        if not self._extraction_prompt.strip():
            raise ValueError(
                "Evidence extraction prompt cannot be empty."
            )

    def _build_rubric_context(self) -> str:

        lines = []

        for criterion in self._rubric.criteria:

            indicators = "; ".join(
                criterion.indicators
            )

            lines.append(
                f"Dimension: {criterion.dimension.value}\n"
                f"Description: {criterion.description}\n"
                f"Indicators: {indicators}\n"
            )

        return "\n".join(lines)

    @staticmethod
    def _validate_evidence(
        window: AnalysisWindow,
        evidence: list[CandidateEvidence],
    ) -> list[CandidateEvidence]:

        valid_cue_ids = {
            cue.id for cue in window.cues
        }

        validated = []

        for item in evidence:

            if item.dimension == Dimension.TECHNICAL:
                continue

            if not item.cue_ids:
                continue

            if not set(item.cue_ids).issubset(
                valid_cue_ids
            ):
                continue

            validated.append(item)

        return validated

    @staticmethod
    def _build_evidence_context(
        evidence: list[CandidateEvidence],
    ) -> str:

        return EvidenceExtraction(
            evidence=evidence
        ).model_dump_json(indent=2)

    def analyze(
        self,
        window: AnalysisWindow,
    ) -> SegmentAnalysis:

        if not window.cues:
            raise ValueError(
                "Cannot analyse an empty transcript window."
            )

        rubric_context = self._build_rubric_context()

        transcript = window.to_prompt_text()

        user_prompt = (
            "Analyse the following classroom excerpt.\n"
            "Evaluate only observable teaching practices.\n\n"
            f"Segment number: {window.index}\n"
            f"Segment start: {window.start:.2f}s\n"
            f"Segment end: {window.end:.2f}s\n\n"
            "ASSESSMENT RUBRIC\n"
            f"{rubric_context}\n\n"
            "BEGIN CLASSROOM TRANSCRIPT\n"
            f"{transcript}\n"
            "END CLASSROOM TRANSCRIPT\n"
        )

        # Task 1: Dimension-aware evidence extraction.

        extracted = self._provider.generate(
            system_prompt=self._extraction_prompt,
            user_prompt=user_prompt,
            response_model=EvidenceExtraction,
        )

        validated = self._validate_evidence(
            window,
            extracted.evidence,
        )

        evidence_context = self._build_evidence_context(
            validated
        )

        # Task 2: Score using source-linked evidence.

        scoring_prompt = (
            f"{user_prompt}\n\n"
            "SOURCE-LINKED OBSERVATIONS\n"
            f"{evidence_context}\n"
            "END SOURCE-LINKED OBSERVATIONS\n\n"
            "Check each observation against the transcript.\n"
            "Use relevant observations to assess each dimension.\n"
            "Low-confidence observations alone cannot justify "
            "a numerical score.\n"
            "Do not invent supporting references.\n"
            "Return null when evidence is insufficient.\n"
            "Return an empty evidence array because evidence "
            "has already been extracted.\n"
            "Preserve the lesson content and summary."
        )

        analysis = self._provider.generate(
            system_prompt=self._system_prompt,
            user_prompt=scoring_prompt,
            response_model=SegmentAnalysis,
        )

        # Ensure numerical criteria reference evidence
        # belonging to the same assessment dimension.

        criteria = []

        for criterion in analysis.criteria:

            supported_ids = {
                cue_id
                for item in validated
                if item.dimension == criterion.dimension
                and item.confidence != EvidenceConfidence.LOW
                for cue_id in item.cue_ids
            }

            references = list(dict.fromkeys(
                criterion.cue_ids
            ))

            supported = (
                bool(references)
                and set(references).issubset(supported_ids)
                and criterion.dimension != Dimension.TECHNICAL
            )

            if criterion.score is None:
                criterion = criterion.model_copy(
                    update={"cue_ids": []}
                )

            elif not supported:
                criterion = criterion.model_copy(
                    update={
                        "score": None,
                        "cue_ids": [],
                        "explanation": (
                            "Insufficient source-linked evidence "
                            "for this criterion."
                        ),
                    }
                )

            criteria.append(criterion)

        return analysis.model_copy(
            update={
                "evidence": validated,
                "criteria": criteria,
            }
        )
