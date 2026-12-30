# Dragon — YouTube Downloader (GUI & CLI)

A desktop and command-line YouTube downloader built with Python, `pytubefix`, `FFmpeg`, and `PySide6`.

Both the **GUI** (`python gui_app.py`) and the original **CLI** (`python main.py`) run independently and share the same `core/` backend.

## Screenshots

| Single Video (4K Fetch & Preview) | Live Download (Pause / Resume / Cancel) |
| :---: | :---: |
| ![Single video fetch preview](assets/screenshots/single-video.jpg) | ![Active download progress](assets/screenshots/downloading.jpg) |

| Playlist (454 Videos with Titles & USB MP3) | Bookmarks (Save & Download Later) |
| :---: | :---: |
| ![Playlist tab with video selection](assets/screenshots/playlist.png) | ![Bookmarks tab](assets/screenshots/bookmarks.png) |

## Features

- **Single video download** — choose between Blazing Fast (MP4) and High Quality (WebM) modes with resolution selection, rounded thumbnail preview cards (with channel name and duration), and pinned download actions.
- **Bookmarks** — save videos from Single video or Playlist tabs by title for later; download or remove selected or all bookmarks with confirmation prompts.
- **Playlist download & preview** — fetch public playlists (with video titles for playlists of 100+ videos), select specific videos, and download as audio or video.
- **Exact-resolution & smart stream fallback** — remembers the last working YouTube client (`default`, `ANDROID_VR`, `IOS`), does a fast cancellable 2-pass retry on transient errors, automatically picks the **original/default audio track** (avoiding YouTube auto-dubbed languages), keeps your requested resolution by switching container (MP4 ⇄ WebM) before ever stepping down, and only falls back (`1080p` → `720p` → `480p` → … → progressive MP4) when neither container offers that resolution.
- **Pause & Resume + offline safety** — pause/resume downloads without hurting speed across Single, Audio, Playlist, Batch, and Bookmarks. Automatically pauses when internet drops, prevents resuming while offline, and shows an offline banner plus toast notifications (amber offline, green `Back online`).
- **Audio downloads (USB-compatible MP3 & direct audio)** — choose bitrate (`192`, `160`, `128`, `96`, `64 kbps`, or `Best available`) with automatic fallback to the closest lower/higher bitrate, file size display in MB, non-SABR stream preference & alternate stream retry, and a choice between **MP3 (44.1 kHz stereo, ID3v2.3 — USB speaker compatible)** or **Direct audio** (`.m4a`/`.webm`, no conversion).
- **Optional USB-compatible ASCII filenames** — opt-in toggle in **Settings** (off by default) that strips emojis & non-ASCII characters and keeps filenames short for older USB speakers and car stereos (with deterministic `track_<hash>` fallback for non-ASCII-only titles).
- **Batch downloads** — download lists of URLs from a text file or pasted list as video or audio with full bitrate/format selection.
- **Resilient playlists** — if a single video fails (HTTP 403, unavailable, or extraction error), it is logged, skipped, and summarized so the rest of the playlist finishes.
- **Real cancellation** — cancels active stream downloads, paused jobs, playlist fetching/pagination, and running FFmpeg subprocesses cleanly while preserving completed downloads.
- **Media tools** — convert local MP4 to MP3, re-encode MP3 to 192 kbps, download HLS (`.m3u8`) streams, and combine separate video/audio files.
- **Modern UI & themes** — rounded controls, theme-aware SVG vector icons, dark & light themes, a clean collapsible & resizable Activity log (hidden by default; toggle via **Show log**), persistent settings in `%LOCALAPPDATA%\Dragon` (Windows) or `~/.dragon` (Linux/macOS), and a **General user / Developer** error display mode.
- **Silent background FFmpeg** — no flashing console window during merging or conversion on Windows.

## Project Structure

```text
├── main.py                # CLI entry point (does not require PySide6)
├── gui_app.py             # GUI entry point
├── cli/                   # Interactive CLI modules (incl. Tkinter file picker)
├── core/                  # Shared backend (YouTube, playlist, FFmpeg, progress, paths)
├── gui/                   # PySide6 desktop GUI
├── assets/                # Application branding (dragon.ico, dragon.png, dragon.svg) & README screenshots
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

- **HTTP 403 Forbidden / extraction errors**: Dragon automatically tries the fast working `pytubefix` clients (`default`, `ANDROID_VR`, `IOS`), remembers the working client for the session, and retries once after a brief pause on transient errors. If errors persist, update `pytubefix`:
  ```bash
  pip install --upgrade pytubefix
  ```
- **Offline / connection dropped mid-download**: Dragon automatically pauses your download and displays an offline banner. Reconnect to the internet (you'll see a green **Back online** toast) and click **Resume**.
- **Playlists fail to load directly**: Public playlists are read via `pytubefix`. Chrome or Firefox is only used as a fallback if direct extraction fails.
- **FFmpeg not found**: Install FFmpeg and ensure it is on your `PATH` (or check the **Settings** page in the GUI to see the resolved path and status).

## License

See [LICENCE](LICENCE).
