"""UI-independent business logic. No print(), input(), argparse, or sys.exit()."""

from core.paths import get_ffmpeg_path, resource_path

__all__ = ["get_ffmpeg_path", "resource_path"]
