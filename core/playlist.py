from __future__ import annotations

import logging
import re
import time

from core.errors import CancelledError, DragonError
from core.paths import app_data_dir, configure_webdriver_cache
from core.progress import JobContext

logger = logging.getLogger("dragon")

_WATCH = re.compile(r"(?:v=|youtu\.be/)([0-9A-Za-z_-]{11})")


def _watch_url(href: str) -> str | None:
    if not href:
        return None
    match = _WATCH.search(href)
    if not match:
        return None
    return f"https://www.youtube.com/watch?v={match.group(1)}"


def _unique_watch_urls(urls, ctx: JobContext | None = None) -> list[str]:
    seen: set[str] = set()
    links: list[str] = []
    for raw in urls:
        if ctx is not None:
            ctx.check()
        url = _watch_url(str(raw))
        if url and url not in seen:
            seen.add(url)
            links.append(url)
    return links


def _extract_title_from_item(raw_item) -> str:
    if not isinstance(raw_item, dict):
        return ""
    # Unwrap richItemRenderer / nested content wrappers used on continuation pages
    if "richItemRenderer" in raw_item and isinstance(raw_item["richItemRenderer"], dict):
        inner = raw_item["richItemRenderer"].get("content")
        if isinstance(inner, dict):
            found = _extract_title_from_item(inner)
            if found:
                return found
    for key in (
        "playlistVideoRenderer",
        "playlistPanelVideoRenderer",
        "gridVideoRenderer",
        "videoRenderer",
        "compactVideoRenderer",
    ):
        renderer = raw_item.get(key)
        if not isinstance(renderer, dict):
            continue
        title_obj = renderer.get("title")
        if isinstance(title_obj, dict):
            simple = title_obj.get("simpleText")
            if simple:
                return str(simple).strip()
            runs = title_obj.get("runs")
            if isinstance(runs, list) and runs:
                text = "".join(str(r.get("text", "")) for r in runs if isinstance(r, dict)).strip()
                if text:
                    return text
            acc = title_obj.get("accessibility", {}).get("accessibilityData", {}).get("label")
            if acc:
                return str(acc).strip()
        elif isinstance(title_obj, str) and title_obj.strip():
            return title_obj.strip()
    lockup = raw_item.get("lockupViewModel")
    if isinstance(lockup, dict):
        meta = lockup.get("metadata", {}).get("lockupMetadataViewModel", {})
        content = meta.get("title", {}).get("content")
        if content:
            return str(content).strip()
    return ""


def _record_titles_from_items(items, title_map: dict[str, str]) -> None:
    if not isinstance(items, list):
        return
    for raw in items:
        if not isinstance(raw, dict):
            continue
        if "richItemRenderer" in raw and isinstance(raw["richItemRenderer"], dict):
            inner = raw["richItemRenderer"].get("content")
            if isinstance(inner, dict):
                _record_titles_from_items([inner], title_map)
                continue
        if "itemSectionRenderer" in raw and isinstance(raw["itemSectionRenderer"], dict):
            nested = raw["itemSectionRenderer"].get("contents")
            if isinstance(nested, list):
                _record_titles_from_items(nested, title_map)
                continue
        vid = None
        for key in (
        "playlistVideoRenderer",
        "playlistPanelVideoRenderer",
        "gridVideoRenderer",
        "videoRenderer",
        "compactVideoRenderer",
    ):
            renderer = raw.get(key)
            if isinstance(renderer, dict) and renderer.get("videoId"):
                vid = str(renderer["videoId"])
                break
        if vid is None:
            lockup = raw.get("lockupViewModel")
            if isinstance(lockup, dict) and lockup.get("contentId"):
                vid = str(lockup["contentId"])
        if vid and vid not in title_map:
            title = _extract_title_from_item(raw)
            if title:
                title_map[vid] = title


