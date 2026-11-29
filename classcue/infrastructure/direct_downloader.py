
import ipaddress
import socket
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import httpx

from classcue.settings import Settings


class DownloadError(RuntimeError):
    pass


DownloadProgress = Callable[[int, int | None], None]


class RecordingDownloader:

    CONTENT_TYPES = {
        "video/mp4": ".mp4",
        "video/quicktime": ".mov",
        "video/webm": ".webm",
        "video/x-matroska": ".mkv",
        "video/x-msvideo": ".avi",
    }

    def __init__(self, config: Settings):
        self._config = config

    @staticmethod
    def _validate_url(url: str) -> str:

        url = url.strip()

        try:
            parsed = urlsplit(url)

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
                    "URLs containing credentials are not supported."
                )

            if parsed.port not in (None, 443):
                raise DownloadError(
                    "Unsupported URL port."
                )

            addresses = socket.getaddrinfo(
                parsed.hostname,
                443,
                type=socket.SOCK_STREAM,
            )

            if not addresses:
                raise DownloadError(
                    "Unable to resolve recording host."
                )

            for address in addresses:

                ip = ipaddress.ip_address(
                    address[4][0]
                )

                if not ip.is_global:
                    raise DownloadError(
                        "Private network URLs are not supported."
                    )

            return url

        except DownloadError:
            raise

        except (ValueError, OSError) as exc:
            raise DownloadError(
                "Unable to validate recording URL."
            ) from exc

    def _resolve_extension(
        self,
        url: str,
        content_type: str,
    ) -> str:

        content_type = (
            content_type.split(";")[0]
            .strip()
            .lower()
        )

        if content_type in self.CONTENT_TYPES:
            return self.CONTENT_TYPES[content_type]

        extension = Path(
            urlsplit(url).path
        ).suffix.lower()

        allowed = {
            f".{item}"
            for item in self._config.video_extensions
        }

        if (
            content_type == "application/octet-stream"
            and extension in allowed
        ):
            return extension

        raise DownloadError(
            "The URL must point directly to a supported video file."
        )

    def download(
        self,
        url: str,
        directory: Path,
        on_progress: DownloadProgress | None = None,
    ) -> Path:

        url = self._validate_url(url)

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        output_path = None
        downloaded = 0

        try:

            with httpx.Client(
                timeout=httpx.Timeout(
                    60.0,
                    connect=15.0,
                ),
                follow_redirects=False,
                trust_env=False,
            ) as client:

                with client.stream(
                    "GET",
                    url,
                    headers={
                        "Accept": "video/*, application/octet-stream",
                        "Accept-Encoding": "identity",
                    },
                ) as response:

                    if response.is_redirect:
                        raise DownloadError(
                            "Redirecting URLs are not supported."
                        )

                    response.raise_for_status()

                    extension = self._resolve_extension(
                        url,
                        response.headers.get(
                            "content-type",
                            "",
                        ),
                    )

                    content_length = response.headers.get(
                        "content-length"
                    )

                    total = (
                        int(content_length)
                        if content_length
                        else None
                    )

                    if (
                        total is not None
                        and total > self._config.max_upload_bytes
                    ):
                        raise DownloadError(
                            "Recording exceeds the file size limit."
                        )

                    output_path = (
                        directory /
                        f"remote_recording{extension}"
                    )

                    if on_progress:
                        on_progress(0, total)

                    with output_path.open("wb") as file:

                        for chunk in response.iter_bytes(
                            chunk_size=1024 * 1024
                        ):

                            downloaded += len(chunk)

                            if downloaded > self._config.max_upload_bytes:
                                raise DownloadError(
                                    "Download exceeds the file size limit."
                                )

                            file.write(chunk)

                            if on_progress:
                                on_progress(
                                    downloaded,
                                    total,
                                )

                    if downloaded == 0:
                        raise DownloadError(
                            "Downloaded recording is empty."
                        )

                    if total is not None and downloaded != total:
                        raise DownloadError(
                            "Recording download is incomplete."
                        )

            return output_path

        except Exception as exc:

            if output_path is not None:
                output_path.unlink(missing_ok=True)

            if isinstance(exc, DownloadError):
                raise

            if isinstance(exc, httpx.TimeoutException):
                raise DownloadError(
                    "Recording download timed out."
                ) from exc

            if isinstance(exc, httpx.HTTPStatusError):
                raise DownloadError(
                    f"Recording server returned HTTP "
                    f"{exc.response.status_code}."
                ) from exc

            raise DownloadError(
                "Unable to download recording."
            ) from exc
