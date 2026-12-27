from __future__ import annotations

import logging
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError

from pytubefix import YouTube
from pytubefix.exceptions import (
    BotDetection,
    ExtractError,
    InnerTubeResponseError,
    InterpretationError,
    PoTokenRequired,
    RegexMatchError,
    SABRError,
)

from core.errors import CancelledError, DragonError
from core.ffmpeg_ops import _run_ffmpeg, combine_video_audio, delete_files_with_name
from core.links import append_temp_link
from core.paths import default_output_dir, get_ffmpeg_path, temp_links_file_cli
from core.progress import JobContext, pytube_progress
from core.text import normalize_resolution, sanitize_title

logger = logging.getLogger("dragon")

VALID_WEB_RES = {
    "1080p",
    "720p",
    "480p",
    "360p",
    "240p",
    "144p",
    "1440p",
    "2160p",
    "4320p",
}

_DOWNLOAD_CLIENTS: tuple[str | None, ...] = (
    None,
    "ANDROID_VR",
    "IOS",
    "TV_SIMPLY",
    "TV",
    "MWEB",
    "WEB",
)

_RETRYABLE_CLIENT_ERRORS = (
    BotDetection,
    ExtractError,
    InnerTubeResponseError,
    InterpretationError,
    PoTokenRequired,
    SABRError,
)


def _is_http_403(exc: BaseException) -> bool:
    if isinstance(exc, HTTPError) and exc.code == 403:
        return True
    text = str(exc).lower()
    return "http error 403" in text or "403: forbidden" in text


def _is_retryable_client_error(exc: BaseException) -> bool:
    if _is_http_403(exc) or isinstance(exc, _RETRYABLE_CLIENT_ERRORS):
        return True
    text = str(exc).lower()
    if isinstance(exc, ValueError) and ("sabr" in text or "potoken" in text or "po token" in text):
        return True
    if isinstance(exc, FileNotFoundError) and ("botguard" in text or "node" in text or "potoken" in text):
        return True
    return False


def _make_youtube(video_url: str, ctx: JobContext, client: str | None = None) -> YouTube:
    if client:
        return YouTube(video_url, client=client, on_progress_callback=pytube_progress(ctx))
    return YouTube(video_url, on_progress_callback=pytube_progress(ctx))


def _raise_client_error(last_err: BaseException) -> None:
    if _is_http_403(last_err):
        raise DragonError(
            "YouTube blocked this download (HTTP 403 Forbidden) across available clients. "
            "Try updating pytubefix (pip install --upgrade pytubefix) or try again later."
        ) from last_err
    raise DragonError(
        f"Could not extract video data across available clients ({last_err.__class__.__name__}: {last_err}). "
        "Try updating pytubefix (pip install --upgrade pytubefix) or check your network connection."
    ) from last_err


def get_available_resolutions_fast(video_url: str, ctx: JobContext | None = None) -> list[str]:
    ctx = ctx or JobContext()
    ctx.check()
    yt = YouTube(video_url, on_progress_callback=pytube_progress(ctx))
    ctx.check()
    streams = yt.streams.filter(adaptive=True).filter(mime_type="video/mp4")
    resolutions: list[str] = []
    for stream in streams:
        resolution = stream.resolution
        if resolution and resolution not in resolutions:
            resolutions.append(resolution)
    return resolutions


def fetch_video_metadata(video_url: str, ctx: JobContext | None = None) -> dict:
    """Return {'title', 'thumbnail_url', 'author', 'length_seconds'} safely."""
    ctx = ctx or JobContext()
    ctx.check()
    yt = YouTube(video_url, on_progress_callback=pytube_progress(ctx))
    ctx.check()
    title = ""
    thumb_url = ""
    author = ""
    length_seconds = 0
    try:
        title = str(yt.title or "").strip()
    except Exception:
        title = ""
    try:
        thumb_url = str(yt.thumbnail_url or "").strip()
    except Exception:
        thumb_url = ""
    try:
        author = str(yt.author or "").strip()
    except Exception:
        author = ""
    try:
        length_seconds = int(yt.length or 0)
    except Exception:
        length_seconds = 0
    return {
        "title": title,
        "thumbnail_url": thumb_url,
        "author": author,
        "length_seconds": length_seconds,
    }


