"""GUI orchestration over core/ (heavy backend modules imported lazily for fast startup)."""

from __future__ import annotations

import logging
from pathlib import Path

from core.errors import CancelledError, DragonError
from core.links import read_links, write_links
from core.paths import temp_links_file_gui
from core.progress import JobContext

logger = logging.getLogger("dragon")

GuiError = DragonError


def _ctx() -> JobContext:
    from gui.progress_bridge import current_cancel, current_pause, current_progress, emit_log

    return JobContext(
        progress=current_progress(),
        log=emit_log,
        cancel=current_cancel(),
        pause=current_pause(),
    )


def prepare_runtime(output_dir: str) -> None:
    from gui.bootstrap import apply_cli_runtime_patches

    apply_cli_runtime_patches(output_dir)


def fetch_resolutions(url: str, blazing_fast: bool) -> list[str]:
    from core.youtube import get_available_resolutions, get_available_resolutions_fast

    ctx = _ctx()
    if blazing_fast:
        return list(get_available_resolutions_fast(url, ctx) or [])
    return list(get_available_resolutions(url, ctx) or [])


def fetch_thumbnail_bytes(thumbnail_url: str, timeout: float = 8.0) -> bytes:
    """Download thumbnail bytes safely; returns b'' on any failure."""
    url = (thumbnail_url or "").strip()
    if not url:
        return b""
    try:
        from urllib.request import Request, urlopen

        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception as exc:
        logger.debug("Thumbnail download failed for %s: %s", url, exc)
        return b""


def fetch_resolutions_with_preview(url: str, blazing_fast: bool) -> dict:
    """Fetch available resolutions plus video title and thumbnail bytes in one job."""
    from core.youtube import fetch_video_metadata

    ctx = _ctx()
    resolutions = fetch_resolutions(url, blazing_fast)
    ctx.check()
    meta = {"title": "", "thumbnail_url": "", "author": "", "length_seconds": 0}
    try:
        meta = fetch_video_metadata(url, ctx)
    except CancelledError:
        raise
    except Exception as exc:
        logger.debug("Metadata preview skipped for %s: %s", url, exc)
    thumb_bytes = b""
    if meta.get("thumbnail_url"):
        ctx.check()
        thumb_bytes = fetch_thumbnail_bytes(meta["thumbnail_url"])
    return {
        "resolutions": resolutions,
        "title": meta.get("title", ""),
        "thumbnail_url": meta.get("thumbnail_url", ""),
        "thumbnail_bytes": thumb_bytes,
        "author": meta.get("author", ""),
        "length_seconds": meta.get("length_seconds", 0),
    }


def list_audio_streams_with_preview(url: str) -> dict:
    """Fetch audio stream options plus video title and thumbnail bytes in one job."""
    from core.youtube import fetch_video_metadata

    ctx = _ctx()
    title, items = list_audio_streams(url)
    ctx.check()
    thumb_bytes = b""
    author = ""
    length_seconds = 0
    try:
        meta = fetch_video_metadata(url, ctx)
        if meta.get("thumbnail_url"):
            ctx.check()
            thumb_bytes = fetch_thumbnail_bytes(meta["thumbnail_url"])
        if not title and meta.get("title"):
            title = meta["title"]
        author = meta.get("author", "")
        length_seconds = meta.get("length_seconds", 0)
    except CancelledError:
        raise
    except Exception as exc:
        logger.debug("Audio thumbnail skipped for %s: %s", url, exc)
    return {
        "title": title,
        "items": items,
        "thumbnail_bytes": thumb_bytes,
        "author": author,
        "length_seconds": length_seconds,
    }


def list_audio_streams(url: str) -> tuple[str, list[dict]]:
    from core.youtube import list_audio_streams as core_list_audio

    return core_list_audio(url, _ctx())


def download_single_video(
    url: str,
    resolution: str,
    blazing_fast: bool,
    output_dir: str,
    compatible_names: bool = False,
) -> dict:
    from core.youtube import download_video_fast, download_video_more_res

    prepare_runtime(output_dir)
    ctx = _ctx()
    temp = temp_links_file_gui()
    primary = download_video_fast if blazing_fast else download_video_more_res
    fallback = download_video_more_res if blazing_fast else download_video_fast
    primary_name = "Blazing Fast" if blazing_fast else "High Quality (WebM)"
    fallback_name = "High Quality (WebM)" if blazing_fast else "Blazing Fast"

    primary_error: Exception | None = None
    try:
        title, code = primary(url, resolution, output_dir, temp, ctx, compatible_names=compatible_names)
        if code != 404 and title and title != "No title":
            return {"title": title, "path": str(Path(output_dir) / f"{title}z.mp4")}
    except CancelledError:
        raise
    except Exception as exc:
        ctx.check()
        primary_error = exc
        # Both modes already check exact resolution in MP4 and WebM across all clients.
        # Don't waste 20+ seconds repeating the full client loop if every client failed.
        if isinstance(exc, DragonError):
            raise
        ctx.emit(f"{primary_name} failed ({exc.__class__.__name__}). Trying {fallback_name}...")

    ctx.check()
    ctx.emit(f"Falling back to {fallback_name}...")
    title, code = fallback(url, resolution, output_dir, temp, ctx, compatible_names=compatible_names)
    if code == 404 or not title or title == "No title":
        if primary_error is not None:
            raise DragonError(f"Could not download {resolution}. {primary_error}") from primary_error
        raise DragonError(f"No stream for {resolution}. Try another resolution.")
    ctx.emit(f"Downloaded using {fallback_name}.")
    return {"title": title, "path": str(Path(output_dir) / f"{title}z.mp4")}


