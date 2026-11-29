
import argparse

from pathlib import Path
from time import perf_counter

from classcue.application.segmentation import (
    TranscriptSegmenter,
)
from classcue.infrastructure.transcription import (
    SubtitleReader,
)
from classcue.settings import settings


def format_time(seconds: float) -> str:
    total = int(seconds)

    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Test ClassCue transcript segmentation."
    )

    parser.add_argument(
        "transcript",
        type=Path,
        help="Path to a VTT or SRT transcript.",
    )

    args = parser.parse_args()

    started = perf_counter()

    reader = SubtitleReader()
    transcript = reader.read(args.transcript)

    segmenter = TranscriptSegmenter(settings)
    windows = segmenter.split(transcript)

    print("\nClassCue Transcript Segmentation")
    print("=" * 65)

    print(f"Original cues: {len(transcript)}")
    print(f"Analysis windows: {len(windows)}")
    print(f"Window duration: {settings.segment_duration}s")
    print(f"Overlap: {settings.segment_overlap}s")

    print("-" * 65)

    for window in windows:

        print(
            f"Segment {window.index:02d} | "
            f"{format_time(window.start)} - "
            f"{format_time(window.end)} | "
            f"Cues: {len(window.cues):3d} | "
            f"Words: {window.word_count:4d}"
        )

    unique_cues = {
        cue.id
        for window in windows
        for cue in window.cues
    }

    total_cues = sum(
        len(window.cues)
        for window in windows
    )

    print("-" * 65)

    print(f"Unique cues retained: {len(unique_cues)}")
    print(f"Repeated cues: {total_cues - len(unique_cues)}")

    coverage = (
        len(unique_cues) / len(transcript) * 100
        if transcript
        else 0
    )

    print(f"Transcript coverage: {coverage:.2f}%")

    print(
        f"Processing time: "
        f"{perf_counter() - started:.2f}s"
    )

    assert len(unique_cues) == len(transcript), (
        "Segmentation lost transcript cues."
    )

    print("\nSegmentation test passed.")


if __name__ == "__main__":
    main()
