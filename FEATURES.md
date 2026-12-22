# Dragon — CLI parity checklist

Inventory of the existing **interactive CLI** (`python main.py`). There is no argparse/click layer; every “command” is a numbered menu option plus nested `input()` prompts.

GUI lives in `gui/` + `gui_app.py`. **CLI source files were not modified.** Checkboxes below are GUI parity (sidebar pages + Qt controls).

**App identity**

- [x] App name: Dragon
- [x] Version: `1.0.2` (`pyproject.toml`)
- [x] License: MIT
- [x] Author: Tushar Kumar

---

## Entry / global UX

- [x] Looping main menu until quit
- [x] Quit from main prompt with `Q` / `q` (GUI: close / Quit action)
- [x] Invalid main choice → error, stay in menu (no crash)
- [x] Ctrl+C / cancel at top level → abort message, delay ~5s then exit (GUI: Cancel + no crash)
- [x] Colorama-style status messages (success / warning / error) shown in a log panel
- [x] “Press Q to quit any time” equivalent (GUI: Cancel + close)

**Main menu options**

| Key | Label |
|-----|--------|
| `1` | Download only single Video |
| `2` | Download Multiple Videos |
| `3` | Download YouTube Playlist |
| `4` | Download Only audio |
| `5` | Add links to file |
| `6` | Clear Youtube link File data |
| `7` | Convert video(MP4) to Audio(MP3) |
| `8` | Uptune your mp3 or make it compatible |
| `0` | Show advanced option hints (`#` HLS, `$` combiner) |
| `#` | `.m3u8` HLS download |
| `$` | Audio and video combiner |

---

## 1. Single video download (`donwload_single`)

**Inputs**

- [x] YouTube video URL (text)
- [x] Download mode:
  - [x] `1` Blazing Fast (limited resolutions, `video/mp4` adaptive via `get_available_resolutions_fast`)
  - [x] `2` Fast Download (more FPS/resolutions, `video/webm` adaptive via `get_available_resolutions`)
- [x] Resolution picker from live stream list (1-based index)

**Behavior**

- [x] Fetch available resolutions from YouTube (`pytubefix`)
- [x] Empty resolution list → message: recently uploaded / try Blazing Fast / wait 24h
- [x] Invalid resolution choice → friendly error, abort that download
- [x] **Blazing Fast** (`download_video_with_user_choice_single_fast`):
  - [x] Adaptive `video/mp4` + `audio/mp4` at chosen resolution
  - [x] Download both, mux with ffmpeg (`combine`), then delete intermediate `{title}.mp4` and `{title}.mp3`
  - [x] Final file is `{title}z.mp4` in output folder
- [x] **Fast / more res** (`download_video_with_user_choice_single`):
  - [x] Adaptive `video/webm` + highest-`abr` audio
  - [x] Same mux + cleanup → `{title}z.mp4`
  - [x] After success, prompt to play now (`1` = play via OS default player)
  - [x] Play path used today: `{Downloads}/{title}z.mp4`

**Outputs / side effects**

- [x] Files written under `~/Downloads` (Windows) or `./downloads` if `REPLIT_ENVIRONMENT` is set
- [x] Append `{title} --> {url}` to `temp_links.txt` (cwd) on success
- [x] Progress bar / percent / remaining size
- [x] IncompleteRead: retry (fast path ≤2, more-res path ≤3 then suggest option 1)
- [x] Errors: AgeRestricted, ExtractError (network), VideoUnavailable, invalid URL

---

## 2. Batch / multiple videos (`download_batch` + `fetch_links_from_text_file`)

**Inputs**

- [x] Links from `ytlinks.txt` (cwd), one URL per line
- [x] Type: `1` Video, `2` Audio (anything else → audio with `download_audio(link)` and no quality prompt — current CLI)
- [x] Video: resolution text `360` / `480` / `720` / `1080` (blank → default `720p`)
- [x] Audio: optional default quality for all (`Y`/`N`); `Y` uses 128kbps AAC default; `N` prompts per video

**Behavior**

- [x] Empty / missing `ytlinks.txt` → message: add links using option 5
- [x] Video: for `480p`/`720p`/`1080p` use blazing-fast downloader; if stream missing (404), fall back to `720p`
- [x] Other resolutions use batch helper → blazing-fast at that res
- [x] Audio: loop `download_audio` for each link
- [x] Keyboard interrupt → abort

**Outputs / side effects**

- [x] Same as single video/audio per item
- [x] Log `Downloading i/N`

---

## 3. Playlist (`download_playlist`)

**Inputs**

- [x] Type: `1` Audio, `2` Video (invalid → abort)
- [x] Public playlist URL
- [x] Prerequisite: Chrome **or** Firefox installed (README)