def download_video_without_audio(url: str, resolution: str, output_dir: str) -> dict:
    from core.youtube import download_video_without_audio as core_silent

    prepare_runtime(output_dir)
    return core_silent(url, resolution, output_dir, _ctx())


def download_audio_choice(
    url: str,
    stream_index: int | None,
    use_default: bool,
    output_dir: str,
    target_kbps: int | None = None,
    convert_to_mp3: bool = True,
    compatible_names: bool = False,
) -> dict:
    from core.youtube import download_audio as core_download_audio

    prepare_runtime(output_dir)
    return core_download_audio(
        url,
        stream_index,
        use_default,
        output_dir,
        _ctx(),
        target_kbps=target_kbps,
        convert_to_mp3=convert_to_mp3,
        compatible_names=compatible_names,
    )


def download_batch_videos(
    urls: list[str],
    resolution: str,
    output_dir: str,
    compatible_names: bool = False,
) -> list[dict]:
    from core.youtube import download_batch_videos as core_batch

    prepare_runtime(output_dir)
    return core_batch(
        urls,
        resolution,
        output_dir,
        temp_links_file_gui(),
        _ctx(),
        compatible_names=compatible_names,
    )


def fetch_playlist_urls(playlist_url: str) -> list[str]:
    from core.playlist import fetch_playlist_urls as core_fetch_playlist

    return core_fetch_playlist(playlist_url, _ctx())


def fetch_playlist_entries(playlist_url: str) -> list[dict]:
    from core.playlist import fetch_playlist_entries as core_fetch_playlist_entries

    return core_fetch_playlist_entries(playlist_url, _ctx())


def convert_mp4_to_mp3(file_path: str, output_name: str, high_quality: bool, output_dir: str) -> str:
    from core.ffmpeg_ops import convert_mp4_to_mp3 as core_convert

    return core_convert(file_path, output_name, high_quality, output_dir, _ctx())


def uptune_mp3(file_path: str, output_dir: str) -> str:
    from core.ffmpeg_ops import uptune_mp3 as core_uptune

    return core_uptune(file_path, output_dir, _ctx())


def download_hls(hls_url: str, file_name: str, output_dir: str) -> str:
    from core.ffmpeg_ops import download_hls as core_hls

    return core_hls(hls_url, file_name, output_dir, _ctx())


def combine_files(video_path: str, audio_path: str, output_dir: str) -> str:
    from core.ffmpeg_ops import combine_video_audio

    prepare_runtime(output_dir)
    if not video_path or not Path(video_path).is_file():
        raise DragonError("Select a valid video file.")
    if not audio_path or not Path(audio_path).is_file():
        raise DragonError("Select a valid audio file.")
    return combine_video_audio(video_path, audio_path, output_dir, ctx=_ctx())


def open_file(path: str) -> None:
    if Path(path).is_file():
        from core.ffmpeg_ops import open_mp4_file

        open_mp4_file(path)


def friendly_pytube_error(exc: BaseException, dev_mode: bool = False) -> str:
    from urllib.error import HTTPError, URLError

    from pytubefix.exceptions import AgeRestrictedError, ExtractError, RegexMatchError, VideoUnavailable

    if isinstance(exc, CancelledError):
        return "Cancelled."
    if isinstance(exc, HTTPError) and exc.code == 403:
        if dev_mode:
            return (
                f"HTTP 403 Forbidden ({exc}). YouTube blocked this request — "
                "try updating pytubefix (pip install --upgrade pytubefix) or switching client."
            )
        return "YouTube blocked this download right now. Please try again later."
    if isinstance(exc, (TimeoutError, URLError)):
        if dev_mode:
            return f"{exc.__class__.__name__}: {exc}"
        return "Connection lost or timed out. Check your internet connection and try again."
    if isinstance(exc, AgeRestrictedError):
        return "This video is age-restricted and cannot be downloaded."
    if isinstance(exc, ExtractError):
        if dev_mode:
            return f"ExtractError: {exc} (check network connection or update pytubefix)."
        return "Could not extract video data. Please check your internet connection and try again."
    if isinstance(exc, VideoUnavailable):
        return "This video is not available. It may have been removed or made private."
    if isinstance(exc, RegexMatchError):
        return "Invalid YouTube URL."
    if isinstance(exc, DragonError):
        return str(exc)
    logger.exception("Operation failed")
    if dev_mode:
        return f"{exc.__class__.__name__}: {exc}"
    return "Something went wrong. Please try again or check the log file."
