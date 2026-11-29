
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "ClassCue"
    version: str = "1.0.0"
    tagline: str = "Every lesson. Better understood."

    ollama_host: str = field(
        default_factory=lambda: os.getenv(
            "OLLAMA_HOST", "http://localhost:11434"
        )
    )
    ollama_model: str = field(
        default_factory=lambda: os.getenv(
            "OLLAMA_MODEL", "qwen2.5:3b"
        )
    )
    ai_timeout: int = 300
    ai_temperature: float = 0.1

    whisper_model: str = field(
        default_factory=lambda: os.getenv("WHISPER_MODEL", "base")
    )
    whisper_device: str = field(
        default_factory=lambda: os.getenv("WHISPER_DEVICE", "cpu")
    )
    whisper_compute_type: str = field(
        default_factory=lambda: os.getenv(
            "WHISPER_COMPUTE_TYPE", "int8"
        )
    )

    max_upload_mb: int = 1024
    max_duration_seconds: int = 7200

    segment_duration: int = 300
    segment_overlap: int = 20
    frame_interval: int = 10

    video_extensions: tuple[str, ...] = (
        "mp4", "mov", "mkv", "webm", "avi"
    )
    transcript_extensions: tuple[str, ...] = (
        "vtt", "srt", "txt"
    )

    assets_dir: Path = (
        PROJECT_ROOT / "classcue" / "presentation" / "assets"
    )
    prompts_dir: Path = PROJECT_ROOT / "classcue" / "prompts"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
