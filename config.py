import os

from core.paths import default_output_dir, get_ffmpeg_path

# ------------------------------------------------------------------------------------------------------

retry_count = 0

# Bundled ffmpeg (sys._MEIPASS) first, then C:\ffmpeg_for_python\ffmpeg.exe, then PATH.
ffmpeg_path = get_ffmpeg_path()

# ----output Paths-----
mach_output_path = str(default_output_dir())
repl_output_path = "./downloads"  # repl output path

# Keep env override used by older CLI code
if "REPLIT_ENVIRONMENT" in os.environ:
    mach_output_path = repl_output_path