def get_available_resolutions(video_url: str, ctx: JobContext | None = None) -> list[str]:
    ctx = ctx or JobContext()
    ctx.check()
    try:
        yt = YouTube(video_url, on_progress_callback=pytube_progress(ctx))
        ctx.check()
        streams = yt.streams.filter(adaptive=True).filter(mime_type="video/webm")
        resolutions: list[str] = []
        for stream in streams:
            resolution = stream.resolution
            if resolution and resolution not in resolutions:
                resolutions.append(resolution)
        return resolutions
    except RegexMatchError as exc:
        raise DragonError("Invalid Url") from exc


def list_audio_streams(url: str, ctx: JobContext | None = None) -> tuple[str, list[dict]]:
    ctx = ctx or JobContext()
    ctx.check()
    yt = YouTube(url, on_progress_callback=pytube_progress(ctx))
    ctx.check()
    streams = yt.streams.filter(only_audio=True).order_by("abr").desc()
    title = sanitize_title(yt.title)
    items = []
    for idx, stream in enumerate(streams, start=1):
        items.append(
            {
                "index": idx,
                "abr": stream.abr,
                "mime": stream.mime_type,
                "codec": stream.audio_codec,
                "itag": stream.itag,
            }
        )
    return title, items


def _save_audio(stream_audio, output_path: str, yt_title: str, ctx: JobContext) -> str:
    import os

    import ffmpeg

    ctx.check()
    source_ext = stream_audio.mime_type.split("/")[-1]
    temp_file = os.path.join(output_path, f"{yt_title}_temp.{source_ext}")
    final_file = os.path.join(output_path, f"{yt_title}.mp3")
    try:
        stream_audio.download(output_path=output_path, filename=os.path.basename(temp_file))
        ctx.check()
        ctx.emit(f"Converting {yt_title} to MP3 (192 kbps)…")
        stream = (
            ffmpeg.input(temp_file)
            .output(final_file, format="mp3", audio_bitrate="192k")
            .overwrite_output()
        )
        _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=final_file)
        if os.path.exists(temp_file):
            os.remove(temp_file)
    except CancelledError:
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                logger.warning("Skipping delete for temp file %s", temp_file)
        raise
    except Exception as exc:
        raise DragonError(f"Failed to convert to mp3: {exc}") from exc
    return final_file


def download_audio(
    url: str,
    stream_index: int | None = None,
    use_default: bool = False,
    output_dir: str | None = None,
    ctx: JobContext | None = None,
) -> dict:
    ctx = ctx or JobContext()
    ctx.check()
    out = output_dir or str(default_output_dir())
    last_403: BaseException | None = None
    for attempt, client in enumerate(_DOWNLOAD_CLIENTS):
        ctx.check()
        try:
            yt = _make_youtube(url, ctx, client)
            ctx.check()
            audio_streams = yt.streams.filter(only_audio=True).order_by("abr").desc()
            ctx.check()
            title = sanitize_title(yt.title)
            selected = None
            if use_default:
                for stream in audio_streams:
                    if stream.abr == "128kbps" and "mp4a.40.2" in (stream.audio_codec or ""):
                        selected = stream
                        break
                if selected is None:
                    raise DragonError("No suitable default stream found (128kbps AAC). Aborting.")
            else:
                if stream_index is None or stream_index < 1 or stream_index > len(audio_streams):
                    raise DragonError("Select a valid audio quality.")
                selected = audio_streams[stream_index - 1]
            ctx.check()
            ctx.emit(f"Downloading {title} ({selected.abr})...")
            path = _save_audio(selected, out, title, ctx)
            ctx.emit(f"Audio download complete: {path}")
            return {"title": title, "path": path, "abr": selected.abr}
        except CancelledError:
            raise
        except Exception as exc:
            if not _is_retryable_client_error(exc):
                raise
            ctx.check()
            last_403 = exc
            if attempt + 1 < len(_DOWNLOAD_CLIENTS):
                next_client = _DOWNLOAD_CLIENTS[attempt + 1] or "default"
                ctx.emit(
                    f"Client {client or 'default'} failed ({exc.__class__.__name__}). "
                    f"Retrying with {next_client}..."
                )
                continue
    if last_403 is not None:
        _raise_client_error(last_403)
    raise DragonError("Audio download failed.")


