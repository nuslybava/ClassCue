
import wave

from pathlib import Path

import cv2
import numpy as np
from pydantic import BaseModel, Field

from classcue.domain.contracts import ProgressCallback
from classcue.domain.models import AnalysisProgress, Recording
from classcue.settings import Settings


class AudioMetrics(BaseModel):
    duration_seconds: float
    average_volume_dbfs: float
    peak_volume_dbfs: float
    quiet_percentage: float
    clipping_percentage: float


class VisualMetrics(BaseModel):
    sampled_frames: int
    average_brightness: float
    dark_percentage: float
    bright_percentage: float
    blurry_percentage: float
    black_percentage: float
    static_percentage: float


class MediaObservation(BaseModel):
    start: float
    end: float
    category: str
    description: str


class MediaAnalysisResult(BaseModel):
    audio: AudioMetrics | None = None
    visual: VisualMetrics | None = None

    observations: list[MediaObservation] = Field(
        default_factory=list
    )

    limitations: list[str] = Field(
        default_factory=list
    )


class MediaAnalyzer:

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _dbfs(value: float) -> float:
        return float(
            20 * np.log10(max(value, 1e-6))
        )

    @staticmethod
    def _progress(
        callback: ProgressCallback | None,
        stage: str,
        message: str,
        percentage: float,
    ) -> None:

        if callback:
            callback(
                AnalysisProgress(
                    stage=stage,
                    message=message,
                    percentage=min(100, max(0, percentage)),
                )
            )

    def analyze_audio(
        self,
        audio_path: Path,
        on_progress: ProgressCallback | None = None,
    ) -> tuple[AudioMetrics, list[MediaObservation]]:

        observations: list[MediaObservation] = []

        total_samples = 0
        total_energy = 0.0
        clipped_samples = 0
        peak = 0.0

        quiet_windows = 0
        total_windows = 0

        quiet_start: float | None = None

        with wave.open(str(audio_path), "rb") as audio:

            if audio.getsampwidth() != 2:
                raise ValueError(
                    "Expected 16-bit PCM audio."
                )

            sample_rate = audio.getframerate()
            channels = audio.getnchannels()
            total_frames = audio.getnframes()

            duration = total_frames / sample_rate

            if total_frames <= 0:
                raise ValueError("Audio contains no samples.")

            window_seconds = 1
            frames_per_window = (
                sample_rate * window_seconds
            )

            processed_frames = 0

            while True:

                raw = audio.readframes(
                    frames_per_window
                )

                if not raw:
                    break

                samples = (
                    np.frombuffer(raw, dtype="<i2")
                    .astype(np.float64)
                    / 32768.0
                )

                if samples.size == 0:
                    continue

                start = processed_frames / sample_rate

                frames_read = samples.size // channels
                processed_frames += frames_read

                end = processed_frames / sample_rate

                energy = float(
                    np.sum(samples ** 2)
                )

                rms = float(
                    np.sqrt(energy / samples.size)
                )

                volume = self._dbfs(rms)

                total_samples += samples.size
                total_energy += energy

                peak = max(
                    peak,
                    float(np.max(np.abs(samples))),
                )

                clipped_samples += int(
                    np.count_nonzero(
                        np.abs(samples) >= 0.99
                    )
                )

                total_windows += 1

                if volume < -45:

                    quiet_windows += 1

                    if quiet_start is None:
                        quiet_start = start

                elif quiet_start is not None:

                    if start - quiet_start >= 15:

                        observations.append(
                            MediaObservation(
                                start=quiet_start,
                                end=start,
                                category="quiet_audio",
                                description=(
                                    "Extended low-level audio "
                                    "interval. Review the context "
                                    "before interpreting it."
                                ),
                            )
                        )

                    quiet_start = None

                if total_windows % 10 == 0:

                    self._progress(
                        on_progress,
                        stage="audio_analysis",
                        message=(
                            f"Analysing audio: "
                            f"{end / 60:.1f} minutes"
                        ),
                        percentage=(
                            processed_frames
                            / total_frames
                            * 100
                        ),
                    )

            if (
                quiet_start is not None
                and duration - quiet_start >= 15
            ):
                observations.append(
                    MediaObservation(
                        start=quiet_start,
                        end=duration,
                        category="quiet_audio",
                        description=(
                            "Extended low-level audio "
                            "near the end of the recording."
                        ),
                    )
                )

        average_rms = np.sqrt(
            total_energy / max(total_samples, 1)
        )

        metrics = AudioMetrics(
            duration_seconds=duration,
            average_volume_dbfs=round(
                self._dbfs(float(average_rms)), 2
            ),
            peak_volume_dbfs=round(
                self._dbfs(peak), 2
            ),
            quiet_percentage=round(
                quiet_windows / max(total_windows, 1) * 100,
                2,
            ),
            clipping_percentage=round(
                clipped_samples / max(total_samples, 1) * 100,
                4,
            ),
        )

        self._progress(
            on_progress,
            stage="audio_analysis",
            message="Audio measurements complete",
            percentage=100,
        )

        return metrics, observations

    def analyze_visual(
        self,
        recording: Recording,
        on_progress: ProgressCallback | None = None,
    ) -> tuple[VisualMetrics, list[MediaObservation]]:

        capture = cv2.VideoCapture(
            str(recording.path)
        )

        if not capture.isOpened():
            capture.release()
            raise RuntimeError(
                "Unable to open video for visual analysis."
            )

        observations: list[MediaObservation] = []

        interval = self._config.frame_interval

        if interval <= 0:
            capture.release()
            raise ValueError(
                "Frame interval must be positive."
            )

        brightness_values: list[float] = []

        dark = 0
        bright = 0
        blurry = 0
        black = 0
        static = 0
        comparisons = 0

        previous_frame = None

        timestamp = 0.0

        try:

            while timestamp < recording.duration:

                capture.set(
                    cv2.CAP_PROP_POS_MSEC,
                    timestamp * 1000,
                )

                success, frame = capture.read()

                if success and frame is not None:

                    resized = cv2.resize(
                        frame,
                        (640, 360),
                        interpolation=cv2.INTER_AREA,
                    )

                    gray = cv2.cvtColor(
                        resized,
                        cv2.COLOR_BGR2GRAY,
                    )

                    brightness = float(np.mean(gray))

                    brightness_values.append(
                        brightness
                    )

                    sharpness = float(
                        cv2.Laplacian(
                            gray,
                            cv2.CV_64F,
                        ).var()
                    )

                    if brightness < 35:
                        dark += 1

                    if brightness > 225:
                        bright += 1

                    if sharpness < 50:
                        blurry += 1

                    black_ratio = float(
                        np.mean(gray < 15)
                    )

                    if black_ratio > 0.95:

                        black += 1

                        observations.append(
                            MediaObservation(
                                start=timestamp,
                                end=min(
                                    timestamp + 1,
                                    recording.duration,
                                ),
                                category="black_frame",
                                description=(
                                    "A predominantly black "
                                    "video frame was sampled."
                                ),
                            )
                        )

                    if previous_frame is not None:

                        difference = float(
                            np.mean(
                                cv2.absdiff(
                                    previous_frame,
                                    gray,
                                )
                            )
                        )

                        comparisons += 1

                        if difference < 1.5:
                            static += 1

                    previous_frame = gray

                timestamp += interval

                self._progress(
                    on_progress,
                    stage="visual_analysis",
                    message=(
                        f"Analysing video frames "
                        f"({len(brightness_values)} sampled)"
                    ),
                    percentage=(
                        timestamp
                        / recording.duration
                        * 100
                    ),
                )

        finally:
            capture.release()

        count = len(brightness_values)

        if not count:
            raise RuntimeError(
                "No usable video frames were extracted."
            )

        metrics = VisualMetrics(
            sampled_frames=count,
            average_brightness=round(
                float(np.mean(brightness_values)), 2
            ),
            dark_percentage=round(dark / count * 100, 2),
            bright_percentage=round(bright / count * 100, 2),
            blurry_percentage=round(blurry / count * 100, 2),
            black_percentage=round(black / count * 100, 2),
            static_percentage=round(
                static / max(comparisons, 1) * 100,
                2,
            ),
        )

        self._progress(
            on_progress,
            stage="visual_analysis",
            message="Visual measurements complete",
            percentage=100,
        )

        return metrics, observations

    def analyze(
        self,
        recording: Recording,
        audio_path: Path | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> MediaAnalysisResult:

        result = MediaAnalysisResult()

        if audio_path is not None:

            try:
                result.audio, observations = (
                    self.analyze_audio(
                        audio_path,
                        on_progress,
                    )
                )

                result.observations.extend(
                    observations
                )

            except Exception as exc:

                result.limitations.append(
                    f"Audio analysis unavailable "
                    f"({type(exc).__name__})."
                )

        else:

            result.limitations.append(
                "Audio measurements were unavailable."
            )

        try:

            result.visual, observations = (
                self.analyze_visual(
                    recording,
                    on_progress,
                )
            )

            result.observations.extend(
                observations
            )

        except Exception as exc:

            result.limitations.append(
                f"Visual analysis unavailable "
                f"({type(exc).__name__})."
            )

        result.limitations.extend([
            "Visual measurements use sampled full-screen "
            "frames rather than continuous video analysis.",

            "Brightness and sharpness measurements cannot "
            "independently establish teaching quality.",

            "Quiet audio and static visuals may represent "
            "normal classroom activities.",

            "Teacher identity, emotional state and semantic "
            "visual content are not inferred.",
        ])

        return result

import wave

from pathlib import Path

import cv2
import numpy as np
from pydantic import BaseModel, Field

from classcue.domain.contracts import ProgressCallback
from classcue.domain.models import AnalysisProgress, Recording
from classcue.settings import Settings


class AudioMetrics(BaseModel):
    duration_seconds: float
    average_volume_dbfs: float
    peak_volume_dbfs: float
    quiet_percentage: float
    clipping_percentage: float


class VisualMetrics(BaseModel):
    sampled_frames: int
    average_brightness: float
    dark_percentage: float
    bright_percentage: float
    blurry_percentage: float
    black_percentage: float
    static_percentage: float


class MediaObservation(BaseModel):
    start: float
    end: float
    category: str
    description: str


class MediaAnalysisResult(BaseModel):
    audio: AudioMetrics | None = None
    visual: VisualMetrics | None = None

    observations: list[MediaObservation] = Field(
        default_factory=list
    )

    limitations: list[str] = Field(
        default_factory=list
    )


class MediaAnalyzer:

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _dbfs(value: float) -> float:
        return float(
            20 * np.log10(max(value, 1e-6))
        )

    @staticmethod
    def _progress(
        callback: ProgressCallback | None,
        stage: str,
        message: str,
        percentage: float,
    ) -> None:

        if callback:
            callback(
                AnalysisProgress(
                    stage=stage,
                    message=message,
                    percentage=min(100, max(0, percentage)),
                )
            )

    def analyze_audio(
        self,
        audio_path: Path,
        on_progress: ProgressCallback | None = None,
    ) -> tuple[AudioMetrics, list[MediaObservation]]:

        observations: list[MediaObservation] = []

        total_samples = 0
        total_energy = 0.0
        clipped_samples = 0
        peak = 0.0

        quiet_windows = 0
        total_windows = 0

        quiet_start: float | None = None

        with wave.open(str(audio_path), "rb") as audio:

            if audio.getsampwidth() != 2:
                raise ValueError(
                    "Expected 16-bit PCM audio."
                )

            sample_rate = audio.getframerate()
            channels = audio.getnchannels()
            total_frames = audio.getnframes()

            duration = total_frames / sample_rate

            if total_frames <= 0:
                raise ValueError("Audio contains no samples.")

            window_seconds = 1
            frames_per_window = (
                sample_rate * window_seconds
            )

            processed_frames = 0

            while True:

                raw = audio.readframes(
                    frames_per_window
                )

                if not raw:
                    break

                samples = (
                    np.frombuffer(raw, dtype="<i2")
                    .astype(np.float64)
                    / 32768.0
                )

                if samples.size == 0:
                    continue

                start = processed_frames / sample_rate

                frames_read = samples.size // channels
                processed_frames += frames_read

                end = processed_frames / sample_rate

                energy = float(
                    np.sum(samples ** 2)
                )

                rms = float(
                    np.sqrt(energy / samples.size)
                )

                volume = self._dbfs(rms)

                total_samples += samples.size
                total_energy += energy

                peak = max(
                    peak,
                    float(np.max(np.abs(samples))),
                )

                clipped_samples += int(
                    np.count_nonzero(
                        np.abs(samples) >= 0.99
                    )
                )

                total_windows += 1

                if volume < -45:

                    quiet_windows += 1

                    if quiet_start is None:
                        quiet_start = start

                elif quiet_start is not None:

                    if start - quiet_start >= 15:

                        observations.append(
                            MediaObservation(
                                start=quiet_start,
                                end=start,
                                category="quiet_audio",
                                description=(
                                    "Extended low-level audio "
                                    "interval. Review the context "
                                    "before interpreting it."
                                ),
                            )
                        )

                    quiet_start = None

                if total_windows % 10 == 0:

                    self._progress(
                        on_progress,
                        stage="audio_analysis",
                        message=(
                            f"Analysing audio: "
                            f"{end / 60:.1f} minutes"
                        ),
                        percentage=(
                            processed_frames
                            / total_frames
                            * 100
                        ),
                    )

            if (
                quiet_start is not None
                and duration - quiet_start >= 15
            ):
                observations.append(
                    MediaObservation(
                        start=quiet_start,
                        end=duration,
                        category="quiet_audio",
                        description=(
                            "Extended low-level audio "
                            "near the end of the recording."
                        ),
                    )
                )

        average_rms = np.sqrt(
            total_energy / max(total_samples, 1)
        )

        metrics = AudioMetrics(
            duration_seconds=duration,
            average_volume_dbfs=round(
                self._dbfs(float(average_rms)), 2
            ),
            peak_volume_dbfs=round(
                self._dbfs(peak), 2
            ),
            quiet_percentage=round(
                quiet_windows / max(total_windows, 1) * 100,
                2,
            ),
            clipping_percentage=round(
                clipped_samples / max(total_samples, 1) * 100,
                4,
            ),
        )

        self._progress(
            on_progress,
            stage="audio_analysis",
            message="Audio measurements complete",
            percentage=100,
        )

        return metrics, observations

    def analyze_visual(
        self,
        recording: Recording,
        on_progress: ProgressCallback | None = None,
    ) -> tuple[VisualMetrics, list[MediaObservation]]:

        capture = cv2.VideoCapture(
            str(recording.path)
        )

        if not capture.isOpened():
            capture.release()
            raise RuntimeError(
                "Unable to open video for visual analysis."
            )

        observations: list[MediaObservation] = []

        interval = self._config.frame_interval

        if interval <= 0:
            capture.release()
            raise ValueError(
                "Frame interval must be positive."
            )

        brightness_values: list[float] = []

        dark = 0
        bright = 0
        blurry = 0
        black = 0
        static = 0
        comparisons = 0

        previous_frame = None

        timestamp = 0.0

        try:

            while timestamp < recording.duration:

                capture.set(
                    cv2.CAP_PROP_POS_MSEC,
                    timestamp * 1000,
                )

                success, frame = capture.read()

                if success and frame is not None:

                    resized = cv2.resize(
                        frame,
                        (640, 360),
                        interpolation=cv2.INTER_AREA,
                    )

                    gray = cv2.cvtColor(
                        resized,
                        cv2.COLOR_BGR2GRAY,
                    )

                    brightness = float(np.mean(gray))

                    brightness_values.append(
                        brightness
                    )

                    sharpness = float(
                        cv2.Laplacian(
                            gray,
                            cv2.CV_64F,
                        ).var()
                    )

                    if brightness < 35:
                        dark += 1

                    if brightness > 225:
                        bright += 1

                    if sharpness < 50:
                        blurry += 1

                    black_ratio = float(
                        np.mean(gray < 15)
                    )

                    if black_ratio > 0.95:

                        black += 1

                        observations.append(
                            MediaObservation(
                                start=timestamp,
                                end=min(
                                    timestamp + 1,
                                    recording.duration,
                                ),
                                category="black_frame",
                                description=(
                                    "A predominantly black "
                                    "video frame was sampled."
                                ),
                            )
                        )

                    if previous_frame is not None:

                        difference = float(
                            np.mean(
                                cv2.absdiff(
                                    previous_frame,
                                    gray,
                                )
                            )
                        )

                        comparisons += 1

                        if difference < 1.5:
                            static += 1

                    previous_frame = gray

                timestamp += interval

                self._progress(
                    on_progress,
                    stage="visual_analysis",
                    message=(
                        f"Analysing video frames "
                        f"({len(brightness_values)} sampled)"
                    ),
                    percentage=(
                        timestamp
                        / recording.duration
                        * 100
                    ),
                )

        finally:
            capture.release()

        count = len(brightness_values)

        if not count:
            raise RuntimeError(
                "No usable video frames were extracted."
            )

        metrics = VisualMetrics(
            sampled_frames=count,
            average_brightness=round(
                float(np.mean(brightness_values)), 2
            ),
            dark_percentage=round(dark / count * 100, 2),
            bright_percentage=round(bright / count * 100, 2),
            blurry_percentage=round(blurry / count * 100, 2),
            black_percentage=round(black / count * 100, 2),
            static_percentage=round(
                static / max(comparisons, 1) * 100,
                2,
            ),
        )

        self._progress(
            on_progress,
            stage="visual_analysis",
            message="Visual measurements complete",
            percentage=100,
        )

        return metrics, observations

    def analyze(
        self,
        recording: Recording,
        audio_path: Path | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> MediaAnalysisResult:

        result = MediaAnalysisResult()

        if audio_path is not None:

            try:
                result.audio, observations = (
                    self.analyze_audio(
                        audio_path,
                        on_progress,
                    )
                )

                result.observations.extend(
                    observations
                )

            except Exception as exc:

                result.limitations.append(
                    f"Audio analysis unavailable "
                    f"({type(exc).__name__})."
                )

        else:

            result.limitations.append(
                "Audio measurements were unavailable."
            )

        try:

            result.visual, observations = (
                self.analyze_visual(
                    recording,
                    on_progress,
                )
            )

            result.observations.extend(
                observations
            )

        except Exception as exc:

            result.limitations.append(
                f"Visual analysis unavailable "
                f"({type(exc).__name__})."
            )

        result.limitations.extend([
            "Visual measurements use sampled full-screen "
            "frames rather than continuous video analysis.",

            "Brightness and sharpness measurements cannot "
            "independently establish teaching quality.",

            "Quiet audio and static visuals may represent "
            "normal classroom activities.",

            "Teacher identity, emotional state and semantic "
            "visual content are not inferred.",
        ])

        return result
