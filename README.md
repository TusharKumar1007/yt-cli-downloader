# Dragon — YouTube Downloader (GUI & CLI)

A desktop and command-line YouTube downloader built with Python, `pytubefix`, `FFmpeg`, and `PySide6`.

Both the **GUI** (`python gui_app.py`) and the original **CLI** (`python main.py`) run independently and share the same `core/` backend.

## Features

- **Single video download** — choose between Blazing Fast (MP4) and High Quality (WebM) modes with resolution selection.
- **Playlist download & preview** — fetch public playlists (with video titles for playlists of 100+ videos), select specific videos, and download as audio or video.
- **Smart stream fallback** — if a requested resolution (e.g., `1080p`) is unavailable, falls back in strict resolution order (`1080p` → `720p` → `480p` → … → progressive MP4).
- **Audio-only MP3 downloads** — download and convert YouTube audio streams to MP3 (192 kbps) via FFmpeg.
- **Batch downloads** — download lists of URLs from a text file or pasted list.
- **Resilient playlists** — if a single video fails (HTTP 403, unavailable, or extraction error), it is logged, skipped, and summarized so the rest of the playlist finishes.
- **Real cancellation** — cancels active stream downloads, playlist fetching/pagination, and running FFmpeg subprocesses cleanly while preserving completed downloads.
- **Media tools** — convert local MP4 to MP3, re-encode MP3 to 192 kbps, download HLS (`.m3u8`) streams, and combine separate video/audio files.
- **Dark & light themes** with persistent settings stored in `%LOCALAPPDATA%\Dragon` (Windows) or `~/.dragon` (Linux/macOS), plus a **General user / Developer** error display mode.
- **Silent background FFmpeg** — no flashing console window during merging or conversion on Windows.

## Project Structure

```text
├── main.py                # CLI entry point (does not require PySide6)
├── gui_app.py             # GUI entry point
├── cli/                   # Interactive CLI modules (incl. Tkinter file picker)
├── core/                  # Shared backend (YouTube, playlist, FFmpeg, progress, paths)
├── gui/                   # PySide6 desktop GUI
├── assets/                # Application branding (dragon.ico, dragon.png, dragon.svg)
├── scripts/               # Icon helper (make_icon.py)
├── tests/                 # Unit & offscreen Qt tests
├── requirements.txt       # Shared / CLI dependencies
├── requirements-gui.txt   # GUI dependencies (includes PySide6)
└── pyproject.toml         # Package metadata & optional [gui] extra
```

## Installation

Requires **Python 3.11+** and **FFmpeg** (available on `PATH`, or bundled in the Windows build).

### CLI only
```bash
pip install -r requirements.txt
```

### GUI + CLI
```bash
pip install -r requirements-gui.txt
```

## Usage

### Run the Desktop GUI
```bash
python gui_app.py
```
*(Or `python -m gui`.)*

### Run the CLI
```bash
python main.py
```

## Testing

Run the full automated test suite (no live YouTube requests required):

```bash
python -m unittest discover -s tests -v
```

## Building for Windows

See `build.bat` for building the standalone Windows executable (`dist\Dragon\Dragon.exe`), portable archive (`Dragon.zip`), and optional installer (`Dragon_Setup.exe` when Inno Setup 6 is installed).

## Troubleshooting

- **HTTP 403 Forbidden / extraction errors**: Dragon automatically retries across multiple `pytubefix` clients (`default`, `ANDROID_VR`, `MWEB`, `WEB`). If errors persist, update `pytubefix`:
  ```bash
  pip install --upgrade pytubefix
  ```
- **Playlists fail to load directly**: Public playlists are read via `pytubefix`. Chrome or Firefox is only used as a fallback if direct extraction fails.
- **FFmpeg not found**: Install FFmpeg and ensure it is on your `PATH` (or check the **Settings** page in the GUI to see the resolved path and status).

## License

See [LICENCE](LICENCE).
