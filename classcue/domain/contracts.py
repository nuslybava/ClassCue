
from collections.abc import Callable
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

from classcue.domain.models import (
    AnalysisProgress,
    TranscriptSegment,
)


T = TypeVar("T", bound=BaseModel)

ProgressCallback = Callable[[AnalysisProgress], None]


class AIProvider(Protocol):

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        ...


class TranscriptionProvider(Protocol):

    def transcribe(
        self,
        audio_path: Path,
        on_progress: ProgressCallback | None = None,
    ) -> list[TranscriptSegment]:
        ...
