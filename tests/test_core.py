import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.links import append_temp_link, clear_links, read_links, write_links
from core.playlist import _unique_watch_urls, _watch_url
from core.paths import app_data_dir, default_output_dir, get_ffmpeg_path, resource_path
from core.text import normalize_resolution, sanitize_filename, sanitize_title


class CoreTests(unittest.TestCase):
    def setUp(self):
        import core.youtube as yt_mod

        yt_mod._last_working_client = yt_mod._UNSET

    def test_sanitize_title_strips_windows_unsafe(self):
        self.assertEqual(sanitize_title('a<>:"/\\|?*\'b'), "ab")

    def test_sanitize_filename_hls_rules(self):
        self.assertEqual(sanitize_filename("My Video 1"), "My Video 1")
        self.assertNotIn("!", sanitize_filename("hi!"))

    def test_compatible_filename_usb_safe(self):
        from core.text import compatible_filename

        # Mixed Hindi + emoji + English keeps clean ASCII part
        res = compatible_filename("सुना है तू सुनता है 😭🔱 Special Mahadev Bhajan Song")
        self.assertTrue(res.isascii())
        self.assertIn("Special_Mahadev_Bhajan_Song", res)
        # Pure non-ASCII title produces deterministic short ASCII fallback (no overwrite)
        h1 = compatible_filename("राम भजन एक")
        h2 = compatible_filename("राम भजन दो")
        self.assertTrue(h1.isascii() and h1.startswith("track_"))
        self.assertNotEqual(h1, h2)
        # Long title truncated cleanly
        long_name = compatible_filename("A" * 120, max_len=60)
        self.assertLessEqual(len(long_name), 60)

    def test_normalize_resolution_default_720p(self):
        self.assertEqual(normalize_resolution(""), "720p")
        self.assertEqual(normalize_resolution("720"), "720p")
        self.assertEqual(normalize_resolution("1080p"), "1080p")
        self.assertEqual(normalize_resolution(" 480 "), "480p")

    def test_links_roundtrip_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "ytlinks.txt"
            write_links(file, ["https://youtu.be/a", "https://youtu.be/b"])
            self.assertEqual(read_links(file), ["https://youtu.be/a", "https://youtu.be/b"])
            clear_links(file)
            self.assertEqual(read_links(file), [])
            self.assertEqual(read_links(Path(tmp) / "missing.txt"), [])

    def test_temp_link_append(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "temp_links.txt"
            append_temp_link(file, "Title", "https://youtu.be/x")
            self.assertIn("Title --> https://youtu.be/x", file.read_text(encoding="utf-8"))

    def test_output_path_downloads_or_replit(self):
        path = default_output_dir()
        self.assertTrue(path.is_dir())
        with patch.dict(os.environ, {"REPLIT_ENVIRONMENT": "1"}):
            replit = default_output_dir()
            self.assertEqual(replit.name, "downloads")

    def test_ffmpeg_path_is_string(self):
        value = get_ffmpeg_path()
        self.assertIsInstance(value, str)
        self.assertTrue("ffmpeg" in value.lower())

    def test_resource_path_dev_assets(self):
        path = resource_path("assets", "dragon.ico")
        self.assertEqual(path.name, "dragon.ico")
        self.assertTrue(path.is_file())

    def test_app_data_not_install_folder(self):
        path = app_data_dir()
        self.assertTrue(path.is_dir())
        self.assertTrue("Dragon" in str(path) or path.name == ".dragon")

    def test_playlist_hrefs_become_unique_watch_urls(self):
        raw = [
            "https://www.youtube.com/watch?v=abcdefghijk&list=PLxxxx&index=1",
            "https://www.youtube.com/watch?v=abcdefghijk&index=2",
            "/watch?v=lmnopqrstuv",
            "https://www.youtube.com/playlist?list=PLxxxx",
        ]
        self.assertEqual(
            _unique_watch_urls(raw),
            [
                "https://www.youtube.com/watch?v=abcdefghijk",
                "https://www.youtube.com/watch?v=lmnopqrstuv",
            ],
        )
        self.assertIsNone(_watch_url("https://www.youtube.com/playlist?list=PLxxxx"))

    def test_download_video_fast_retries_on_403_with_alternate_client(self):
        from core.progress import JobContext
        from core.youtube import download_video_fast

        clients_tried = []

        def fake_make_yt(url, ctx, client=None):
            clients_tried.append(client)
            yt = MagicMock()
            if client is None:
                yt.streams.filter.side_effect = HTTPError(url, 403, "Forbidden", {}, None)
                return yt
            video_stream = MagicMock(title="Recovered", filesize=1024)
            audio_stream = MagicMock(filesize=1024)
            yt.streams.filter.return_value.first.side_effect = [video_stream, audio_stream]
            return yt

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("core.youtube._make_youtube", side_effect=fake_make_yt),
                patch("core.youtube.combine_video_audio"),
                patch("core.youtube.delete_files_with_name"),
            ):
                title, code = download_video_fast(
                    "https://www.youtube.com/watch?v=11111111111",
                    "720p",
                    output_dir=tmp,
                    temp_links_path=Path(tmp) / "temp.txt",
                    ctx=JobContext(),
                )
        self.assertEqual((title, code), ("Recovered", 0))
        self.assertEqual(clients_tried, [None, "ANDROID_VR"])

    def test_download_video_fast_continues_past_extract_error(self):
        from pytubefix.exceptions import ExtractError
        from core.progress import JobContext
        from core.youtube import download_video_fast

        clients_tried = []

        def fake_make_yt(url, ctx, client=None):
            clients_tried.append(client)
            yt = MagicMock()
            if client is None:
                yt.streams.filter.side_effect = HTTPError(url, 403, "Forbidden", {}, None)
                return yt
            if client == "ANDROID_VR":
                yt.streams.filter.side_effect = ExtractError("cipher failed")
                return yt
            video_stream = MagicMock(title="Recovered2", filesize=1024)
            audio_stream = MagicMock(filesize=1024)
            yt.streams.filter.return_value.first.side_effect = [video_stream, audio_stream]
            return yt

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("core.youtube._make_youtube", side_effect=fake_make_yt),
                patch("core.youtube.combine_video_audio"),
                patch("core.youtube.delete_files_with_name"),
            ):
                title, code = download_video_fast(
                    "https://www.youtube.com/watch?v=11111111111",
                    "720p",
                    output_dir=tmp,
                    temp_links_path=Path(tmp) / "temp.txt",
                    ctx=JobContext(),
                )
        self.assertEqual((title, code), ("Recovered2", 0))
        self.assertEqual(clients_tried, [None, "ANDROID_VR", "IOS"])

    def test_download_video_more_res_retries_past_fallback_regex_error(self):
        from pytubefix.exceptions import RegexMatchError
        from core.progress import JobContext
        from core.youtube import download_video_more_res

        clients_tried = []

        def fake_make_yt(url, ctx, client=None):
            clients_tried.append(client)
            yt = MagicMock()
            if client is None:
                yt.streams.filter.side_effect = HTTPError(url, 403, "Forbidden", {}, None)
                return yt
            if client == "ANDROID_VR":
                yt.streams.filter.side_effect = RegexMatchError("caller", "pattern")
                return yt
            yt.title = "RecoveredMore"
            video = MagicMock(filesize=1024)
            audio = MagicMock(filesize=1024)
            stream_obj = MagicMock()
            stream_obj.__bool__.return_value = True
            stream_obj.first.return_value = video
            stream_obj.order_by.return_value.desc.return_value.first.return_value = audio
            yt.streams.filter.return_value = stream_obj
            return yt

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("core.youtube._make_youtube", side_effect=fake_make_yt),
                patch("core.youtube.combine_video_audio"),
                patch("core.youtube.delete_files_with_name"),
            ):
                title, code = download_video_more_res(
                    "https://www.youtube.com/watch?v=11111111111",
                    "720p",
                    output_dir=tmp,
                    temp_links_path=Path(tmp) / "temp.txt",
                    ctx=JobContext(),
                )
        self.assertEqual((title, code), ("RecoveredMore", 0))
        self.assertEqual(clients_tried, [None, "ANDROID_VR", "IOS"])

    def test_is_retryable_client_error_handles_sabr_value_error(self):
        from core.youtube import _is_retryable_client_error

        self.assertTrue(_is_retryable_client_error(ValueError("Invalid SABR refresh")))
        self.assertFalse(_is_retryable_client_error(ValueError("unrelated value error")))

    def test_client_memory_prefers_last_working_client(self):
        from core.youtube import _DOWNLOAD_CLIENTS, _ordered_clients, _remember_working_client

        self.assertEqual(_DOWNLOAD_CLIENTS, (None, "ANDROID_VR", "IOS"))
        self.assertIsNone(_ordered_clients()[0])
        _remember_working_client("IOS")
        ordered = _ordered_clients()
        self.assertEqual(ordered[0], "IOS")
        self.assertEqual(ordered.count("IOS"), 1)
        _remember_working_client(None)
        self.assertIsNone(_ordered_clients()[0])

    def test_download_video_fast_recovers_on_second_pass_after_transient_403(self):
        from core.progress import JobContext
        from core.youtube import download_video_fast

        calls = []

        def fake_make_yt(url, ctx, client=None):
            calls.append(client)
            yt = MagicMock()
            if len(calls) <= 3:
                yt.streams.filter.side_effect = HTTPError(url, 403, "Forbidden", {}, None)
                return yt
            video_stream = MagicMock(title="RecoveredPass2", filesize=1024)
            audio_stream = MagicMock(filesize=1024)
            yt.streams.filter.return_value.first.side_effect = [video_stream, audio_stream]
            return yt

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("core.youtube._make_youtube", side_effect=fake_make_yt),
                patch("core.youtube._retry_wait") as mock_wait,
                patch("core.youtube.combine_video_audio"),
                patch("core.youtube.delete_files_with_name"),
            ):
                title, code = download_video_fast(
                    "https://www.youtube.com/watch?v=11111111111",
                    "720p",
                    output_dir=tmp,
                    temp_links_path=Path(tmp) / "temp.txt",
                    ctx=JobContext(),
                )
        self.assertEqual((title, code), ("RecoveredPass2", 0))
        self.assertEqual(calls, [None, "ANDROID_VR", "IOS", None])
        mock_wait.assert_called_once()

    def test_retry_wait_cancels_immediately(self):
        import threading
        import time

        from core.errors import CancelledError
        from core.progress import JobContext
        from core.youtube import _retry_wait

        cancel = threading.Event()

        def trigger():
            time.sleep(0.05)
            cancel.set()

        t = threading.Thread(target=trigger, daemon=True)
        t.start()
        start = time.monotonic()
        with self.assertRaises(CancelledError):
            _retry_wait(JobContext(cancel=cancel), seconds=5.0)
        elapsed = time.monotonic() - start
        t.join(timeout=1.0)
        self.assertLess(elapsed, 0.5)

    def test_pick_best_video_stream_prefers_webm_when_requested(self):
        from core.youtube import _pick_best_video_stream

        s_720_mp4 = MagicMock(resolution="720p")
        s_720_webm = MagicMock(resolution="720p")
        audio = MagicMock(abr="160kbps")

        yt = MagicMock()

        def fake_filter(**kwargs):
            m = MagicMock()
            if kwargs.get("only_audio"):
                m.order_by.return_value.desc.return_value.first.return_value = audio
                return m
            if kwargs.get("resolution") == "1080p":
                m.first.return_value = None
                return m
            if kwargs.get("mime_type") == "video/webm":
                m.__iter__.return_value = iter([s_720_webm])
                return m
            if kwargs.get("mime_type") == "video/mp4":
                m.__iter__.return_value = iter([s_720_mp4])
                return m
            m.order_by.return_value.desc.return_value.first.return_value = None
            return m

        yt.streams.filter.side_effect = fake_filter
        video, aud, desc = _pick_best_video_stream(yt, "1080p", prefer_webm=True)
        self.assertIs(video, s_720_webm)
        self.assertIs(aud, audio)
        self.assertEqual(desc, "720p (video/webm)")

    def test_pick_audio_stream_fallback_and_direct_save(self):
        from core.progress import JobContext
        from core.youtube import _pick_audio_stream, _save_audio

        s_48 = MagicMock(abr="48kbps", audio_codec="opus")
        s_96 = MagicMock(abr="96kbps", audio_codec="opus")
        s_160 = MagicMock(abr="160kbps", audio_codec="opus")

        # Empty returns None
        self.assertIsNone(_pick_audio_stream([], target_kbps=128))
        # Target missing -> picks closest lower first (96 before 160)
        self.assertIs(_pick_audio_stream([s_48, s_96, s_160], target_kbps=128), s_96)
        # No lower exists -> picks closest higher (160)
        self.assertIs(_pick_audio_stream([s_160], target_kbps=128), s_160)
        # prefer_aac missing exact 128kbps AAC -> falls back cleanly instead of failing
        self.assertIs(_pick_audio_stream([s_48, s_96, s_160], prefer_aac=True), s_96)
        # None target -> picks highest bitrate
        self.assertIs(_pick_audio_stream([s_48, s_96, s_160], target_kbps=None), s_160)

        # Direct audio skips FFmpeg and saves .m4a
        with tempfile.TemporaryDirectory() as tmp:
            fake_stream = MagicMock(mime_type="audio/mp4")

            def fake_download(output_path, filename):
                (Path(output_path) / filename).write_bytes(b"audio")

            fake_stream.download.side_effect = fake_download
            with patch("core.youtube._run_ffmpeg") as mock_ff:
                out = _save_audio(fake_stream, tmp, "Song", JobContext(), convert_to_mp3=False)
            mock_ff.assert_not_called()
            self.assertTrue(out.endswith("Song.m4a"))
            self.assertTrue(Path(out).is_file())

    def test_save_audio_propagates_download_error_and_prefers_non_sabr(self):
        from core.progress import JobContext
        from core.youtube import _pick_audio_stream, _save_audio, download_audio

        s_sabr = MagicMock(itag=251, abr="160kbps", mime_type="audio/webm", is_sabr=True, filesize=1000)
        s_clean = MagicMock(itag=140, abr="128kbps", mime_type="audio/mp4", is_sabr=False, filesize=900)
        self.assertIs(_pick_audio_stream([s_sabr, s_clean], target_kbps=160), s_clean)

        # _save_audio must NOT wrap download ValueError as "Failed to convert to mp3"
        with tempfile.TemporaryDirectory() as tmp:
            s_fail = MagicMock(mime_type="audio/webm")

            def fail_dl(output_path, filename):
                (Path(output_path) / filename).write_bytes(b"partial")
                raise ValueError("Invalid SABR refresh")

            s_fail.download.side_effect = fail_dl
            with patch("core.youtube._run_ffmpeg") as mock_ff:
                with self.assertRaises(ValueError):
                    _save_audio(s_fail, tmp, "Bhajan", JobContext(), convert_to_mp3=True)
                mock_ff.assert_not_called()
            self.assertFalse((Path(tmp) / "Bhajan_temp.webm").exists())

        # download_audio falls back to alternate stream on same client after SABR error
        s_bad = MagicMock(itag=251, abr="160kbps", mime_type="audio/webm", is_sabr=False, filesize=2048)
        s_good = MagicMock(itag=140, abr="128kbps", mime_type="audio/mp4", is_sabr=False, filesize=1024)
        tried = []

        def fake_save(stream, out, title, ctx, **_kwargs):
            tried.append(stream.itag)
            if stream.itag == 251:
                raise ValueError("Invalid SABR refresh")
            return str(Path(out) / f"{title}.mp3")

        fake_yt = MagicMock(title="Bhajan")
        fake_yt.streams.filter.return_value.order_by.return_value.desc.return_value = [s_bad, s_good]
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("core.youtube._make_youtube", return_value=fake_yt),
                patch("core.youtube._save_audio", side_effect=fake_save),
            ):
                res = download_audio(
                    "https://youtu.be/test123",
                    output_dir=tmp,
                    ctx=JobContext(),
                    target_kbps=160,
                    convert_to_mp3=True,
                )
        self.assertEqual(tried, [251, 140])
        self.assertEqual(res["abr"], "128kbps")

    def test_prefers_original_default_audio_track_over_auto_dubs(self):
        from core.youtube import (
            _filter_original_audio_streams,
            _pick_audio_stream,
            _pick_default_audio_from_query,
        )

        s_arabic_hi = MagicMock(
            itag=140,
            abr="128kbps",
            mime_type="audio/mp4",
            audio_track_name="Arabic",
            is_default_audio_track=False,
            is_sabr=False,
        )
        s_eng_low = MagicMock(
            itag=139,
            abr="48kbps",
            mime_type="audio/mp4",
            audio_track_name="English (US) original",
            is_default_audio_track=True,
            is_sabr=False,
        )
        s_eng_hi = MagicMock(
            itag=140,
            abr="128kbps",
            mime_type="audio/mp4",
            audio_track_name="English (US) original",
            is_default_audio_track=True,
            is_sabr=False,
        )
        s_single_lang = MagicMock(
            itag=140,
            abr="128kbps",
            mime_type="audio/mp4",
            audio_track_name=None,
            is_default_audio_track=None,
            is_sabr=False,
        )

        # Multi-language video: skips Arabic and picks highest-bitrate English original
        self.assertEqual(_filter_original_audio_streams([s_arabic_hi, s_eng_low, s_eng_hi]), [s_eng_low, s_eng_hi])
        self.assertIs(_pick_default_audio_from_query([s_arabic_hi, s_eng_low, s_eng_hi]), s_eng_hi)
        self.assertIs(_pick_audio_stream([s_arabic_hi, s_eng_low, s_eng_hi], target_kbps=128), s_eng_hi)

        # Single-language video without is_default_audio_track metadata still works unchanged
        self.assertEqual(_filter_original_audio_streams([s_single_lang]), [s_single_lang])
        self.assertIs(_pick_default_audio_from_query([s_single_lang]), s_single_lang)

    def test_batch_skips_failed_video_and_continues(self):
        from core.errors import DragonError
        from core.progress import JobContext
        from core.youtube import download_batch_videos

        logs = []

        def fake_dl(url, res, out, temp_path, ctx):
            if "22222222222" in url:
                raise DragonError("Blocked across clients")
            return f"Title_{url[-1]}", 0

        urls = [
            "https://www.youtube.com/watch?v=11111111111",
            "https://www.youtube.com/watch?v=22222222222",
            "https://www.youtube.com/watch?v=33333333333",
        ]
        with (
            patch("core.youtube.download_video_fast", side_effect=fake_dl),
            patch("core.youtube.download_video_more_res", side_effect=DragonError("webm also blocked")),
        ):
            results = download_batch_videos(urls, "720p", ctx=JobContext(log=logs.append))

        self.assertEqual(len(results), 2)
        self.assertTrue(any("Skipped 2/3" in m for m in logs))
        self.assertTrue(any("Summary: 2 downloaded, 1 skipped/failed." in m for m in logs))

    def test_batch_falls_back_to_high_quality_webm_when_fast_fails(self):
        from core.errors import DragonError
        from core.progress import JobContext
        from core.youtube import download_batch_videos

        logs = []
        with (
            patch("core.youtube.download_video_fast", side_effect=DragonError("mp4 blocked")),
            patch("core.youtube.download_video_more_res", return_value=("WebmOK", 0)) as m_webm,
        ):
            results = download_batch_videos(
                ["https://www.youtube.com/watch?v=11111111111"],
                "1080p",
                ctx=JobContext(log=logs.append),
            )
        m_webm.assert_called_once()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "WebmOK")
        self.assertTrue(any("High Quality (WebM)" in m for m in logs))

    def test_progress_reports_speed_and_eta(self):
        from core.progress import JobContext, pytube_progress

        reports = []
        cb = pytube_progress(JobContext(progress=lambda d, t, e: reports.append((d, t, e))))
        stream = MagicMock(filesize=10_000_000)
        with patch("core.progress.time.monotonic", side_effect=[100.0, 102.0]):
            cb(stream, b"x", 10_000_000)
            cb(stream, b"x", 6_000_000)
        self.assertIn("MB left", reports[0][2])
        self.assertIn("2.00 MB/s", reports[1][2])
        self.assertIn("3s left", reports[1][2])

    def test_convert_and_uptune_route_through_run_ffmpeg_with_ctx(self):
        import threading
        from core.ffmpeg_ops import convert_mp4_to_mp3, uptune_mp3
        from core.progress import JobContext

        with tempfile.TemporaryDirectory() as tmp:
            src_mp4 = Path(tmp) / "clip.mp4"
            src_mp4.write_bytes(b"mp4")
            src_mp3 = Path(tmp) / "song.mp3"
            src_mp3.write_bytes(b"mp3")
            ctx = JobContext(cancel=threading.Event())
            with patch("core.ffmpeg_ops._run_ffmpeg") as mock_run:
                convert_mp4_to_mp3(str(src_mp4), "out", False, tmp, ctx=ctx)
                uptune_mp3(str(src_mp3), tmp, ctx=ctx)
            self.assertEqual(mock_run.call_count, 2)
            self.assertIs(mock_run.call_args_list[0].kwargs["ctx"], ctx)
            self.assertIs(mock_run.call_args_list[1].kwargs["ctx"], ctx)

    def test_run_ffmpeg_hides_console_window_on_windows(self):
        import subprocess
        from core.ffmpeg_ops import _hidden_subprocess_kwargs, _run_ffmpeg

        kwargs = _hidden_subprocess_kwargs()
        if os.name == "nt":
            self.assertEqual(kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)
            self.assertIsNotNone(kwargs.get("startupinfo"))
            self.assertEqual(kwargs["startupinfo"].wShowWindow, subprocess.SW_HIDE)

        fake_stream = MagicMock()
        fake_stream.compile.return_value = ["ffmpeg", "-version"]
        fake_proc = MagicMock(returncode=0)
        fake_proc.poll.return_value = 0
        with patch("core.ffmpeg_ops.subprocess.Popen", return_value=fake_proc) as mock_popen:
            _run_ffmpeg(fake_stream, cmd="ffmpeg", ctx=None)
        if os.name == "nt":
            self.assertEqual(mock_popen.call_args.kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)
            self.assertIn("startupinfo", mock_popen.call_args.kwargs)


    def test_record_titles_from_playlist_items(self):
        from core.playlist import _record_titles_from_items

        title_map = {}
        raw = [
            {
                "playlistVideoRenderer": {
                    "videoId": "abc12345678",
                    "title": {"runs": [{"text": "Opening Theme"}]},
                }
            },
            {
                "lockupViewModel": {
                    "contentId": "xyz87654321",
                    "metadata": {
                        "lockupMetadataViewModel": {
                            "title": {"content": "Ending Theme"}
                        }
                    },
                }
            },
        ]
        _record_titles_from_items(raw, title_map)
        self.assertEqual(
            title_map,
            {"abc12345678": "Opening Theme", "xyz87654321": "Ending Theme"},
        )

    def test_walk_json_titles_finds_nested_continuation_items(self):
        from core.playlist import _walk_json_titles

        title_map = {}
        payload = {
            "onResponseReceivedActions": [
                {
                    "appendContinuationItemsAction": {
                        "continuationItems": [
                            {
                                "itemSectionRenderer": {
                                    "contents": [
                                        {
                                            "richItemRenderer": {
                                                "content": {
                                                    "playlistVideoRenderer": {
                                                        "videoId": "cont1234567",
                                                        "title": {"simpleText": "Track 101"},
                                                    }
                                                }
                                            }
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                }
            ]
        }
        _walk_json_titles(payload, title_map)
        self.assertEqual(title_map, {"cont1234567": "Track 101"})

    def test_walk_json_titles_finds_playlist_panel_video_renderer(self):
        from core.playlist import _walk_json_titles

        title_map = {}
        payload = {
            "contents": {
                "twoColumnWatchNextResults": {
                    "playlist": {
                        "playlist": {
                            "contents": [
                                {
                                    "playlistPanelVideoRenderer": {
                                        "videoId": "panel123456",
                                        "title": {"simpleText": "Track 250"},
                                    }
                                }
                            ]
                        }
                    }
                }
            }
        }
        _walk_json_titles(payload, title_map)
        self.assertEqual(title_map, {"panel123456": "Track 250"})

    def test_bookmarks_crud_and_title_upgrade(self):
        from core.bookmarks import add_bookmarks, clear_bookmarks, read_bookmarks, remove_bookmarks

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bookmarks.json"
            self.assertEqual(read_bookmarks(path), [])
            url = "https://www.youtube.com/watch?v=bm123456789"
            added, items = add_bookmarks(path, [{"url": url, "title": url}])
            self.assertEqual(added, 1)
            self.assertEqual(items[0]["title"], url)
            # Adding same URL with real title upgrades placeholder without duplicating
            added2, items2 = add_bookmarks(path, [{"url": url, "title": "Real Title"}])
            self.assertEqual(added2, 0)
            self.assertEqual(len(items2), 1)
            self.assertEqual(items2[0]["title"], "Real Title")
            removed, remaining = remove_bookmarks(path, [url])
            self.assertEqual(removed, 1)
            self.assertEqual(remaining, [])
            add_bookmarks(path, [{"url": url, "title": "Again"}])
            clear_bookmarks(path)
            self.assertEqual(read_bookmarks(path), [])

    def test_pick_best_video_stream_falls_back_to_lower_or_progressive(self):
        from core.youtube import _pick_best_video_stream

        # Case 1: 1080p missing, 480p adaptive mp4 + only_audio exists
        mp4_480 = MagicMock(resolution="480p")
        mp4_360 = MagicMock(resolution="360p")
        audio_webm = MagicMock(abr="128kbps")

        def filter_adaptive(**kwargs):
            res = MagicMock()
            if kwargs.get("resolution") == "1080p" or kwargs.get("mime_type") == "audio/mp4":
                res.first.return_value = None
                return res
            if kwargs.get("only_audio"):
                res.order_by.return_value.desc.return_value.first.return_value = audio_webm
                return res
            if kwargs.get("mime_type") == "video/mp4":
                res.__iter__.return_value = iter([mp4_360, mp4_480])
                return res
            res.__iter__.return_value = iter([])
            return res

        yt = MagicMock()
        yt.streams.filter.side_effect = filter_adaptive
        v, a, desc = _pick_best_video_stream(yt, "1080p")
        self.assertIs(v, mp4_480)
        self.assertIs(a, audio_webm)
        self.assertIn("480p", desc)

        # Case 2: No adaptive streams at all -> progressive MP4
        prog = MagicMock(resolution="360p")

        def filter_prog(**kwargs):
            res = MagicMock()
            res.first.return_value = None
            res.order_by.return_value.desc.return_value.first.return_value = (
                prog if kwargs.get("progressive") else None
            )
            res.__iter__.return_value = iter([])
            return res

        yt2 = MagicMock()
        yt2.streams.filter.side_effect = filter_prog
        v2, a2, desc2 = _pick_best_video_stream(yt2, "1080p")
        self.assertIs(v2, prog)
        self.assertIsNone(a2)
        self.assertIn("progressive", desc2)

        # Case 3: 1080p missing; 480p mp4 AND 720p webm exist -> must pick 720p webm first
        webm_720 = MagicMock(resolution="720p")

        def filter_res_priority(**kwargs):
            res = MagicMock()
            if kwargs.get("resolution") == "1080p" or kwargs.get("mime_type") == "audio/mp4":
                res.first.return_value = None
                return res
            if kwargs.get("only_audio"):
                res.order_by.return_value.desc.return_value.first.return_value = audio_webm
                return res
            if kwargs.get("mime_type") == "video/mp4":
                res.__iter__.return_value = iter([mp4_480])
                return res
            if kwargs.get("mime_type") == "video/webm":
                res.__iter__.return_value = iter([webm_720])
                return res
            res.__iter__.return_value = iter([])
            return res

        yt3 = MagicMock()
        yt3.streams.filter.side_effect = filter_res_priority
        v3, a3, desc3 = _pick_best_video_stream(yt3, "1080p")
        self.assertIs(v3, webm_720)
        self.assertIs(a3, audio_webm)
        self.assertIn("720p", desc3)


if __name__ == "__main__":
    unittest.main()
