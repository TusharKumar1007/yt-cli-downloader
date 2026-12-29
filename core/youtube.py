from __future__ import annotations

import logging
import time
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError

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
from core.text import compatible_filename, normalize_resolution, sanitize_title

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
)

_CLIENT_PASSES = 2
_CLIENT_RETRY_DELAY = 1.0

_UNSET = object()
_last_working_client: object = _UNSET


def _ordered_clients() -> list[str | None]:
    """Try the last client that worked in this session first to avoid slow retries."""
    clients = list(_DOWNLOAD_CLIENTS)
    if _last_working_client is not _UNSET and _last_working_client in clients:
        preferred = _last_working_client  # type: ignore[assignment]
        return [preferred] + [c for c in clients if c != preferred]
    return clients


def _remember_working_client(client: str | None) -> None:
    global _last_working_client
    _last_working_client = client


def _retry_wait(ctx: JobContext, seconds: float = _CLIENT_RETRY_DELAY) -> None:
    """Sleep briefly between retry passes while waking immediately on cancel."""
    ctx.check()
    if ctx.cancel is not None:
        if ctx.cancel.wait(seconds):
            raise CancelledError("Cancelled")
    else:
        time.sleep(seconds)
    ctx.check()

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


def _is_network_drop(exc: BaseException) -> bool:
    if isinstance(exc, HTTPError):
        return False
    if isinstance(exc, (TimeoutError, ConnectionError, URLError)):
        return True
    text = str(exc).lower()
    return any(
        token in text
        for token in (
            "getaddrinfo failed",
            "timed out",
            "connection reset",
            "connection aborted",
            "network is unreachable",
            "name or service not known",
        )
    )


def _pause_on_network_drop(ctx: JobContext, url: str) -> bool:
    """Pause the job when internet drops so the user can reconnect and resume safely."""
    if ctx.pause is None:
        return False
    ctx.check()
    ctx.pause.clear()
    logger.info("Auto-pausing download due to network drop: %s", url)
    ctx.emit("Paused — connection lost. Reconnect to the internet and click Resume to retry.")
    ctx.check()
    ctx.emit("Resumed — retrying download…")
    return True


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
    client = _ordered_clients()[0]
    yt = _make_youtube(video_url, ctx, client)
    ctx.check()
    streams = yt.streams.filter(adaptive=True).filter(mime_type="video/mp4")
    resolutions: list[str] = []
    for stream in streams:
        resolution = stream.resolution
        if resolution and resolution not in resolutions:
            resolutions.append(resolution)
    if resolutions:
        _remember_working_client(client)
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
        client = _ordered_clients()[0]
        yt = _make_youtube(video_url, ctx, client)
        ctx.check()
        streams = yt.streams.filter(adaptive=True).filter(mime_type="video/webm")
        resolutions: list[str] = []
        for stream in streams:
            resolution = stream.resolution
            if resolution and resolution not in resolutions:
                resolutions.append(resolution)
        if resolutions:
            _remember_working_client(client)
        return resolutions
    except RegexMatchError as exc:
        raise DragonError("Invalid Url") from exc


def _filter_original_audio_streams(streams):
    """Prefer the video's original/default audio track over YouTube auto-dubbed tracks."""
    items = list(streams or [])
    if not items:
        return []
    defaults = [s for s in items if getattr(s, "is_default_audio_track", False) is True]
    if defaults:
        return defaults
    originals = [
        s
        for s in items
        if "original" in str(getattr(s, "audio_track_name", "") or "").lower()
    ]
    if originals:
        return originals
    return items


def _pick_default_audio_from_query(query):
    """Pick the highest-bitrate original/default audio stream from a StreamQuery."""
    if not query:
        return None
    try:
        items = list(query)
    except TypeError:
        items = []
    if items:
        pool = _filter_original_audio_streams(items)
        non_sabr = [s for s in pool if not _is_sabr_stream(s)]
        candidates = non_sabr if non_sabr else pool
        return max(candidates, key=lambda s: _parse_abr(getattr(s, "abr", None)))
    return query.first()


