import gc

import re
import wave
from pathlib import Path

import numpy as np
import srt
import webvtt
from faster_whisper import WhisperModel

from classcue.domain.contracts import ProgressCallback
from classcue.domain.models import AnalysisProgress, TranscriptSegment
from classcue.settings import Settings


class TranscriptionError(RuntimeError):
    pass


def parse_timestamp(value: str) -> float:
    parts = value.replace(",", ".").split(":")

    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours = "0"
        minutes, seconds = parts
    else:
        raise ValueError(f"Invalid timestamp: {value}")

    return (
        int(hours) * 3600
        + int(minutes) * 60
        + float(seconds)
    )


def clean_text(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value)
    return " ".join(value.split())


class SubtitleReader:

    def read(self, path: Path) -> list[TranscriptSegment]:
        if not path.is_file():
            raise TranscriptionError(
                "Transcript file does not exist."
            )

        try:
            extension = path.suffix.lower()

            if extension == ".vtt":
                segments = self._read_vtt(path)

            elif extension == ".srt":
                segments = self._read_srt(path)

            else:
                raise TranscriptionError(
                    f"Unsupported transcript format: {extension}"
                )

        except TranscriptionError:
            raise

        except Exception as exc:
            raise TranscriptionError(
                f"Unable to parse the supplied transcript: {exc}"
            ) from exc

        if not segments:
            raise TranscriptionError(
                "The transcript contains no usable dialogue."
            )

        return sorted(
            segments,
            key=lambda item: item.start,
        )

    @staticmethod
    def _read_vtt(path: Path) -> list[TranscriptSegment]:
        segments = []

        for caption in webvtt.read(str(path)):
            raw_text = caption.raw_text.strip()
            speaker = None

            voice = re.match(
                r"<v\s+([^>]+)>",
                raw_text,
            )

            if voice:
                speaker = voice.group(1).strip()

            else:
                prefix = re.match(
                    r"^([^:\n]{1,60}):\s+",
                    raw_text,
                )

                if prefix:
                    speaker = prefix.group(1).strip()
                    raw_text = raw_text[prefix.end():]

            text = clean_text(raw_text)
            start = parse_timestamp(caption.start)
            end = parse_timestamp(caption.end)

            if text and end > start:
                segments.append(
                    TranscriptSegment(
                        start=start,
                        end=end,
                        text=text,
                        speaker=speaker,
                    )
                )

        return segments

    @staticmethod
    def _read_srt(path: Path) -> list[TranscriptSegment]:
        content = path.read_text(
            encoding="utf-8-sig"
        )

        segments = []

        for caption in srt.parse(content):
            text = clean_text(caption.content)
            start = caption.start.total_seconds()
            end = caption.end.total_seconds()

            if text and start >= 0 and end > start:
                segments.append(
                    TranscriptSegment(
                        start=start,
                        end=end,
                        text=text,
                    )
                )

        return segments


class WhisperTranscriber:

    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2
    CHANNELS = 1

    def __init__(self, config: Settings):
        self._config = config
        self._model: WhisperModel | None = None

    def _get_model(self) -> WhisperModel:
        if self._model is None:
            self._model = WhisperModel(
                self._config.whisper_model,
                device=self._config.whisper_device,
                compute_type=self._config.whisper_compute_type,
            )

        return self._model

    @classmethod
    def _load_audio(cls, audio_path: Path) -> np.ndarray:
        """
        Load normalized PCM audio directly from the WAV file
        produced by MediaService.

        This avoids redundant audio decoding through PyAV.
        """

        if not audio_path.is_file():
            raise TranscriptionError(
                "Audio file does not exist."
            )

        try:
            with wave.open(str(audio_path), "rb") as wav:

                if wav.getnchannels() != cls.CHANNELS:
                    raise TranscriptionError(
                        "Expected mono audio."
                    )

                if wav.getframerate() != cls.SAMPLE_RATE:
                    raise TranscriptionError(
                        "Expected a 16 kHz audio sample rate."
                    )

                if wav.getsampwidth() != cls.SAMPLE_WIDTH:
                    raise TranscriptionError(
                        "Expected 16-bit PCM audio."
                    )

                if wav.getcomptype() != "NONE":
                    raise TranscriptionError(
                        "Expected uncompressed PCM audio."
                    )

                frame_count = wav.getnframes()

                if frame_count <= 0:
                    raise TranscriptionError(
                        "The audio file is empty."
                    )

                raw_audio = wav.readframes(frame_count)

            audio = np.frombuffer(
                raw_audio,
                dtype="<i2",
            ).astype(np.float32)

            audio /= 32768.0

            if audio.size == 0:
                raise TranscriptionError(
                    "No audio samples could be loaded."
                )

            return audio

        except TranscriptionError:
            raise

        except Exception as exc:
            raise TranscriptionError(
                f"Unable to load PCM audio: {exc}"
            ) from exc

    @staticmethod
    def _emit_progress(
        callback: ProgressCallback | None,
        message: str,
        percentage: float,
    ) -> None:

        if callback is not None:
            callback(
                AnalysisProgress(
                    stage="transcription",
                    message=message,
                    percentage=max(
                        0.0,
                        min(100.0, percentage),
                    ),
                )
            )

    def transcribe(
        self,
        audio_path: Path,
        on_progress: ProgressCallback | None = None,
    ) -> list[TranscriptSegment]:

        try:
            self._emit_progress(
                on_progress,
                "Loading classroom audio",
                0.0,
            )

            audio = self._load_audio(audio_path)

            duration = max(
                audio.size / self.SAMPLE_RATE,
                1.0,
            )

            self._emit_progress(
                on_progress,
                "Initializing Whisper model",
                0.0,
            )

            model = self._get_model()

            self._emit_progress(
                on_progress,
                "Detecting speech and preparing transcription",
                0.0,
            )

            generated, info = model.transcribe(
                audio,
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
            )

            transcript: list[TranscriptSegment] = []

            for segment in generated:

                text = segment.text.strip()

                start = max(
                    0.0,
                    float(segment.start),
                )

                end = float(segment.end)

                if text and end > start:
                    transcript.append(
                        TranscriptSegment(
                            start=start,
                            end=end,
                            text=text,
                        )
                    )

                percentage = min(
                    99.0,
                    end / duration * 100.0,
                )

                self._emit_progress(
                    on_progress,
                    (
                        "Transcribing classroom audio "
                        f"({len(transcript)} dialogue cues)"
                    ),
                    percentage,
                )

            if not transcript:
                raise TranscriptionError(
                    "No intelligible speech was detected."
                )

            transcript.sort(
                key=lambda item: item.start
            )

            self._emit_progress(
                on_progress,
                (
                    "Transcription complete "
                    f"({len(transcript)} dialogue cues)"
                ),
                100.0,
            )

            return transcript

        except TranscriptionError:
            raise

        except Exception as exc:
            raise TranscriptionError(
                f"Automatic transcription failed: "
                f"{type(exc).__name__}: {exc}"
            ) from exc

        finally:
            if self._config.whisper_device == "cuda":
                self._model = None
                model = None
                generated = None
                gc.collect()