def _res_value(res: str | None) -> int:
    text = (res or "").lower().rstrip("p")
    return int(text) if text.isdigit() else 0


def _pick_best_video_stream(yt: YouTube, requested_res: str):
    """Return (video_stream, audio_stream_or_None, description) with graceful fallbacks."""
    req_val = _res_value(requested_res)
    # 1. Exact fast path: adaptive MP4 + adaptive audio/mp4
    video_stream = yt.streams.filter(
        adaptive=True, mime_type="video/mp4", resolution=requested_res
    ).first()
    audio_stream = yt.streams.filter(adaptive=True, mime_type="audio/mp4").first()
    if video_stream and audio_stream:
        return video_stream, audio_stream, ""

    # 2. Fallback audio: any audio-only stream (highest abr)
    if not audio_stream:
        audio_stream = yt.streams.filter(only_audio=True).order_by("abr").desc().first()

    # 3. Fallback video: strictly prefer highest resolution <= requested (e.g. 1080p -> 720p -> 480p),
    #    checking both video/mp4 and video/webm at each resolution (preferring mp4 on ties).
    if audio_stream:
        scored: list[tuple[int, int, str, object]] = []
        for mime_rank, mime in ((1, "video/mp4"), (0, "video/webm")):
            for s in yt.streams.filter(adaptive=True, mime_type=mime):
                val = _res_value(getattr(s, "resolution", None))
                if val > 0:
                    scored.append((val, mime_rank, mime, s))
        if scored:
            below_or_eq = [item for item in scored if item[0] <= req_val] if req_val else []
            pool = below_or_eq if below_or_eq else scored
            # Maximize resolution first, then prefer video/mp4 over video/webm
            chosen_val, _, chosen_mime, chosen = max(pool, key=lambda x: (x[0], x[1]))
            return chosen, audio_stream, f"{chosen_val}p ({chosen_mime})"

    # 4. Last resort: progressive MP4 (video + audio combined, no mux needed)
    prog = yt.streams.filter(progressive=True, file_extension="mp4").order_by("resolution").desc().first()
    if prog:
        return prog, None, f"{getattr(prog, 'resolution', 'progressive')} progressive MP4"

    return None, None, ""


def download_video_fast(
    video_url: str,
    resolution: str,
    output_dir: str | None = None,
    temp_links_path: Path | None = None,
    ctx: JobContext | None = None,
    _retry_count: int = 0,
) -> tuple[str, int]:
    ctx = ctx or JobContext()
    ctx.check()
    out = output_dir or str(default_output_dir())
    temp_path = temp_links_path or temp_links_file_cli()
    last_403: BaseException | None = None
    for attempt, client in enumerate(_DOWNLOAD_CLIENTS):
        ctx.check()
        try:
            yt = _make_youtube(video_url, ctx, client)
            ctx.check()
            video_stream, audio_stream, fallback_desc = _pick_best_video_stream(yt, resolution)
            if not video_stream:
                ctx.check()
                ctx.emit(f"No suitable video or audio stream found for resolution {resolution}.")
                return "No title", 404
            if fallback_desc:
                ctx.emit(f"Requested {resolution} unavailable — using {fallback_desc}.")
            title = sanitize_title(video_stream.title)
            total_bytes = (getattr(video_stream, "filesize", 0) or 0) + (
                getattr(audio_stream, "filesize", 0) or 0 if audio_stream else 0
            )
            total_mb = total_bytes / (1024 * 1024)
            ctx.check()
            ctx.emit(f"Downloading {title} {total_mb:.2f} MB....")
            if audio_stream is None:
                # Progressive stream: already contains audio, save directly as {title}z.mp4
                video_stream.download(output_path=out, filename=f"{title}z.mp4")
                ctx.check()
            else:
                video_file = str(Path(out) / f"{title}.mp4")
                audio_file = str(Path(out) / f"{title}.mp3")
                video_stream.download(output_path=out, filename=f"{title}.mp4")
                ctx.check()
                audio_stream.download(output_path=out, filename=f"{title}.mp3")
                ctx.check()
                ctx.emit(f"Merging {title}…")
                combine_video_audio(video_file, audio_file, out, ctx=ctx)
                delete_files_with_name(out, title)
            append_temp_link(Path(temp_path), title, video_url)
            ctx.emit("Download completed successfully!")
            return title, 0
        except CancelledError:
            raise
        except IncompleteRead:
            ctx.check()
            if _retry_count < 2:
                ctx.emit("Incomplete Download. Retrying download...")
                return download_video_fast(
                    video_url, resolution, out, temp_path, ctx, _retry_count=_retry_count + 1
                )
            ctx.emit(f"Try downloading Url:{video_url} using option 1...")
            return "No title", 404
        except Exception as exc:
            if not _is_retryable_client_error(exc):
                raise
            ctx.check()
            last_403 = exc
            if attempt + 1 < len(_DOWNLOAD_CLIENTS):
                next_client = _DOWNLOAD_CLIENTS[attempt + 1] or "default"
                ctx.emit(
                    f"Client {client or 'default'} failed ({exc.__class__.__name__}). "
                    f"Retrying with {next_client}..."
                )
                continue
    if last_403 is not None:
        _raise_client_error(last_403)
    return "No title", 404


