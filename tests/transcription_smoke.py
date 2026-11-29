
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from classcue.infrastructure.media import MediaService
from classcue.infrastructure.transcription import (
    SubtitleReader,
    WhisperTranscriber,
)
from classcue.settings import settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()

    started = perf_counter()

    if args.file.suffix.lower() in (".vtt", ".srt"):
        segments = SubtitleReader().read(args.file)
    else:
        media = MediaService(settings)
        recording = media.inspect(args.file)

        with TemporaryDirectory() as directory:
            audio = media.extract_audio(
                recording,
                Path(directory) / "audio.wav",
            )

            transcriber = WhisperTranscriber(settings)

            segments = transcriber.transcribe(
                audio,
                on_progress=lambda progress: print(
                    f"\rTranscribing: {progress.percentage:.1f}%",
                    end="",
                    flush=True,
                ),
            )

    elapsed = perf_counter() - started

    print("\n\nTranscription complete")
    print("-" * 40)
    print(f"Segments: {len(segments)}")
    print(f"Words: {sum(len(s.text.split()) for s in segments)}")
    print(f"First timestamp: {segments[0].start:.2f}s")
    print(f"Last timestamp: {segments[-1].end:.2f}s")
    print(f"Processing time: {elapsed:.2f}s")
    print(f"Speaker-labelled segments: "
          f"{sum(bool(s.speaker) for s in segments)}")


if __name__ == "__main__":
    main()
