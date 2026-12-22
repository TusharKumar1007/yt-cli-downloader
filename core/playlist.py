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


def _from_pytubefix(playlist_url: str, ctx: JobContext) -> list[str]:
    from pytubefix import Playlist

    ctx.check()
    ctx.emit("Reading playlist…")
    playlist = Playlist(playlist_url)
    ctx.check()
    ctx.emit(f"Playlist id: {playlist.playlist_id}")
    links = _unique_watch_urls(playlist.video_urls, ctx)
    ctx.check()
    if links:
        ctx.emit(f"Found {len(links)} videos.")
    return links


def fetch_playlist_urls(playlist_url: str, ctx: JobContext | None = None) -> list[str]:
    ctx = ctx or JobContext()
    ctx.check()
    url = (playlist_url or "").strip()
    if "list=" not in url and "/playlist" not in url:
        raise DragonError("That does not look like a playlist link. Paste a URL that contains list=.")

    try:
        links = _from_pytubefix(url, ctx)
        if links:
            return links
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
    return links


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
