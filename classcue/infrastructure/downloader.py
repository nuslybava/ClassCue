
import re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

import gdown
import yt_dlp

from classcue.settings import Settings

from classcue.infrastructure.direct_downloader import (
    RecordingDownloader as DirectVideoDownloader,
    DownloadError,
    DownloadProgress,
)


class YouTubeDownloader:

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _video_id(url: str) -> str:

        parsed = urlsplit(url)
        host = parsed.hostname or ""

        if host == "youtu.be":
            video_id = parsed.path.strip("/")

        elif parsed.path.startswith(("/shorts/", "/live/")):
            video_id = parsed.path.split("/")[2]

        else:
            video_id = parse_qs(
                parsed.query
            ).get("v", [""])[0]

        if not re.fullmatch(
            r"[A-Za-z0-9_-]{11}",
            video_id,
        ):
            raise DownloadError(
                "Invalid YouTube video URL."
            )

        return video_id

    def download(
        self,
        url: str,
        directory: Path,
        on_progress: DownloadProgress | None = None,
    ) -> Path:

        video_id = self._video_id(url)

        canonical_url = (
            f"https://www.youtube.com/watch?v={video_id}"
        )

        def progress_hook(data):

            downloaded = data.get(
                "downloaded_bytes",
                0,
            )

            if downloaded > self._config.max_upload_bytes:
                raise DownloadError(
                    "Video exceeds the download size limit."
                )

            if data.get("status") == "downloading":

                if on_progress:
                    on_progress(downloaded, None)

        options = {
            "format": (
                "bv*[height<=720]+ba/"
                "b[height<=720]"
            ),
            "merge_output_format": "mp4",
            "outtmpl": str(
                directory / "youtube_recording.%(ext)s"
            ),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 30,
            "retries": 2,
            "fragment_retries": 2,
            "max_filesize": self._config.max_upload_bytes,
            "progress_hooks": [progress_hook],
            "restrictfilenames": True,
            "cachedir": False,
            "ignoreconfig": True,
        }

        try:

            with yt_dlp.YoutubeDL(options) as downloader:

                info = downloader.extract_info(
                    canonical_url,
                    download=False,
                )

                duration = info.get("duration")

                if (
                    duration is not None
                    and duration >
                    self._config.max_duration_seconds
                ):
                    raise DownloadError(
                        "Video exceeds the maximum "
                        "supported duration."
                    )

                if info.get("is_live"):
                    raise DownloadError(
                        "Live streams are not supported."
                    )

                downloader.download([canonical_url])

            candidates = [
                path
                for path in directory.glob(
                    "youtube_recording.*"
                )
                if path.suffix.lower().lstrip(".")
                in self._config.video_extensions
            ]

            if not candidates:
                raise DownloadError(
                    "No completed YouTube recording was found."
                )

            output = max(
                candidates,
                key=lambda path: path.stat().st_size,
            )

            if on_progress:
                size = output.stat().st_size
                on_progress(size, size)

            return output

        except DownloadError:
            raise

        except Exception as exc:
            raise DownloadError(
                "Unable to retrieve the YouTube recording. "
                "The video may be restricted or unavailable. "
                f"{exc}"
            ) from exc


class GoogleDriveDownloader:

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _file_id(url: str) -> str:

        parsed = urlsplit(url)

        match = re.search(
            r"/file/d/([A-Za-z0-9_-]+)",
            parsed.path,
        )

        if match:
            file_id = match.group(1)

        else:
            file_id = parse_qs(
                parsed.query
            ).get("id", [""])[0]

        if not re.fullmatch(
            r"[A-Za-z0-9_-]{10,200}",
            file_id,
        ):
            raise DownloadError(
                "Please provide a Google Drive file link, "
                "not a folder link."
            )

        return file_id

    def download(
        self,
        url: str,
        directory: Path,
        on_progress: DownloadProgress | None = None,
    ) -> Path:

        file_id = self._file_id(url)

        output = directory / "drive_recording.mp4"

        try:

            if on_progress:
                on_progress(0, None)

            result = gdown.download(
                id=file_id,
                output=str(output),
                quiet=True,
                use_cookies=False,
            )

            if not result or not output.exists():
                raise DownloadError(
                    "Unable to access the Google Drive file."
                )

            size = output.stat().st_size

            if size == 0:
                raise DownloadError(
                    "Downloaded file is empty."
                )

            if size > self._config.max_upload_bytes:
                raise DownloadError(
                    "Recording exceeds the file size limit."
                )

            if on_progress:
                on_progress(size, size)

            return output

        except Exception as exc:

            output.unlink(missing_ok=True)

            if isinstance(exc, DownloadError):
                raise

            raise DownloadError(
                "Unable to retrieve the Google Drive recording. "
                "Check the file's access permissions."
            ) from exc


class RecordingDownloader:

    YOUTUBE_HOSTS = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
    }

    GOOGLE_DRIVE_HOSTS = {
        "drive.google.com",
    }

    def __init__(self, config: Settings):

        self._config = config

        self._direct = DirectVideoDownloader(config)
        self._youtube = YouTubeDownloader(config)
        self._drive = GoogleDriveDownloader(config)

    def detect_provider(self, url: str) -> str:

        try:

            parsed = urlsplit(url.strip())

            if parsed.scheme != "https":
                raise DownloadError(
                    "Please provide a secure HTTPS URL."
                )

            if not parsed.hostname:
                raise DownloadError(
                    "Invalid recording URL."
                )

            if parsed.username or parsed.password:
                raise DownloadError(
                    "URLs containing credentials "
                    "are not supported."
                )

            if parsed.port not in (None, 443):
                raise DownloadError(
                    "Unsupported URL port."
                )

            host = parsed.hostname.lower()

            if host in self.YOUTUBE_HOSTS:
                return "YouTube"

            if host in self.GOOGLE_DRIVE_HOSTS:
                return "Google Drive"

            return "Direct video"

        except ValueError as exc:
            raise DownloadError(
                "Invalid recording URL."
            ) from exc

    def download(
        self,
        url: str,
        directory: Path,
        on_progress: DownloadProgress | None = None,
    ) -> Path:

        provider = self.detect_provider(url)

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        if provider == "YouTube":
            strategy = self._youtube

        elif provider == "Google Drive":
            strategy = self._drive

        else:
            strategy = self._direct

        output = strategy.download(
            url=url,
            directory=directory,
            on_progress=on_progress,
        )

        if not output.is_file():
            raise DownloadError(
                "Recording download failed."
            )

        size = output.stat().st_size

        if size == 0:
            output.unlink(missing_ok=True)

            raise DownloadError(
                "Downloaded recording is empty."
            )

        if size > self._config.max_upload_bytes:

            output.unlink(missing_ok=True)

            raise DownloadError(
                "Recording exceeds the file size limit."
            )

        return output