**Behavior**

- [x] Headless Selenium: Chrome first (`webdriver_manager.chrome`), then Firefox (`GeckoDriverManager`)
- [x] Open playlist URL, collect `id=video-title` `href`s
- [x] Empty list → “No videos found”
- [x] Audio: `download_audio(url, "y")` for each (default 128kbps AAC)
- [x] Video: `download_batch(link_list)` (same resolution prompt as batch)
- [x] Always `driver.quit()` in `finally`
- [x] ExtractError / VideoUnavailable / generic network errors at CLI wrapper

**Outputs / side effects**

- [x] Network: YouTube page + Chrome/Gecko driver download via `webdriver_manager`
- [x] Driver binaries (today: library default cache — **must move to app-data in GUI/frozen build**)
- [x] Same media files as audio/batch

---

## 4. Audio only (`download_audio`)

**Inputs**

- [x] YouTube video URL
- [x] From menu 4: `default_type_choice='n'` (always show quality list)
- [x] Quality index from available audio streams (`abr`, mime, codec)
- [x] `q` during quality pick → abort that item
- [x] Banner: if duration > 1 hour, wait a bit (informational)

**Behavior**

- [x] List streams highest `abr` first
- [x] `n`: user picks stream → `save_audio`
- [x] `y`: pick first stream with `abr == 128kbps` and codec containing `mp4a.40.2`; if none, abort
- [x] `save_audio`: download temp in source mime ext, ffmpeg convert to `{title}.mp3` at **192k**, delete temp
- [x] Title sanitization: strip `<>:"/\|?*'`
- [x] “DO NOT PANIC IF IT LOOKS STUCK” during convert

**Outputs**

- [x] `{title}.mp3` in `~/Downloads` (or Replit `./downloads`)
- [x] Progress via pytubefix CLI callback

---

## 5. Add links to file (`save_links_to_text_file`)

- [x] Repeated URL prompt until `Q`/`q`
- [x] Append each line to `ytlinks.txt` (create/append)
- [x] No URL validation today (preserve unless approved)

---

## 6. Clear links file (`clear_file`)

- [x] Confirm by typing `yes` (GUI: confirmation dialog)
- [x] On yes: truncate `ytlinks.txt` to empty
- [x] On no: preserve file, abort message
- [x] Failure → “Try cleaning Manually”

---

## 7. Convert MP4 → MP3 (`mp4_to_mp3` + tkinter picker)

**Inputs**

- [x] File picker, default filter `*.mp4`
- [x] Mode `1`: fast convert, same quality (`libmp3lame`, no extra bitrate)
- [x] Mode `2`: 320 kbps
- [x] Output base name (blank → source stem)
- [x] `q` on mode prompt → abort
- [x] Cancelled picker / empty path → “No file Selected”

**Outputs**

- [x] `{name}.mp3` in `~/Downloads` (Linux: `~/Downloads`)
- [x] ffmpeg via `config.ffmpeg_path`

---

## 8. Uptune MP3 (`uptune_audio`)

- [x] File picker filter `*.mp3`
- [x] Re-encode to 192 kbps `libmp3lame`
- [x] Output: `{stem}_192kbps.mp3` in output folder (`determine_output_path`)
- [x] No file selected → error
- [x] ffmpeg errors shown friendly

---

## Advanced `#` — HLS `.m3u8` (`download_hls_video`)

- [x] HLS / `.m3u8` URL
- [x] Output file name (sanitized: non `[A-Za-z0-9_ \-]` → `_`)
- [x] Empty name → invalid, abort
- [x] Write `{Downloads}/{name}.mp4` with ffmpeg `c=copy`
- [x] Invalid URL / ffmpeg error → “Invalid Url...”
- [x] Cancel → abort message

**Note:** this path currently does **not** pass `config.ffmpeg_path` (uses ffmpeg-python default). Preserve unless approved to unify.

---

## Advanced `$` — Combine video + audio

- [x] Optional: download YouTube video **without audio** first (`y` → `yt_without_audio`)
  - [x] URL + webm resolution list + download `{title}.mp4` (no mux)
- [x] Pick video file (`*.mp4`)
- [x] Pick audio file (`*.mp3`)
- [x] Mux with ffmpeg `codec=copy` → `{video_stem}z.mp4` in output folder
- [x] Banner: works only if video has no existing audio

---

## Shared download / mux details

- [x] Title sanitization for files: strip `<>:"/\|?*'`
- [x] Combined output suffix: `z.mp4` (e.g. `Titlez.mp4`)
- [x] After mux, delete `{title}.mp4` and `{title}.mp3` with same stem (`delete_files_with_name`)
- [x] Progress: tqdm (CLI) / GUI progress bar + remaining size
- [x] Retry on `IncompleteRead` (see single download)
- [x] Unicode encode/decode errors on more-res path: treated as success `(title, 0)` today — preserve unless approved

