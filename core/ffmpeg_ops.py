from __future__ import annotations

import logging
import os
import platform
import re
import subprocess
import tempfile
from pathlib import Path

import ffmpeg

from core.errors import CancelledError, DragonError
from core.paths import default_output_dir, get_ffmpeg_path
from core.progress import JobContext
from core.text import sanitize_filename

logger = logging.getLogger("dragon")


def _hidden_subprocess_kwargs() -> dict:
    """Suppress console windows when spawning FFmpeg from a windowed Windows GUI build."""
    if os.name != "nt":
        return {}
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "startupinfo": startupinfo,
    }


def _run_ffmpeg(stream, cmd: str, ctx: JobContext | None = None, output_path: str | None = None) -> None:
    """Run an ffmpeg-python stream silently (no console window), terminating promptly if cancelled."""
    if ctx is not None:
        ctx.check()
    args = stream.compile(cmd=cmd)
    hidden = _hidden_subprocess_kwargs()
    with tempfile.TemporaryFile() as stderr_file:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
            **hidden,
        )
        try:
            if ctx is None or ctx.cancel is None:
                proc.wait()
            else:
                while proc.poll() is None:
                    if ctx.cancel.wait(0.1):
                        _terminate_process(proc)
                        _safe_remove(output_path)
                        raise CancelledError("Cancelled")
        except CancelledError:
            raise
        except Exception:
            _terminate_process(proc)
            raise
        returncode = proc.returncode
        if returncode != 0:
            stderr_file.seek(0)
            err_bytes = stderr_file.read()
            raise ffmpeg.Error("ffmpeg", b"", err_bytes)


def _terminate_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass
    except Exception:
        pass


def _safe_remove(path: str | None) -> None:
    if not path:
        return
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        logger.warning("Skipping delete for %s", path)


def combine_video_audio(
    video: str,
    audio: str,
    output_dir: str | None = None,
    ctx: JobContext | None = None,
) -> str:
    out_dir = output_dir or str(default_output_dir())
    output_filename = os.path.splitext(os.path.basename(video))[0] + "z.mp4"
    dest = os.path.join(out_dir, output_filename)
    stream = ffmpeg.output(
        ffmpeg.input(video), ffmpeg.input(audio), dest, codec="copy"
    ).overwrite_output()
    _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=dest)
    return dest


def convert_mp4_to_mp3(
    file_path: str,
    output_name: str = "",
    high_quality: bool = False,
    output_dir: str | None = None,
    ctx: JobContext | None = None,
) -> str:
    if not file_path or not Path(file_path).is_file():
        raise DragonError("No file selected.")
    if ctx:
        ctx.check()
    out_dir = output_dir or str(default_output_dir())
    stem = output_name.strip() or Path(file_path).stem
    if stem.lower().endswith(".mp3"):
        filename = stem
    else:
        filename = f"{stem}.mp3"
    dest = str(Path(out_dir) / filename)
    kwargs = {"format": "mp3", "acodec": "libmp3lame"}
    if high_quality:
        kwargs["audio_bitrate"] = "320k"
    if ctx:
        ctx.emit(f"Converting {Path(file_path).name} to MP3…")
    stream = ffmpeg.input(file_path).output(dest, **kwargs).overwrite_output()
    _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=dest)
    return dest


def uptune_mp3(
    file_path: str,
    output_dir: str | None = None,
    ctx: JobContext | None = None,
) -> str:
    if not file_path or not Path(file_path).is_file():
        raise DragonError("Please select a file.")
    if ctx:
        ctx.check()
    out_dir = output_dir or str(default_output_dir())
    dest = str(Path(out_dir) / f"{Path(file_path).stem}_192kbps.mp3")
    if ctx:
        ctx.emit(f"Re-encoding {Path(file_path).name} to 192 kbps…")
    stream = (
        ffmpeg.input(file_path)
        .output(dest, audio_bitrate="192k", acodec="libmp3lame")
        .overwrite_output()
    )
    _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=dest)
    return dest


def download_hls(hls_url: str, file_name: str, output_dir: str | None = None, ctx: JobContext | None = None) -> str:
    name = sanitize_filename(file_name)
    if not name:
        raise DragonError("Enter a valid file name.")
    dest = str(Path(output_dir or default_output_dir()) / f"{name}.mp4")
    if ctx:
        ctx.check()
        ctx.emit(f"Downloading {name}...")
    stream = ffmpeg.input(hls_url).output(dest, c="copy").overwrite_output()
    try:
        _run_ffmpeg(stream, cmd=get_ffmpeg_path(), ctx=ctx, output_path=dest)
    except CancelledError:
        raise
    except ffmpeg.Error as exc:
        logger.error("HLS ffmpeg error: %s", exc)
        raise DragonError("Invalid Url...") from exc
    return dest


def delete_files_with_name(downloads_folder: str, file_prefix: str) -> None:
    if not os.path.isdir(downloads_folder):
        return
    pattern = re.compile(rf"{re.escape(file_prefix)}\.(mp4|mp3)$", flags=re.IGNORECASE)
    for file in os.listdir(downloads_folder):
        if pattern.match(file):
            file_path = os.path.join(downloads_folder, file)
            try:
                os.remove(file_path)
            except OSError:
                logger.warning("Skipping delete for %s", file)


def open_mp4_file(file_path: str) -> None:
    if platform.system() == "Windows":
        os.startfile(file_path)  # type: ignore[attr-defined]
    elif platform.system() == "Linux":
        subprocess.run(["xdg-open", file_path.replace("\\", "/")], check=False)
    else:
        subprocess.run(["open", file_path], check=False)