def list_audio_streams(url: str, ctx: JobContext | None = None) -> tuple[str, list[dict]]:
    ctx = ctx or JobContext()
    ctx.check()
    yt = YouTube(url, on_progress_callback=pytube_progress(ctx))
    ctx.check()
    raw_streams = list(yt.streams.filter(only_audio=True).order_by("abr").desc())
    # Show original/default tracks first (avoiding alphabetical auto-dubbed tracks like Arabic at index 1)
    original_streams = _filter_original_audio_streams(raw_streams)
    other_streams = [s for s in raw_streams if s not in original_streams]
    streams = original_streams + other_streams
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
                "track": getattr(stream, "audio_track_name", None) or "",
                "is_default": bool(getattr(stream, "is_default_audio_track", False)),
            }
        )
    return title, items


def _parse_abr(abr: str | None) -> int:
    text = (abr or "").lower().strip()
    if text.endswith("kbps"):
        text = text[:-4].strip()
    elif text.endswith("k"):
        text = text[:-1].strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else 0


def _is_sabr_stream(stream) -> bool:
    return bool(getattr(stream, "is_sabr", False))


def _pick_audio_stream(
    audio_streams,
    target_kbps: int | None = None,
    prefer_aac: bool = False,
    exclude_itags: set[int] | None = None,
):
    """Pick the best audio stream without failing when an exact bitrate is missing.

    Prefers non-SABR streams (avoiding Invalid SABR refresh errors on IOS/throttled clients).
    Order:
    - prefer_aac: exact 128kbps mp4a.40.2 first, otherwise fall back to closest <= 128 / > 128.
    - target_kbps is None: highest bitrate stream available.
    - target_kbps given: exact match -> closest lower bitrate -> closest higher bitrate.
    """
    streams = list(audio_streams or [])
    if exclude_itags:
        streams = [s for s in streams if getattr(s, "itag", None) not in exclude_itags]
    if not streams:
        return None
    streams = _filter_original_audio_streams(streams)
    non_sabr = [s for s in streams if not _is_sabr_stream(s)]
    pool = non_sabr if non_sabr else streams
    if prefer_aac:
        for stream in pool:
            if stream.abr == "128kbps" and "mp4a.40.2" in (stream.audio_codec or ""):
                return stream
        return _pick_audio_stream(pool, target_kbps=128, prefer_aac=False)

    if target_kbps is None:
        return max(pool, key=lambda s: _parse_abr(getattr(s, "abr", None)))

    scored = [(_parse_abr(getattr(s, "abr", None)), s) for s in pool]
    exact = [s for val, s in scored if val == target_kbps]
    if exact:
        return exact[0]
    lower = [(val, s) for val, s in scored if 0 < val < target_kbps]
    if lower:
        return max(lower, key=lambda pair: pair[0])[1]
    higher = [(val, s) for val, s in scored if val > target_kbps]
    if higher:
        return min(higher, key=lambda pair: pair[0])[1]
    return pool[0]


def _cleanup_file(path: str) -> None:
    import os

    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            logger.warning("Skipping delete for temp file %s", path)


def _save_audio(
    stream_audio,
    output_path: str,
    yt_title: str,
    ctx: JobContext,
    convert_to_mp3: bool = True,
    mp3_bitrate_kbps: int = 192,
) -> str:
    import os

    import ffmpeg

    ctx.check()
    source_ext = (stream_audio.mime_type or "audio/mp4").split("/")[-1].lower()
    direct_ext = "m4a" if source_ext == "mp4" else source_ext

    if not convert_to_mp3:
        direct_file = os.path.join(output_path, f"{yt_title}.{direct_ext}")
        try:
            stream_audio.download(output_path=output_path, filename=os.path.basename(direct_file))
            ctx.check()
            return direct_file
        except Exception:
            _cleanup_file(direct_file)
            raise

    temp_file = os.path.join(output_path, f"{yt_title}_temp.{source_ext}")
    final_file = os.path.join(output_path, f"{yt_title}.mp3")
    bitrate = f"{max(48, min(320, int(mp3_bitrate_kbps or 192)))}k"

    # Step 1: Download audio stream (let network/403/SABR errors propagate cleanly for retry/auto-pause)
    try:
        stream_audio.download(output_path=output_path, filename=os.path.basename(temp_file))
        ctx.check()
    except Exception:
        _cleanup_file(temp_file)
        raise

    # Step 2: Convert downloaded audio stream to USB-speaker-compatible MP3
    try:
        ctx.emit(f"Converting {yt_title} to USB-compatible MP3 ({bitrate})…")
        stream = (
            ffmpeg.input(temp_file)
            .output(
                final_file,
                format="mp3",
                acodec="libmp3lame",
                audio_bitrate=bitrate,
                ar=44100,
                ac=2,
                id3v2_version=3,
            )
            .overwrite_output()
        )
        _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=final_file)
        _cleanup_file(temp_file)
    except CancelledError:
        _cleanup_file(temp_file)
        raise
    except Exception as exc:
        _cleanup_file(temp_file)
        raise DragonError(f"Failed to convert to mp3: {exc}") from exc
    return final_file


