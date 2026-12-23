"""GUI orchestration over core/."""

from __future__ import annotations

import logging
from pathlib import Path

from pytubefix.exceptions import RegexMatchError

from core.errors import CancelledError, DragonError
from core.ffmpeg_ops import combine_video_audio
from core.ffmpeg_ops import convert_mp4_to_mp3 as core_convert
from core.ffmpeg_ops import download_hls as core_hls
from core.ffmpeg_ops import open_mp4_file, uptune_mp3 as core_uptune
from core.links import read_links, write_links
from core.paths import temp_links_file_gui
from core.playlist import fetch_playlist_entries as core_fetch_playlist_entries
from core.playlist import fetch_playlist_urls as core_fetch_playlist
from core.progress import JobContext
from core.youtube import download_audio as core_download_audio
from core.youtube import download_batch_videos as core_batch
from core.youtube import download_video_fast, download_video_more_res
from core.youtube import download_video_without_audio as core_silent
from core.youtube import get_available_resolutions, get_available_resolutions_fast
from core.youtube import list_audio_streams as core_list_audio

logger = logging.getLogger("dragon")

GuiError = DragonError


def _ctx() -> JobContext:
    from gui.progress_bridge import current_cancel, current_progress, emit_log

    return JobContext(progress=current_progress(), log=emit_log, cancel=current_cancel())


def prepare_runtime(output_dir: str) -> None:
    from gui.bootstrap import apply_cli_runtime_patches

    apply_cli_runtime_patches(output_dir)


def fetch_resolutions(url: str, blazing_fast: bool) -> list[str]:
    ctx = _ctx()
    if blazing_fast:
        return list(get_available_resolutions_fast(url, ctx) or [])
    return list(get_available_resolutions(url, ctx) or [])


def list_audio_streams(url: str) -> tuple[str, list[dict]]:
    return core_list_audio(url, _ctx())


def download_single_video(url: str, resolution: str, blazing_fast: bool, output_dir: str) -> dict:
    prepare_runtime(output_dir)
    ctx = _ctx()
    temp = temp_links_file_gui()
    if blazing_fast:
        title, code = download_video_fast(url, resolution, output_dir, temp, ctx)
    else:
        title, code = download_video_more_res(url, resolution, output_dir, temp, ctx)
    if code == 404:
        raise DragonError(f"No stream for {resolution}. Try another resolution or Blazing Fast.")
    path = str(Path(output_dir) / f"{title}z.mp4")
    return {"title": title, "path": path}


def download_video_without_audio(url: str, resolution: str, output_dir: str) -> dict:
    prepare_runtime(output_dir)
    return core_silent(url, resolution, output_dir, _ctx())


def download_audio_choice(url: str, stream_index: int | None, use_default: bool, output_dir: str) -> dict:
    prepare_runtime(output_dir)
    return core_download_audio(url, stream_index, use_default, output_dir, _ctx())


def download_batch_videos(urls: list[str], resolution: str, output_dir: str) -> list[dict]:
    prepare_runtime(output_dir)
    return core_batch(urls, resolution, output_dir, temp_links_file_gui(), _ctx())


def fetch_playlist_urls(playlist_url: str) -> list[str]:
    return core_fetch_playlist(playlist_url, _ctx())


def fetch_playlist_entries(playlist_url: str) -> list[dict]:
    return core_fetch_playlist_entries(playlist_url, _ctx())


def convert_mp4_to_mp3(file_path: str, output_name: str, high_quality: bool, output_dir: str) -> str:
    return core_convert(file_path, output_name, high_quality, output_dir, _ctx())


def uptune_mp3(file_path: str, output_dir: str) -> str:
    return core_uptune(file_path, output_dir, _ctx())


def download_hls(hls_url: str, file_name: str, output_dir: str) -> str:
    return core_hls(hls_url, file_name, output_dir, _ctx())


def combine_files(video_path: str, audio_path: str, output_dir: str) -> str:
    prepare_runtime(output_dir)
    if not video_path or not Path(video_path).is_file():
        raise DragonError("Select a valid video file.")
    if not audio_path or not Path(audio_path).is_file():
        raise DragonError("Select a valid audio file.")
    return combine_video_audio(video_path, audio_path, output_dir, ctx=_ctx())


def open_file(path: str) -> None:
    if Path(path).is_file():
        open_mp4_file(path)


def friendly_pytube_error(exc: BaseException, dev_mode: bool = False) -> str:
    from urllib.error import HTTPError

    from pytubefix.exceptions import AgeRestrictedError, ExtractError, VideoUnavailable

    if isinstance(exc, CancelledError):
        return "Cancelled."
    if isinstance(exc, HTTPError) and exc.code == 403:
        if dev_mode:
            return (
                f"HTTP 403 Forbidden ({exc}). YouTube blocked this request — "
                "try updating pytubefix (pip install --upgrade pytubefix) or switching client."
            )
        return "YouTube blocked this download right now. Please try again later."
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
