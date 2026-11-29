
from collections.abc import Sequence
from dataclasses import dataclass

from classcue.domain.models import TranscriptSegment
from classcue.settings import Settings


@dataclass(frozen=True, slots=True)
class TranscriptCue:
    id: int
    segment: TranscriptSegment


@dataclass(frozen=True, slots=True)
class AnalysisWindow:
    index: int
    start: float
    end: float
    cues: tuple[TranscriptCue, ...]

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def word_count(self) -> int:
        return sum(
            len(cue.segment.text.split())
            for cue in self.cues
        )

    def to_prompt_text(self) -> str:
        lines = []

        # Preserve speaker consistency without exposing names.
        speakers: dict[str, str] = {}

        for cue in self.cues:
            segment = cue.segment

            speaker = "Unknown speaker"

            if segment.speaker:
                if segment.speaker not in speakers:
                    speakers[segment.speaker] = (
                        f"Speaker {len(speakers) + 1}"
                    )

                speaker = speakers[segment.speaker]

            lines.append(
                f"[Cue {cue.id}] "
                f"[{segment.start:.2f}-{segment.end:.2f}s] "
                f"{speaker}: {segment.text}"
            )

        return "\n".join(lines)


class TranscriptSegmenter:

    def __init__(
        self,
        config: Settings,
        max_characters: int = 10000,
    ):
        self._window_size = config.segment_duration
        self._overlap = config.segment_overlap
        self._max_characters = max_characters

        if self._window_size <= 0:
            raise ValueError(
                "Window duration must be positive."
            )

        if not 0 <= self._overlap < self._window_size:
            raise ValueError(
                "Overlap must be smaller than window duration."
            )

        if self._max_characters <= 0:
            raise ValueError(
                "Character limit must be positive."
            )

    def split(
        self,
        transcript: Sequence[TranscriptSegment],
    ) -> list[AnalysisWindow]:

        if not transcript:
            return []

        ordered = sorted(
            transcript,
            key=lambda item: item.start,
        )

        cues = [
            TranscriptCue(
                id=index,
                segment=segment,
            )
            for index, segment in enumerate(
                ordered,
                start=1,
            )
        ]

        recording_end = max(
            cue.segment.end
            for cue in cues
        )

        windows: list[AnalysisWindow] = []

        start = 0.0

        while start < recording_end:

            end = min(
                start + self._window_size,
                recording_end,
            )

            selected = [
                cue
                for cue in cues
                if cue.segment.start < end
                and cue.segment.end > start
            ]

            for batch in self._split_by_size(selected):

                windows.append(
                    AnalysisWindow(
                        index=len(windows) + 1,
                        start=max(
                            start,
                            batch[0].segment.start,
                        ),
                        end=min(
                            end,
                            max(
                                cue.segment.end
                                for cue in batch
                            ),
                        ),
                        cues=tuple(batch),
                    )
                )

            if end >= recording_end:
                break

            start = end - self._overlap

        return windows

    def _split_by_size(
        self,
        cues: Sequence[TranscriptCue],
    ) -> list[list[TranscriptCue]]:

        batches: list[list[TranscriptCue]] = []

        current: list[TranscriptCue] = []
        current_size = 0

        for cue in cues:

            estimated_size = (
                len(cue.segment.text) + 80
            )

            if (
                current
                and current_size + estimated_size
                > self._max_characters
            ):
                batches.append(current)
                current = []
                current_size = 0

            current.append(cue)
            current_size += estimated_size

        if current:
            batches.append(current)

        return batches