def _format_output_title(raw_title: str, compatible_names: bool = False, fallback: str = "track") -> str:
    clean = sanitize_title(raw_title)
    if compatible_names:
        return compatible_filename(clean, fallback=fallback)
    return clean


def download_audio(
    url: str,
    stream_index: int | None = None,
    use_default: bool = False,
    output_dir: str | None = None,
    ctx: JobContext | None = None,
    target_kbps: int | None = None,
    convert_to_mp3: bool = True,
    compatible_names: bool = False,
) -> dict:
    ctx = ctx or JobContext()
    ctx.check()
    out = output_dir or str(default_output_dir())
    last_403: BaseException | None = None
    for pass_idx in range(_CLIENT_PASSES):
        if pass_idx > 0:
            ctx.emit("Transient failure — retrying quickly…")
            _retry_wait(ctx)
        clients = _ordered_clients()
        for attempt, client in enumerate(clients):
            ctx.check()
            try:
                yt = _make_youtube(url, ctx, client)
                ctx.check()
                raw_audio = list(yt.streams.filter(only_audio=True).order_by("abr").desc())
                orig_audio = _filter_original_audio_streams(raw_audio)
                audio_streams = orig_audio + [s for s in raw_audio if s not in orig_audio]
                ctx.check()
                title = _format_output_title(yt.title, compatible_names=compatible_names, fallback="audio")
                if not audio_streams:
                    raise DragonError("No audio streams available for this video.")
                if stream_index is not None and 1 <= stream_index <= len(audio_streams):
                    candidates = [audio_streams[stream_index - 1]]
                else:
                    candidates = []
                    tried_itags: set[int] = set()
                    # Try best matching stream first, then alternate non-SABR streams on this client
                    # (e.g., audio/mp4 128kbps if audio/webm 160kbps returns 403 or SABR).
                    for _ in range(min(3, len(audio_streams))):
                        cand = _pick_audio_stream(
                            audio_streams,
                            target_kbps=target_kbps,
                            prefer_aac=(use_default and not tried_itags),
                            exclude_itags=tried_itags,
                        )
                        if cand is None:
                            break
                        candidates.append(cand)
                        itag = getattr(cand, "itag", None)
                        if itag is not None:
                            tried_itags.add(itag)
                if not candidates:
                    raise DragonError("No audio streams available for this video.")
                mp3_kbps = target_kbps if (target_kbps and target_kbps >= 64) else 192
                last_stream_err: BaseException | None = None
                for cand_idx, selected in enumerate(candidates):
                    chosen_kbps = _parse_abr(getattr(selected, "abr", None))
                    if cand_idx == 0 and target_kbps is not None and chosen_kbps and chosen_kbps != target_kbps:
                        ctx.emit(
                            f"Requested {target_kbps} kbps unavailable — using {selected.abr}."
                        )
                    elif cand_idx > 0:
                        ctx.emit(
                            f"Retrying audio with alternate stream ({selected.abr}, {selected.mime_type})..."
                        )
                    size_bytes = getattr(selected, "filesize", 0) or 0
                    size_mb = size_bytes / (1024 * 1024) if size_bytes else 0.0
                    size_text = f", {size_mb:.2f} MB" if size_mb > 0 else ""
                    ctx.check()
                    ctx.emit(f"Downloading {title} ({selected.abr}{size_text})...")
                    try:
                        path = _save_audio(
                            selected,
                            out,
                            title,
                            ctx,
                            convert_to_mp3=convert_to_mp3,
                            mp3_bitrate_kbps=mp3_kbps,
                        )
                        _remember_working_client(client)
                        ctx.emit(f"Audio download complete: {path}")
                        return {"title": title, "path": path, "abr": selected.abr, "size_mb": round(size_mb, 2)}
                    except CancelledError:
                        raise
                    except Exception as stream_exc:
                        if _is_network_drop(stream_exc):
                            raise
                        if not _is_retryable_client_error(stream_exc):
                            raise
                        last_stream_err = stream_exc
                        continue
                if last_stream_err is not None:
                    raise last_stream_err
            except CancelledError:
                raise
            except Exception as exc:
                if _is_network_drop(exc) and _pause_on_network_drop(ctx, url):
                    return download_audio(
                        url,
                        stream_index,
                        use_default,
                        out,
                        ctx,
                        target_kbps=target_kbps,
                        convert_to_mp3=convert_to_mp3,
                    )
                if not _is_retryable_client_error(exc):
                    raise
                ctx.check()
                last_403 = exc
                if attempt + 1 < len(clients):
                    next_client = clients[attempt + 1] or "default"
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


