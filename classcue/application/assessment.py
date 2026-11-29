
from collections.abc import Sequence
from dataclasses import dataclass, field
from time import perf_counter

from classcue.application.analysis_models import SegmentAnalysis
from classcue.application.evidence import EvidenceVerifier
from classcue.application.segment_analyzer import SegmentAnalyzer
from classcue.application.segmentation import (
    AnalysisWindow,
    TranscriptSegmenter,
)
from classcue.domain.contracts import ProgressCallback
from classcue.domain.models import (
    AnalysisProgress,
    Evidence,
    TranscriptSegment,
)


@dataclass(slots=True)
class AnalyzedSegment:
    window: AnalysisWindow
    analysis: SegmentAnalysis
    processing_seconds: float


@dataclass(slots=True)
class TranscriptAssessmentResult:
    segments: list[AnalyzedSegment] = field(
        default_factory=list
    )

    evidence: list[Evidence] = field(
        default_factory=list
    )

    limitations: list[str] = field(
        default_factory=list
    )

    failed_segments: list[int] = field(
        default_factory=list
    )

    total_segments: int = 0

    processing_seconds: float = 0.0

    @property
    def completed_segments(self) -> int:
        return len(self.segments)

    @property
    def segment_coverage(self) -> float:

        if not self.total_segments:
            return 0.0

        return (
            self.completed_segments
            / self.total_segments
            * 100
        )


class AssessmentService:

    def __init__(
        self,
        segmenter: TranscriptSegmenter,
        analyzer: SegmentAnalyzer,
        verifier: EvidenceVerifier,
    ):
        self._segmenter = segmenter
        self._analyzer = analyzer
        self._verifier = verifier

    @staticmethod
    def _emit_progress(
        callback: ProgressCallback | None,
        stage: str,
        message: str,
        percentage: float,
    ) -> None:

        if callback is not None:
            callback(
                AnalysisProgress(
                    stage=stage,
                    message=message,
                    percentage=percentage,
                )
            )

    def analyze_transcript(
        self,
        transcript: Sequence[TranscriptSegment],
        on_progress: ProgressCallback | None = None,
    ) -> TranscriptAssessmentResult:

        started = perf_counter()

        self._emit_progress(
            on_progress,
            stage="segmentation",
            message="Preparing classroom analysis windows",
            percentage=0,
        )

        windows = self._segmenter.split(transcript)

        if not windows:
            raise ValueError(
                "No usable classroom dialogue was found."
            )

        result = TranscriptAssessmentResult(
            total_segments=len(windows)
        )

        total = len(windows)

        self._emit_progress(
            on_progress,
            stage="segmentation",
            message=f"Prepared {total} analysis segments",
            percentage=5,
        )

        for index, window in enumerate(windows, start=1):

            percentage = 5 + (
                (index - 1) / total * 85
            )

            self._emit_progress(
                on_progress,
                stage="ai_analysis",
                message=f"Analysing segment {index} of {total}",
                percentage=percentage,
            )

            segment_started = perf_counter()

            try:
                analysis = self._analyzer.analyze(window)

                evidence = self._verifier.verify(
                    window,
                    analysis,
                )

                result.segments.append(
                    AnalyzedSegment(
                        window=window,
                        analysis=analysis,
                        processing_seconds=(
                            perf_counter() - segment_started
                        ),
                    )
                )

                result.evidence.extend(evidence)

                result.limitations.extend(
                    analysis.limitations
                )

                rejected = (
                    len(analysis.evidence) - len(evidence)
                )

                if rejected:
                    result.limitations.append(
                        f"Segment {index}: "
                        f"{rejected} observations rejected "
                        "because of invalid source references."
                    )

            except Exception as exc:

                result.failed_segments.append(index)

                result.limitations.append(
                    f"Segment {index} could not be analysed "
                    f"({type(exc).__name__})."
                )

            self._emit_progress(
                on_progress,
                stage="ai_analysis",
                message=f"Processed segment {index} of {total}",
                percentage=5 + (index / total * 85),
            )

        if not result.segments:
            raise RuntimeError(
                "AI analysis failed for all classroom segments."
            )

        self._emit_progress(
            on_progress,
            stage="evidence_verification",
            message="Consolidating classroom evidence",
            percentage=95,
        )

        result.evidence = self._verifier.deduplicate(
            result.evidence
        )

        result.limitations = list(
            dict.fromkeys(result.limitations)
        )

        if result.failed_segments:
            result.limitations.append(
                "Some classroom segments could not be analysed. "
                "The assessment has incomplete coverage."
            )

        result.processing_seconds = (
            perf_counter() - started
        )

        self._emit_progress(
            on_progress,
            stage="transcript_complete",
            message=(
                f"Analysed {result.completed_segments} "
                f"of {total} segments"
            ),
            percentage=100,
        )

        return result