---

## Config / paths / environment

| Item | Current behavior | GUI/frozen target |
|------|------------------|-------------------|
| `config.retry_count` | Global int, reset only by process | Keep retry policy |
| `config.ffmpeg_path` | Hardcoded `C:\ffmpeg_for_python\ffmpeg.exe` | `resource_path()`: `sys._MEIPASS` then dev fallback |
| `mach_output_path` | `~/Downloads` | Default; GUI folder picker OK if default stays |
| `repl_output_path` | `./downloads` if `REPLIT_ENVIRONMENT` | Keep for CLI |
| `ytlinks.txt` | CWD | Frozen: app-data (propose; needs OK) |
| `temp_links.txt` | CWD append log of completed downloads | Frozen: app-data (propose; needs OK) |
| ffmpeg in HLS / uptune | HLS & uptune often omit `cmd=ffmpeg_path` | Ask before unifying |

- [x] `resource_path()` for ffmpeg + assets
- [x] User settings (theme, window size, last paths) in app-data, not install dir
- [x] webdriver_manager cache in app-data
- [x] Log file in app-data (no raw traceback in UI)

---

## Network / external tools

- [x] YouTube via `pytubefix` (metadata + streams)
- [x] ffmpeg local binary (mux, convert, HLS, uptune)
- [x] Selenium + Chrome/Firefox for playlist scrape
- [x] `webdriver_manager` may download drivers (needs internet)
- [x] Friendly error if no internet
- [x] Friendly error if no Chrome and no Firefox (playlist)

---

## Existing mini-GUI (tkinter)

- [x] `file_gui_selection` for mp4/mp3 — replace with Qt file dialogs, same filters

---

## Packaging (existing spirit)

Current CLI PyInstaller (from user + `Dragon.spec`):

- onedir, name `Dragon`, entry `main.py`, console on
- `--add-binary` ffmpeg.exe → `.`
- excludes: pygame, kivy, pandas, matplotlib, tensorflow, cv2, scipy, flask, keras, django, PIL/pillow, sklearn
- hidden-imports: webdriver_manager, colorama, pytubefix, selenium, ffmpeg, tqdm

GUI packaging targets (later step):

- [x] `Dragon.spec` + `build.bat` (fail clearly if ffmpeg.exe missing)
- [x] `--windowed`, GUI entry point
- [x] PySide6 hidden imports / plugins
- [x] Keep ffmpeg bundle
- [x] `assets/dragon.ico` multi-size 16/32/48/64/128/256 from `dragon.png`
- [x] Exe + window/taskbar icon
- [x] `dist/Dragon/Dragon.exe` + `Dragon.zip` (run `build.bat`)
- [x] Optional `installer.iss` (compile with Inno Setup to get `Dragon_Setup.exe`)

---

## Tests (later)

- [x] Core: title sanitization
- [x] Core: resolution list parsing / default `720p`
- [x] Core: links file read/write/clear
- [x] Core: output path selection
- [x] Core: ffmpeg `resource_path` frozen vs dev

---

## Logic mixed with CLI I/O (refactor map)

These modules mix prompts/`print`/`sys`/`colorama` with download logic. Target: `core/` with callbacks/`logging`; CLI + GUI as thin shells.

| Module | CLI-only I/O mixed in |
|--------|------------------------|
| `main.py` | Entire menu, `input()`, `print()`, exception-to-print, HLS name prompt |
| `single.py` | URL/mode/resolution/`open video` prompts; `print` on errors |
| `batch.py` | Resolution `input()`, `print` progress; `fetch_links` I/O |
| `playlist.py` | Audio/video + URL `input()`, `print` driver status |
| `audio.py` | Quality `input()` loop, `print`; **module-level** `inspect.stack()` for caller |
| `downloader.py` | `print`, tqdm globals `pbar`/`start_time`, writes `temp_links.txt` |
| `file_handler.py` | `input()` confirm / add-links loop |
| `utility.py` | Conversion/uptune menus + `print`; `inspect.stack` in `combine` |
| `resolution.py` | `print` on invalid URL |
| `gui_selector.py` | tkinter + `print` selected path |
| `config.py` | Hardcoded ffmpeg path |

**Step 2 done:** Shared `core/` has paths, links, ffmpeg ops, YouTube downloads, and playlist scraping. No `print()` / `input()` / `sys.exit()` in `core/`. CLI modules are thin wrappers (prompts + colorama). GUI `gui/services.py` calls the same core. `python main.py` and `python gui_app.py` share one codebase.