def _pick_best_video_stream(yt: YouTube, requested_res: str, prefer_webm: bool = False):
    """Return (video_stream, audio_stream_or_None, description) with graceful fallbacks."""
    req_val = _res_value(requested_res)
    primary_mime = "video/webm" if prefer_webm else "video/mp4"
    secondary_mime = "video/mp4" if prefer_webm else "video/webm"
    # 1. Exact fast path: adaptive primary mime + audio
    video_stream = yt.streams.filter(
        adaptive=True, mime_type=primary_mime, resolution=requested_res
    ).first()
    if prefer_webm:
        audio_stream = _pick_default_audio_from_query(
            yt.streams.filter(only_audio=True).order_by("abr").desc()
        )
    else:
        audio_stream = _pick_default_audio_from_query(
            yt.streams.filter(adaptive=True, mime_type="audio/mp4")
        )
    if video_stream and audio_stream:
        return video_stream, audio_stream, ""

    # 2. Fallback audio: any audio-only stream (prefer original/default, highest abr)
    if not audio_stream:
        audio_stream = _pick_default_audio_from_query(
            yt.streams.filter(only_audio=True).order_by("abr").desc()
        )

    # 3. Fallback video: strictly keep the requested resolution first (trying the other container
    #    before ever stepping down), then highest resolution <= requested (e.g. 1080p -> 720p -> 480p).
    if audio_stream:
        scored: list[tuple[int, int, str, object]] = []
        for mime_rank, mime in ((1, primary_mime), (0, secondary_mime)):
            for s in yt.streams.filter(adaptive=True, mime_type=mime):
                val = _res_value(getattr(s, "resolution", None))
                if val > 0:
                    scored.append((val, mime_rank, mime, s))
        if scored:
            below_or_eq = [item for item in scored if item[0] <= req_val] if req_val else []
            pool = below_or_eq if below_or_eq else scored
            # Maximize resolution first, then prefer the requested container mime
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
    compatible_names: bool = False,
) -> tuple[str, int]:
    ctx = ctx or JobContext()
    ctx.check()
    out = output_dir or str(default_output_dir())
    temp_path = temp_links_path or temp_links_file_cli()
    last_403: BaseException | None = None
    for pass_idx in range(_CLIENT_PASSES):
        if pass_idx > 0:
            ctx.emit("Transient failure — retrying quickly…")
            _retry_wait(ctx)
        clients = _ordered_clients()
        for attempt, client in enumerate(clients):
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
                title = _format_output_title(video_stream.title, compatible_names=compatible_names, fallback="video")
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
                _remember_working_client(client)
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
                if _is_network_drop(exc) and _pause_on_network_drop(ctx, video_url):
                    return download_video_fast(
                        video_url, resolution, out, temp_path, ctx, _retry_count=0
                    )
                if not _is_retryable_client_error(exc):
                    raise
                ctx.check()
                last_403 = exc
                if attempt + 1 < len(clients):
                    next_client = clients[attempt + 1] or "default"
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
    compatible_names: bool = False,
) -> tuple[str, int]:
    ctx = ctx or JobContext()
    ctx.check()
    if resolution not in VALID_WEB_RES:
        raise DragonError("Invalid resolution.")
    out = output_dir or str(default_output_dir())
    temp_path = temp_links_path or temp_links_file_cli()
    title = "No title"
    last_403: BaseException | None = None
    for pass_idx in range(_CLIENT_PASSES):
        if pass_idx > 0:
            ctx.emit("Transient failure — retrying quickly…")
            _retry_wait(ctx)
        clients = _ordered_clients()
        for attempt, client in enumerate(clients):
            ctx.check()
            try:
                yt = _make_youtube(video_url, ctx, client)
                ctx.check()
                video, audio_stream, fallback_desc = _pick_best_video_stream(
                    yt, resolution, prefer_webm=True
                )
                if not video:
                    ctx.check()
                    ctx.emit(f"No suitable stream found for {resolution}.")
                    return "No title", 404
                if fallback_desc:
                    if fallback_desc.startswith(f"{resolution} "):
                        ctx.emit(f"Using {fallback_desc} to keep requested resolution.")
                    else:
                        ctx.emit(f"Requested {resolution} unavailable — using {fallback_desc}.")
                title = _format_output_title(yt.title, compatible_names=compatible_names, fallback="video")
                filesize_mb = video.filesize / (1024 * 1024)
                ctx.check()
                ctx.emit(f"Downloading {title} in {resolution} resolution {filesize_mb:.2f} MB...")
                if audio_stream is None:
                    video.download(output_path=out, filename=f"{title}z.mp4")
                    ctx.check()
                else:
                    video.download(output_path=out, filename=f"{title}.mp4")
                    ctx.check()
                    audio_stream.download(output_path=out, filename=f"{title}.mp3")
                    ctx.check()
                    ctx.emit(f"Merging {title}…")
                    combine_video_audio(str(Path(out) / f"{title}.mp4"), str(Path(out) / f"{title}.mp3"), out, ctx=ctx)
                    delete_files_with_name(out, title)
                _remember_working_client(client)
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
                if pass_idx == 0 and attempt == 0 and last_403 is None and "v=" not in video_url and "youtu.be/" not in video_url:
                    raise DragonError("Invalid Url") from exc
                ctx.check()
                last_403 = exc
                if attempt + 1 < len(clients):
                    next_client = clients[attempt + 1] or "default"
                    ctx.emit(
                        f"Client {client or 'default'} failed (RegexMatchError). "
                        f"Retrying with {next_client}..."
                    )
                    continue
            except Exception as exc:
                if _is_network_drop(exc) and _pause_on_network_drop(ctx, video_url):
                    return download_video_more_res(
                        video_url, resolution, out, temp_path, ctx, _retry_count=0
                    )
                if not _is_retryable_client_error(exc):
                    raise
                ctx.check()
                last_403 = exc
                if attempt + 1 < len(clients):
                    next_client = clients[attempt + 1] or "default"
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
    compatible_names: bool = False,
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
    extra = {"compatible_names": True} if compatible_names else {}
    for index, url in enumerate(urls, start=1):
        ctx.check()
        ctx.emit(f"Downloading {index}/{len(urls)}")
        title, code = None, 0
        try:
            title, code = download_video_fast(url, default_res, out, temp_links_path, ctx, **extra)
            if code == 404 and default_res != "720p":
                ctx.check()
                ctx.emit("Trying to download in 720p")
                title, code = download_video_fast(url, "720p", out, temp_links_path, ctx, **extra)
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
                title, code = download_video_more_res(url, fallback_res, out, temp_links_path, ctx, **extra)
                if code == 404 and fallback_res != "720p":
                    ctx.check()
                    ctx.emit("Trying High Quality (WebM) at 720p...")
                    title, code = download_video_more_res(url, "720p", out, temp_links_path, ctx, **extra)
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
