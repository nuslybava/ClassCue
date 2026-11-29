
import argparse

from pathlib import Path
from time import perf_counter
from uuid import uuid4

from classcue.application.assessment import AssessmentService
from classcue.application.evidence import EvidenceVerifier
from classcue.application.finalizer import AssessmentFinalizer
from classcue.application.segment_analyzer import SegmentAnalyzer
from classcue.application.segmentation import TranscriptSegmenter
from classcue.domain.models import AnalysisProgress
from classcue.domain.rubric import default_rubric
from classcue.infrastructure.ai_provider import OllamaProvider
from classcue.infrastructure.transcription import SubtitleReader
from classcue.settings import settings


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Run a complete classroom assessment."
    )

    parser.add_argument(
        "transcript",
        type=Path,
    )

    args = parser.parse_args()

    started = perf_counter()

    print("\nCLASSCUE")
    print("Every lesson. Better understood.")
    print("=" * 65)

    provider = OllamaProvider(settings)

    if not provider.health_check():
        raise SystemExit("Local AI model is unavailable.")

    rubric = default_rubric()

    transcript = SubtitleReader().read(
        args.transcript
    )

    print(f"Transcript cues: {len(transcript)}")
    print(f"AI model: {settings.ollama_model}")
    print("-" * 65)

    service = AssessmentService(
        segmenter=TranscriptSegmenter(settings),
        analyzer=SegmentAnalyzer(
            provider=provider,
            rubric=rubric,
            prompt_path=(
                settings.prompts_dir
                / "segment_analysis.txt"
            ),
        ),
        verifier=EvidenceVerifier(),
    )

    def show_progress(progress: AnalysisProgress) -> None:

        elapsed = perf_counter() - started

        overall_percentage = (
            progress.percentage * 0.85
        )

        print(
            f"[{overall_percentage:6.1f}%] "
            f"{progress.message} "
            f"| Elapsed: {elapsed:.1f}s",
            flush=True,
        )

    transcript_result = service.analyze_transcript(
        transcript=transcript,
        on_progress=show_progress,
    )

    print(
        "[ 85.0%] Generating final classroom assessment...",
        flush=True,
    )

    finalizer = AssessmentFinalizer(
        provider=provider,
        rubric=rubric,
        prompt_path=(
            settings.prompts_dir
            / "final_assessment.txt"
        ),
    )

    assessment = finalizer.finalize(
        recording_id=uuid4().hex,
        result=transcript_result,
    )

    print("[100.0%] Assessment complete")

    print("\nCLASSROOM QUALITY ASSESSMENT")
    print("=" * 65)

    print(
        "Classification:",
        assessment.quality.value
        if assessment.quality
        else "Insufficient evidence",
    )

    print(
        "Overall score:",
        f"{assessment.overall_score:.2f}/100"
        if assessment.overall_score is not None
        else "Unavailable",
    )

    print(f"Criterion coverage: {assessment.coverage:.1f}%")

    print(
        f"Segment coverage: "
        f"{transcript_result.segment_coverage:.1f}%"
    )

    print(
        f"Completed segments: "
        f"{transcript_result.completed_segments}/"
        f"{transcript_result.total_segments}"
    )

    print(f"Evidence observations: {len(assessment.evidence)}")

    print("\nDIMENSION SCORES")
    print("-" * 65)

    for item in assessment.dimensions:

        score = (
            f"{item.score:.1f}/100"
            if item.score is not None
            else "Not assessed"
        )

        print(f"{item.dimension.value:18s} {score}")

    print("\nASSESSMENT SUMMARY")
    print("-" * 65)
    print(assessment.summary)

    print("\nCOACHING RECOMMENDATIONS")
    print("-" * 65)

    for item in assessment.recommendations:

        print(f"[{item.priority.upper()}] {item.title}")
        print(item.action)
        print()

    print("\nLIMITATIONS")
    print("-" * 65)

    for limitation in assessment.limitations:
        print(f"- {limitation}")

    print("\nLESSON SECTIONS")
    print("-" * 65)

    for chapter in assessment.lesson.chapters:

        print(
            f"{chapter.start / 60:.2f} min - "
            f"{chapter.end / 60:.2f} min | "
            f"{chapter.title}"
        )

    print(
        f"\nTotal processing time: "
        f"{perf_counter() - started:.2f}s"
    )


if __name__ == "__main__":
    main()
