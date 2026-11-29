
from collections.abc import Sequence

from classcue.application.analysis_models import SegmentAnalysis
from classcue.application.segmentation import AnalysisWindow
from classcue.domain.models import Evidence


class EvidenceVerifier:

    def verify(
        self,
        window: AnalysisWindow,
        analysis: SegmentAnalysis,
    ) -> list[Evidence]:

        cue_lookup = {
            cue.id: cue.segment
            for cue in window.cues
        }

        verified: list[Evidence] = []

        for candidate in analysis.evidence:

            cue_ids = list(dict.fromkeys(candidate.cue_ids))

            if not cue_ids:
                continue

            if any(
                cue_id not in cue_lookup
                for cue_id in cue_ids
            ):
                continue

            segments = sorted(
                [cue_lookup[cue_id] for cue_id in cue_ids],
                key=lambda segment: segment.start,
            )

            start = min(
                segment.start for segment in segments
            )

            end = max(
                segment.end for segment in segments
            )

            quote = " | ".join(
                segment.text for segment in segments
            )

            verified.append(
                Evidence(
                    dimension=candidate.dimension,
                    kind=candidate.kind,
                    title=candidate.title,
                    observation=candidate.observation,
                    reasoning=candidate.reasoning,
                    start=start,
                    end=end,
                    quote=quote,
                    source="transcript",
                    verified=True,
                )
            )

        return verified

    def deduplicate(
        self,
        evidence: Sequence[Evidence],
    ) -> list[Evidence]:

        unique: list[Evidence] = []
        seen: set[tuple] = set()

        for item in evidence:

            fingerprint = (
                item.dimension,
                item.kind,
                round(item.start, 2),
                round(item.end, 2),
                " ".join(
                    (item.quote or "").lower().split()
                ),
            )

            if fingerprint in seen:
                continue

            seen.add(fingerprint)
            unique.append(item)

        return sorted(
            unique,
            key=lambda item: item.start,
        )