def download_video_more_res(
    video_url: str,
    resolution: str,
    output_dir: str | None = None,
    temp_links_path: Path | None = None,
    ctx: JobContext | None = None,
    _retry_count: int = 0,
) -> tuple[str, int]:
    ctx = ctx or JobContext()
    ctx.check()
    if resolution not in VALID_WEB_RES:
        raise DragonError("Invalid resolution.")
    out = output_dir or str(default_output_dir())
    temp_path = temp_links_path or temp_links_file_cli()
    title = "No title"
    last_403: BaseException | None = None
    for attempt, client in enumerate(_DOWNLOAD_CLIENTS):
        ctx.check()
        try:
            yt = _make_youtube(video_url, ctx, client)
            ctx.check()
            stream = yt.streams.filter(
                adaptive=True, mime_type="video/webm", resolution=resolution
            )
            if not stream:
                ctx.check()
                ctx.emit("No video found for the selected resolution.")
                return "No title", 404
            video = stream.first()
            audio_stream = yt.streams.filter(only_audio=True).order_by("abr").desc().first()
            title = sanitize_title(yt.title)
            filesize_mb = video.filesize / (1024 * 1024)
            ctx.check()
            ctx.emit(f"Downloading {title} in {resolution} resolution {filesize_mb:.2f} MB...")
            video.download(output_path=out, filename=f"{title}.mp4")
            ctx.check()
            audio_stream.download(output_path=out, filename=f"{title}.mp3")
            ctx.check()
            ctx.emit(f"Merging {title}…")
            combine_video_audio(str(Path(out) / f"{title}.mp4"), str(Path(out) / f"{title}.mp3"), out, ctx=ctx)
            delete_files_with_name(out, title)
            append_temp_link(Path(temp_path), title, video_url)
            ctx.emit("Video downloaded successfully!")
            return title, 0
        except CancelledError:
            raise
        except IncompleteRead:
            ctx.check()
            if _retry_count < 3:
                ctx.emit("Incomplete Download. Retrying download...")
                return download_video_fast(
                    video_url, resolution, out, temp_path, ctx, _retry_count=_retry_count + 1
                )
            ctx.emit(f"Try downloading {title} Url:{video_url} using option 1...")
            return title, 404
        except (UnicodeEncodeError, UnicodeDecodeError):
            return title, 0
        except RegexMatchError as exc:
            if attempt == 0 and last_403 is None and "v=" not in video_url and "youtu.be/" not in video_url:
                raise DragonError("Invalid Url") from exc
            ctx.check()
            last_403 = exc
            if attempt + 1 < len(_DOWNLOAD_CLIENTS):
                next_client = _DOWNLOAD_CLIENTS[attempt + 1] or "default"
                ctx.emit(
                    f"Client {client or 'default'} failed (RegexMatchError). "
                    f"Retrying with {next_client}..."
                )
                continue
        except Exception as exc:
            if not _is_retryable_client_error(exc):
                raise
            ctx.check()
            last_403 = exc
            if attempt + 1 < len(_DOWNLOAD_CLIENTS):
                next_client = _DOWNLOAD_CLIENTS[attempt + 1] or "default"
                ctx.emit(
                    f"Client {client or 'default'} failed ({exc.__class__.__name__}). "
                    f"Retrying with {next_client}..."
                )
                continue
    if last_403 is not None:
        _raise_client_error(last_403)
    return title, 404


