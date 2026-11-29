
import json
import math
import subprocess
from pathlib import Path

from classcue.domain.models import Recording, SourceType
from classcue.settings import Settings


class MediaError(RuntimeError):
    pass


class MediaService:

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _execute(
        command: list[str],
        timeout: int,
    ) -> str:
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=True,
            )
            return result.stdout

        except FileNotFoundError as exc:
            raise MediaError(
                f"{command[0]} is not installed or available in PATH."
            ) from exc

        except subprocess.TimeoutExpired as exc:
            raise MediaError(
                "Media processing exceeded the allowed time."
            ) from exc

        except subprocess.CalledProcessError as exc:
            raise MediaError(
                "Unable to process the recording. "
                "The file may be damaged or unsupported."
            ) from exc

    def inspect(
        self,
        path: Path,
        source: SourceType = SourceType.UPLOAD,
        title: str | None = None,
    ) -> Recording:
        path = path.resolve()

        if not path.is_file():
            raise MediaError("Recording file does not exist.")

        extension = path.suffix.lower().lstrip(".")

        if extension not in self._config.video_extensions:
            raise MediaError(
                f"Unsupported video format: {extension}"
            )

        size = path.stat().st_size

        if size == 0:
            raise MediaError("The recording is empty.")

        if size > self._config.max_upload_bytes:
            raise MediaError(
                f"Recording exceeds the "
                f"{self._config.max_upload_mb} MB limit."
            )

        output = self._execute(
            [
                "ffprobe",
                "-v", "error",
                "-show_format",
                "-show_streams",
                "-of", "json",
                str(path),
            ],
            timeout=60,
        )

        try:
            metadata = json.loads(output)
        except json.JSONDecodeError as exc:
            raise MediaError(
                "Unable to read recording metadata."
            ) from exc

        streams = metadata.get("streams", [])

        video = next(
            (
                stream for stream in streams
                if stream.get("codec_type") == "video"
                and not stream.get(
                    "disposition", {}
                ).get("attached_pic", 0)
            ),
            None,
        )

        if video is None:
            raise MediaError("No video stream was found.")

        has_audio = any(
            stream.get("codec_type") == "audio"
            for stream in streams
        )

        try:
            duration = float(
                metadata.get("format", {}).get("duration", 0)
            )
        except (TypeError, ValueError) as exc:
            raise MediaError(
                "Recording duration could not be determined."
            ) from exc

        if not math.isfinite(duration) or duration <= 0:
            raise MediaError("Invalid recording duration.")

        if duration > self._config.max_duration_seconds:
            raise MediaError(
                "Recording exceeds the maximum supported duration."
            )

        return Recording(
            title=title or path.stem,
            source=source,
            path=path,
            duration=duration,
            size_bytes=size,
            width=int(video.get("width", 0)),
            height=int(video.get("height", 0)),
            has_audio=has_audio,
        )

    def extract_audio(
        self,
        recording: Recording,
        output_path: Path,
    ) -> Path:
        if not recording.has_audio:
            raise MediaError(
                "The recording does not contain an audio stream."
            )

        output_path = output_path.resolve()

        if output_path.suffix.lower() != ".wav":
            raise MediaError("Audio output must be a WAV file.")

        if output_path == recording.path.resolve():
            raise MediaError(
                "Audio output cannot overwrite the recording."
            )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        timeout = max(
            120,
            int(recording.duration * 2),
        )

        try:
            self._execute(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-hide_banner",
                    "-loglevel", "error",
                    "-y",
                    "-i", str(recording.path),
                    "-map", "0:a:0",
                    "-vn",
                    "-ac", "1",
                    "-ar", "16000",
                    "-c:a", "pcm_s16le",
                    str(output_path),
                ],
                timeout=timeout,
            )

            if (
                not output_path.is_file()
                or output_path.stat().st_size <= 44
            ):
                raise MediaError("Audio extraction failed.")

        except MediaError:
            output_path.unlink(missing_ok=True)
            raise

        return output_path
