import argparse

from collections import Counter
from pathlib import Path
from uuid import uuid4

from classcue.application.assessment import AssessmentService
from classcue.application.evidence import EvidenceVerifier
from classcue.application.finalizer import AssessmentFinalizer
from classcue.application.segment_analyzer import SegmentAnalyzer
from classcue.application.segmentation import TranscriptSegmenter
from classcue.domain.rubric import default_rubric
from classcue.infrastructure.ai_provider import OllamaProvider
from classcue.infrastructure.transcription import SubtitleReader
from classcue.settings import settings


class DiagnosticProvider(OllamaProvider):

    def generate(
        self,
        system_prompt,
        user_prompt,
        response_model,
    ):
        response = super().generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=response_model,
        )

        if response_model.__name__ == "SegmentAnalysis":
            print(
                "\nRAW SEGMENT EVIDENCE COUNT:",
                len(response.evidence),
                flush=True,
            )

            for evidence in response.evidence:
                print(
                    evidence.dimension.value,
                    "cue_ids:",
                    evidence.cue_ids,
                    flush=True,
                )

        if response_model.__name__ == "FinalAnalysis":

            print("\nRAW FINAL AI SCORES")
            print("=" * 65)

            for criterion in response.criteria:
                print(
                    f"{criterion.dimension.value:16s} "
                    f"score={criterion.score} "
                    f"references={criterion.evidence_ids}"
                )

        return response


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("transcript", type=Path)
    args = parser.parse_args()

    provider = DiagnosticProvider(settings)

    if not provider.health_check():
        raise SystemExit("Ollama is unavailable.")

    rubric = default_rubric()

    transcript = SubtitleReader().read(
        args.transcript
    )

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

    result = service.analyze_transcript(
        transcript=transcript,
        on_progress=lambda progress: print(
            progress.message,
            flush=True,
        ),
    )

    print("\nSEGMENT SCORE DIAGNOSTICS")
    print("=" * 65)

    for item in result.segments:

        print(f"\nSegment {item.window.index}")

        available_ids = {
            cue.id for cue in item.window.cues
        }

        print(
            "Raw evidence observations:",
            len(item.analysis.evidence),
        )

        for evidence in item.analysis.evidence:

            valid_ids = [
                cue_id
                for cue_id in evidence.cue_ids
                if cue_id in available_ids
            ]

            print(
                f"Evidence: {evidence.dimension.value:16s} "
                f"references={len(evidence.cue_ids)} "
                f"valid={len(valid_ids)}"
            )

        for criterion in item.analysis.criteria:

            valid = [
                cue_id
                for cue_id in criterion.cue_ids
                if cue_id in available_ids
            ]

            print(
                f"{criterion.dimension.value:16s} "
                f"score={str(criterion.score):5s} "
                f"references={len(criterion.cue_ids)} "
                f"valid={len(valid)}"
            )

    print("\nVERIFIED EVIDENCE")
    print("=" * 65)

    counts = Counter(
        item.dimension.value
        for item in result.evidence
        if item.verified
    )

    for criterion in rubric.criteria:
        dimension = criterion.dimension.value
        print(
            f"{dimension:16s} "
            f"count={counts[dimension]}"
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
        result=result,
    )

    print("\nVALIDATED FINAL SCORES")
    print("=" * 65)

    for item in assessment.dimensions:
        print(
            f"{item.dimension.value:16s} "
            f"score={item.score} "
            f"valid_references={len(item.evidence_ids)}"
        )

    print("\nFINAL RESULT")
    print("=" * 65)
    print("Quality:", assessment.quality)
    print("Score:", assessment.overall_score)
    print("Criterion coverage:", assessment.coverage)
    print("Segment coverage:", result.segment_coverage)


if __name__ == "__main__":
    main()