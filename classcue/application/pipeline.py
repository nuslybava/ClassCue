
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from classcue.application.assessment import AssessmentService
from classcue.application.evidence import EvidenceVerifier
from classcue.application.finalizer import AssessmentFinalizer
from classcue.application.segment_analyzer import SegmentAnalyzer
from classcue.application.segmentation import TranscriptSegmenter

from classcue.domain.contracts import ProgressCallback
from classcue.domain.models import (
    AnalysisProgress,
    Assessment,
    Recording,
    TranscriptSegment,
)
from classcue.domain.rubric import Rubric, default_rubric

from classcue.infrastructure.ai_provider import OllamaProvider
from classcue.infrastructure.media import MediaService
from classcue.infrastructure.media_analysis import (
    MediaAnalyzer,
    MediaAnalysisResult,
)
from classcue.infrastructure.transcription import (
    SubtitleReader,
    WhisperTranscriber,
)
from classcue.settings import Settings


@dataclass(slots=True)
class PipelineResult:

    recording: Recording
    assessment: Assessment
    transcript: list[TranscriptSegment]
    media_analysis: MediaAnalysisResult

    transcript_source: str

    completed_segments: int
    total_segments: int

    processing_seconds: float


class ClassroomPipeline:

    def __init__(
        self,
        config: Settings,
        rubric: Rubric | None = None,
    ):

        self._config = config
        self._rubric = rubric or default_rubric()

        self._media = MediaService(config)
        self._media_analyzer = MediaAnalyzer(config)

        self._subtitle_reader = SubtitleReader()
        self._transcriber = WhisperTranscriber(config)

        self._provider = OllamaProvider(config)

        self._assessment_service = AssessmentService(
            segmenter=TranscriptSegmenter(config),
            analyzer=SegmentAnalyzer(
                provider=self._provider,
                rubric=self._rubric,
                prompt_path=(
                    config.prompts_dir
                    / "segment_analysis.txt"
                ),
            ),
            verifier=EvidenceVerifier(),
        )

        self._finalizer = AssessmentFinalizer(
            provider=self._provider,
            rubric=self._rubric,
            prompt_path=(
                config.prompts_dir
                / "final_assessment.txt"
            ),
        )

    def inspect_recording(
        self,
        video_path: Path,
    ) -> Recording:

        return self._media.inspect(video_path)

    @staticmethod
    def _emit(
        callback: ProgressCallback | None,
        stage: str,
        message: str,
        percentage: float,
    ) -> None:

        if callback is not None:

            callback(
                AnalysisProgress(
                    stage=stage,
                    message=message,
                    percentage=min(
                        100.0,
                        max(0.0, percentage),
                    ),
                )
            )

    def _map_progress(
        self,
        callback: ProgressCallback | None,
        start: float,
        end: float,
    ) -> ProgressCallback:

        def mapped(progress: AnalysisProgress) -> None:

            percentage = (
                start
                + (progress.percentage / 100)
                * (end - start)
            )

            self._emit(
                callback,
                stage=progress.stage,
                message=progress.message,
                percentage=percentage,
            )

        return mapped

    @staticmethod
    def _validate_transcript(
        transcript: list[TranscriptSegment],
        recording: Recording,
    ) -> list[TranscriptSegment]:

        if not transcript:
            raise ValueError(
                "No usable transcript was available."
            )

        tolerance = 5.0

        if max(
            item.end for item in transcript
        ) > recording.duration + tolerance:

            raise ValueError(
                "Transcript timestamps exceed the recording "
                "duration. Verify that the subtitle file "
                "belongs to this recording."
            )

        usable = []

        for item in transcript:

            end = min(
                item.end,
                recording.duration,
            )

            if item.start >= end:
                continue

            usable.append(
                item.model_copy(
                    update={"end": end}
                )
            )

        if not usable:
            raise ValueError(
                "No transcript cues fall within the recording."
            )

        return usable

    def run(
        self,
        video_path: Path,
        transcript_path: Path | None = None,
        analyze_media: bool = True,
        on_progress: ProgressCallback | None = None,
    ) -> PipelineResult:

        started = perf_counter()

        self._emit(
            on_progress,
            "validation",
            "Validating classroom recording",
            0,
        )

        recording = self.inspect_recording(video_path)

        if not self._provider.health_check():
            raise RuntimeError(
                "The configured AI model is unavailable. "
                "Verify that Ollama is running."
            )

        self._emit(
            on_progress,
            "validation",
            "Recording validated",
            5,
        )

        media_result = MediaAnalysisResult()

        with TemporaryDirectory(
            prefix="classcue_"
        ) as temporary_directory:

            workspace = Path(temporary_directory)

            audio_path: Path | None = None

            needs_audio = (
                transcript_path is None
                or analyze_media
            )

            if recording.has_audio and needs_audio:

                self._emit(
                    on_progress,
                    "audio_extraction",
                    "Extracting classroom audio",
                    5,
                )

                try:

                    audio_path = self._media.extract_audio(
                        recording,
                        workspace / "classroom.wav",
                    )

                except Exception:

                    if transcript_path is None:
                        raise

                    media_result.limitations.append(
                        "Audio extraction failed. "
                        "Continuing with supplied subtitles."
                    )

            self._emit(
                on_progress,
                "audio_extraction",
                (
                    "Audio preparation complete"
                    if audio_path
                    else "Audio extraction skipped or unavailable"
                ),
                10,
            )

            # Load supplied subtitles or generate a transcript.

            if transcript_path is not None:

                self._emit(
                    on_progress,
                    "transcription",
                    "Reading supplied classroom subtitles",
                    10,
                )

                transcript = self._subtitle_reader.read(
                    transcript_path
                )

                transcript_source = "Provided subtitles"

            else:

                if audio_path is None:
                    raise ValueError(
                        "The recording has no usable audio. "
                        "Supply a matching VTT or SRT transcript."
                    )

                self._emit(
                    on_progress,
                    "transcription",
                    "Generating transcript using Whisper",
                    10,
                )

                transcript = self._transcriber.transcribe(
                    audio_path,
                    on_progress=self._map_progress(
                        on_progress,
                        10,
                        35,
                    ),
                )

                transcript_source = "Automatic transcription"

            transcript = self._validate_transcript(
                transcript,
                recording,
            )

            self._emit(
                on_progress,
                "transcription",
                f"Prepared {len(transcript)} dialogue cues",
                35,
            )

            # Measure audio and video quality.

            if analyze_media:

                if audio_path is not None:

                    try:

                        metrics, observations = (
                            self._media_analyzer.analyze_audio(
                                audio_path,
                                on_progress=self._map_progress(
                                    on_progress,
                                    35,
                                    40,
                                ),
                            )
                        )

                        media_result.audio = metrics

                        media_result.observations.extend(
                            observations
                        )

                    except Exception as exc:

                        media_result.limitations.append(
                            f"Audio measurements unavailable "
                            f"({type(exc).__name__})."
                        )

                else:

                    media_result.limitations.append(
                        "No usable audio measurements."
                    )

                self._emit(
                    on_progress,
                    "audio_analysis",
                    "Audio measurement stage complete",
                    40,
                )

                try:

                    metrics, observations = (
                        self._media_analyzer.analyze_visual(
                            recording,
                            on_progress=self._map_progress(
                                on_progress,
                                40,
                                50,
                            ),
                        )
                    )

                    media_result.visual = metrics

                    media_result.observations.extend(
                        observations
                    )

                except Exception as exc:

                    media_result.limitations.append(
                        f"Visual measurements unavailable "
                        f"({type(exc).__name__})."
                    )

                media_result.limitations.extend([
                    "Video measurements are based on "
                    "sampled full-screen frames.",

                    "Audio and visual indicators require "
                    "contextual human interpretation.",
                ])

            else:

                media_result.limitations.append(
                    "Audio and visual measurements were skipped "
                    "in transcript-first mode."
                )

            self._emit(
                on_progress,
                "media_analysis",
                (
                    "Media measurement stage complete"
                    if analyze_media
                    else "Media measurements skipped"
                ),
                50,
            )

            # Analyse every classroom transcript segment.

            transcript_result = (
                self._assessment_service.analyze_transcript(
                    transcript=transcript,
                    on_progress=self._map_progress(
                        on_progress,
                        50,
                        85,
                    ),
                )
            )

            self._emit(
                on_progress,
                "final_assessment",
                "Synthesising classroom evidence",
                85,
            )

            assessment = self._finalizer.finalize(
                recording_id=recording.id,
                result=transcript_result,
            )

            self._emit(
                on_progress,
                "final_assessment",
                "Classroom scoring complete",
                95,
            )

            # Consolidate limitations and prepare the result.

            assessment.limitations.extend(
                media_result.limitations
            )

            if transcript_path is not None:

                assessment.limitations.append(
                    "Supplied subtitles were checked against "
                    "recording duration, but their content "
                    "was not independently matched to the audio."
                )

            else:

                assessment.limitations.append(
                    "Automatic transcription may contain "
                    "recognition errors and does not reliably "
                    "identify individual speakers."
                )

            assessment.limitations = list(
                dict.fromkeys(assessment.limitations)
            )

            result = PipelineResult(
                recording=recording,
                assessment=assessment,
                transcript=transcript,
                media_analysis=media_result,
                transcript_source=transcript_source,
                completed_segments=(
                    transcript_result.completed_segments
                ),
                total_segments=(
                    transcript_result.total_segments
                ),
                processing_seconds=(
                    perf_counter() - started
                ),
            )

        self._emit(
            on_progress,
            "complete",
            "Classroom assessment complete",
            100,
        )

        return result