def _walk_json_titles(node, title_map: dict[str, str]) -> None:
    """Recursively collect videoId -> title pairs from any YouTube browse/continuation JSON."""
    if isinstance(node, dict):
        if (
            "playlistVideoRenderer" in node
            or "playlistPanelVideoRenderer" in node
            or "videoRenderer" in node
            or "gridVideoRenderer" in node
            or "lockupViewModel" in node
        ):
            _record_titles_from_items([node], title_map)
        for val in node.values():
            if isinstance(val, (dict, list)):
                _walk_json_titles(val, title_map)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, (dict, list)):
                _walk_json_titles(item, title_map)


def _entries_from_pytubefix(playlist_url: str, ctx: JobContext) -> list[dict]:
    from pytubefix import Playlist

    ctx.check()
    ctx.emit("Reading playlist…")
    playlist = Playlist(playlist_url)
    ctx.check()
    ctx.emit(f"Playlist id: {playlist.playlist_id}")

    title_map: dict[str, str] = {}
    orig_extract_videos = getattr(playlist, "_extract_videos", None)
    if callable(orig_extract_videos):
        import json as _json

        def _capturing_extract_videos(raw_json, context=None):
            try:
                data = raw_json if isinstance(raw_json, dict) else _json.loads(raw_json)
                _walk_json_titles(data, title_map)
            except Exception:
                pass
            return orig_extract_videos(raw_json, context)

        playlist._extract_videos = _capturing_extract_videos  # type: ignore[method-assign]

    orig_extract_ids = getattr(playlist, "_extract_ids", None)
    if callable(orig_extract_ids):
        def _capturing_extract_ids(videos):
            _record_titles_from_items(videos, title_map)
            return orig_extract_ids(videos)

        playlist._extract_ids = _capturing_extract_ids  # type: ignore[method-assign]

    orig_extract_panel = getattr(playlist, "_extract_playlist_panel_video_ids", None)
    if callable(orig_extract_panel):
        def _capturing_extract_panel(response):
            try:
                _walk_json_titles(response, title_map)
            except Exception:
                pass
            return orig_extract_panel(response)

        playlist._extract_playlist_panel_video_ids = _capturing_extract_panel  # type: ignore[method-assign]

    links = _unique_watch_urls(playlist.video_urls, ctx)
    ctx.check()
    entries: list[dict] = []
    for url in links:
        match = _WATCH.search(url)
        vid = match.group(1) if match else ""
        title = title_map.get(vid, "") or url
        entries.append({"url": url, "title": title})
    if entries:
        ctx.emit(f"Found {len(entries)} videos.")
    return entries


def _from_pytubefix(playlist_url: str, ctx: JobContext) -> list[str]:
    return [entry["url"] for entry in _entries_from_pytubefix(playlist_url, ctx)]


def fetch_playlist_entries(playlist_url: str, ctx: JobContext | None = None) -> list[dict]:
    ctx = ctx or JobContext()
    ctx.check()
    url = (playlist_url or "").strip()
    if "list=" not in url and "/playlist" not in url:
        raise DragonError("That does not look like a playlist link. Paste a URL that contains list=.")

    try:
        entries = _entries_from_pytubefix(url, ctx)
        if entries:
            return entries
        logger.warning("pytubefix returned no videos for %s", url)
        ctx.emit("The playlist page had no video list. Trying the browser…")
    except CancelledError:
        raise
    except KeyError as exc:
        raise DragonError("That link has no playlist id. Paste the public playlist URL.") from exc
    except Exception as exc:
        logger.warning("pytubefix playlist read failed: %s", exc)
        ctx.emit("Could not read the playlist directly. Trying the browser…")

    ctx.check()
    links = _fetch_with_browser(url, ctx)
    ctx.check()
    if not links:
        raise DragonError(
            "No videos found in the playlist. If it is public, try the playlist page URL "
            "(youtube.com/playlist?list=…) instead of a single video link."
        )
    ctx.emit(f"Found {len(links)} videos.")
    return [{"url": link, "title": link} for link in links]


def fetch_playlist_urls(playlist_url: str, ctx: JobContext | None = None) -> list[str]:
    return [entry["url"] for entry in fetch_playlist_entries(playlist_url, ctx)]


