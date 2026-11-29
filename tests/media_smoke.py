
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from classcue.infrastructure.media import MediaError, MediaService
from classcue.settings import settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--extract-audio", action="store_true")
    args = parser.parse_args()

    service = MediaService(settings)

    try:
        recording = service.inspect(args.video)

        print("\nRecording inspected successfully")
        print("-" * 40)
        print(f"Title: {recording.title}")
        print(f"Duration: {recording.duration / 60:.2f} minutes")
        print(f"Size: {recording.size_bytes / 1024**2:.2f} MB")
        print(f"Resolution: {recording.width} x {recording.height}")
        print(f"Audio available: {recording.has_audio}")

        if args.extract_audio and recording.has_audio:
            with TemporaryDirectory() as directory:
                audio = service.extract_audio(
                    recording,
                    Path(directory) / "audio.wav",
                )

                print("\nAudio extracted successfully")
                print(f"Audio size: {audio.stat().st_size / 1024**2:.2f} MB")

    except MediaError as exc:
        parser.exit(1, f"Media error: {exc}\n")


if __name__ == "__main__":
    main()