def download_video_without_audio(
    url: str, resolution: str, output_dir: str | None = None, ctx: JobContext | None = None
) -> dict:
    ctx = ctx or JobContext()
    ctx.check()
    out = output_dir or str(default_output_dir())
    yt = YouTube(url, on_progress_callback=pytube_progress(ctx))
    ctx.check()
    stream = yt.streams.filter(adaptive=True, mime_type="video/webm", resolution=resolution)
    if not stream:
        raise DragonError("No video found for the selected resolution.")
    video = stream.first()
    title = sanitize_title(yt.title)
    filesize_mb = video.filesize / (1024 * 1024)
    ctx.check()
    ctx.emit(f"Downloading {title} in {resolution} resolution {filesize_mb:.2f} MB...")
    video.download(output_path=out, filename=f"{title}.mp4")
    ctx.check()
    path = str(Path(out) / f"{title}.mp4")
    ctx.emit("Download successful")
    return {"title": title, "path": path}


def download_batch_videos(
    urls: list[str],
    resolution: str = "720p",
    output_dir: str | None = None,
    temp_links_path: Path | None = None,
    ctx: JobContext | None = None,
) -> list[dict]:
    ctx = ctx or JobContext()
    ctx.check()
    if not urls:
        raise DragonError("Please add links using option 5.")
    out = output_dir or str(default_output_dir())
    default_res = normalize_resolution(resolution, "720p")
    ctx.emit(f"Number of videos at {default_res} to be downloaded: {len(urls)}")
    results: list[dict] = []
    failed: list[str] = []
    for index, url in enumerate(urls, start=1):
        ctx.check()
        ctx.emit(f"Downloading {index}/{len(urls)}")
        title, code = None, 0
        try:
            title, code = download_video_fast(url, default_res, out, temp_links_path, ctx)
            if code == 404 and default_res != "720p":
                ctx.check()
                ctx.emit("Trying to download in 720p")
                title, code = download_video_fast(url, "720p", out, temp_links_path, ctx)
        except CancelledError:
            raise
        except Exception as fast_exc:
            ctx.check()
            ctx.emit(f"Blazing Fast failed ({fast_exc.__class__.__name__}). Trying High Quality (WebM)...")
            title, code = "No title", 404

        if not title or code == 404 or title == "No title":
            ctx.check()
            try:
                fallback_res = default_res if default_res in VALID_WEB_RES else "720p"
                ctx.emit(f"Trying High Quality (WebM) at {fallback_res}...")
                title, code = download_video_more_res(url, fallback_res, out, temp_links_path, ctx)
                if code == 404 and fallback_res != "720p":
                    ctx.check()
                    ctx.emit("Trying High Quality (WebM) at 720p...")
                    title, code = download_video_more_res(url, "720p", out, temp_links_path, ctx)
            except CancelledError:
                raise
            except Exception as webm_exc:
                ctx.check()
                failed.append(url)
                ctx.emit(f"Skipped {index}/{len(urls)} ({webm_exc.__class__.__name__}: {webm_exc})")
                continue

        if title and code != 404 and title != "No title":
            results.append({"title": title, "path": str(Path(out) / f"{title}z.mp4"), "url": url})
        else:
            failed.append(url)
            ctx.emit(f"Skipped {index}/{len(urls)} (no suitable stream found).")
        ctx.check()
    if failed:
        ctx.emit(f"Summary: {len(results)} downloaded, {len(failed)} skipped/failed.")
    return results