def _fetch_with_browser(playlist_url: str, ctx: JobContext) -> list[str]:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    from selenium.webdriver.chrome.service import Service as ChromeService
    from selenium.webdriver.common.by import By
    from selenium.webdriver.firefox.options import Options as FirefoxOptions
    from selenium.webdriver.firefox.service import Service as FirefoxService
    from selenium.webdriver.support.ui import WebDriverWait
    from webdriver_manager.chrome import ChromeDriverManager
    from webdriver_manager.core.driver_cache import DriverCacheManager
    from webdriver_manager.firefox import GeckoDriverManager

    configure_webdriver_cache()
    cache = DriverCacheManager(root_dir=str(app_data_dir() / "webdriver"))
    driver = None
    try:
        ctx.check()
        try:
            chrome_options = ChromeOptions()
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1280,2000")
            chrome_options.add_argument("--lang=en-US")
            chrome_options.add_argument(
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            )
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            driver = webdriver.Chrome(
                service=ChromeService(ChromeDriverManager(cache_manager=cache).install()),
                options=chrome_options,
            )
            ctx.emit("Chrome WebDriver initialized successfully.")
        except CancelledError:
            raise
        except Exception as chrome_error:
            ctx.check()
            logger.warning("Chrome WebDriver failed: %s", chrome_error)
            ctx.emit("Chrome WebDriver failed. Trying Firefox...")
            firefox_options = FirefoxOptions()
            firefox_options.add_argument("--headless")
            try:
                driver = webdriver.Firefox(
                    service=FirefoxService(GeckoDriverManager(cache_manager=cache).install()),
                    options=firefox_options,
                )
                ctx.emit("Firefox WebDriver initialized successfully.")
            except CancelledError:
                raise
            except Exception as firefox_error:
                ctx.check()
                logger.error("No browser/driver: chrome=%s firefox=%s", chrome_error, firefox_error)
                raise DragonError(
                    "Could not start Chrome or Firefox. Install one of those browsers, "
                    "check your internet connection (the driver is downloaded on first use), and try again."
                ) from firefox_error
        ctx.check()
        driver.set_page_load_timeout(60)
        try:
            driver.get(playlist_url)
        except CancelledError:
            raise
        except Exception as exc:
            ctx.check()
            raise DragonError(
                "Could not open the playlist. Check your internet connection and that the playlist is public."
            ) from exc
        ctx.check()
        _dismiss_consent(driver)
        ctx.check()
        try:
            def _links_ready(d):
                ctx.check()
                return d.find_elements(By.CSS_SELECTOR, "a[href*='watch?v=']")

            WebDriverWait(driver, 20).until(_links_ready)
        except CancelledError:
            raise
        except Exception:
            ctx.check()
            logger.info("Timed out waiting for playlist video links")
        return _collect_scrolled_links(driver, ctx)
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                logger.warning("Failed to close WebDriver cleanly during cleanup.")


def _dismiss_consent(driver) -> None:
    from selenium.webdriver.common.by import By

    for label in ("Accept all", "Reject all", "I agree", "Agree"):
        buttons = driver.find_elements(By.XPATH, f"//button[contains(., '{label}')]")
        if buttons:
            try:
                buttons[0].click()
                time.sleep(1)
                return
            except Exception:
                continue


def _collect_scrolled_links(driver, ctx: JobContext) -> list[str]:
    from selenium.webdriver.common.by import By

    last_count = 0
    stable = 0
    for _ in range(30):
        ctx.check()
        hrefs = [
            element.get_attribute("href")
            for element in driver.find_elements(By.CSS_SELECTOR, "a[href*='watch?v=']")
        ]
        links = _unique_watch_urls(hrefs)
        if len(links) == last_count:
            stable += 1
            if stable >= 3 and links:
                return links
        else:
            stable = 0
            last_count = len(links)
        driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight);")
        if ctx.cancel is not None:
            if ctx.cancel.wait(0.8):
                raise CancelledError("Cancelled")
        else:
            time.sleep(0.8)
    ctx.check()
    hrefs = [
        element.get_attribute("href")
        for element in driver.find_elements(By.CSS_SELECTOR, "a[href*='watch?v=']")
    ]
    return _unique_watch_urls(hrefs, ctx)
