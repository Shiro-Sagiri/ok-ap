"""Cloud browser channel selection: GUI option, storage, and launcher wiring."""

import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from cloud import browser, browser_options
from main_cloud import main

CLOUD_TEST = os.environ.get("OK_AP_CLOUD_TEST") == "1"


@contextmanager
def temp_dir():
    """TemporaryDirectory that tolerates this sandbox blocking top-level rmdir."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        yield tmp


def write_channel_config(folder, value):
    """Persist a channel the way the GUI would, under <folder>/configs/cloud."""
    target = Path(folder) / "configs" / "cloud"
    target.mkdir(parents=True)
    (target / f"{browser_options.CONFIG_NAME}.json").write_text(
        json.dumps({browser_options.BROWSER_CHANNEL: value}), encoding="utf-8"
    )
    return target


class BrowserOptionsTests(unittest.TestCase):
    def test_option_is_a_gui_drop_down_with_translated_description(self):
        option = browser_options.create_cloud_browser_options()
        self.assertEqual(option.name, browser_options.CONFIG_NAME)
        self.assertEqual(option.default_config, {browser_options.BROWSER_CHANNEL: "Microsoft Edge"})
        self.assertEqual(
            option.config_type,
            {
                browser_options.BROWSER_CHANNEL: {
                    "type": "drop_down",
                    "options": ["Microsoft Edge", "Google Chrome"],
                }
            },
        )
        self.assertIn(browser_options.BROWSER_CHANNEL, option.config_description)

    def test_normalize_channel_maps_labels_and_legacy_values(self):
        self.assertEqual(browser_options.normalize_channel("Microsoft Edge"), "msedge")
        self.assertEqual(browser_options.normalize_channel("Google Chrome"), "chrome")
        self.assertEqual(browser_options.normalize_channel("msedge"), "msedge")
        self.assertEqual(browser_options.normalize_channel("chrome"), "chrome")
        self.assertEqual(browser_options.normalize_channel("firefox"), "msedge")
        self.assertEqual(browser_options.normalize_channel(None), "msedge")

    def test_resolve_defaults_when_config_is_missing(self):
        with temp_dir() as tmp:
            self.assertEqual(browser_options.resolve_browser_channel(tmp), "msedge")

    @unittest.skipUnless(CLOUD_TEST, "requires a writable temp dir (sandboxed CI denies nested writes)")
    def test_resolve_reads_the_saved_channel_from_disk(self):
        for value, expected in [("Google Chrome", "chrome"), ("chrome", "chrome"), ("firefox", "msedge")]:
            with self.subTest(value=value), temp_dir() as tmp:
                folder = write_channel_config(tmp, value)
                self.assertEqual(browser_options.resolve_browser_channel(folder), expected)


class BrowserSessionChannelTests(unittest.TestCase):
    def test_session_launches_the_configured_channel(self):
        session = browser.BrowserSession(".", channel="chrome")
        self.addCleanup(session.close)
        self.assertEqual(session.channel, "chrome")

    def test_fallback_relaunches_with_edge_after_a_channel_failure(self):
        from playwright.async_api import Error as PlaywrightError

        session = browser.BrowserSession(".", channel="chrome")
        self.addCleanup(session.close)
        failed = []

        def fake_run(coro, timeout=None, **_):
            if not failed:
                failed.append(True)
                coro.close()
                raise PlaywrightError("Executable doesn't exist")
            coro.close()
            return None

        with patch.object(session, "_run", side_effect=fake_run):
            session.start_browser()
        self.assertEqual(session.channel, "msedge")

    def test_fallback_keeps_raising_when_edge_itself_fails(self):
        from playwright.async_api import Error as PlaywrightError

        session = browser.BrowserSession(".", channel="chrome")
        self.addCleanup(session.close)
        with patch.object(session, "_run", side_effect=PlaywrightError("boom")):
            with self.assertRaises(PlaywrightError):
                session.start_browser()
        self.assertEqual(session.channel, "msedge")


class MainCloudChannelTests(unittest.TestCase):
    def test_main_passes_the_resolved_channel_to_the_session(self):
        for channel in ["chrome", "msedge"]:
            with self.subTest(channel=channel), temp_dir() as tmp:
                with (
                    patch("sys.argv", ["main_cloud.py", "--check", "--profile", tmp]),
                    patch("main_cloud.os.chdir"),
                    patch("main_cloud.ctypes.windll.user32.SetProcessDpiAwarenessContext"),
                    patch("cloud.browser_options.resolve_browser_channel", return_value=channel),
                    patch.object(browser, "BrowserSession", autospec=True) as create,
                    patch("cloud.launcher.check"),
                ):
                    main()
                    create.assert_called_once_with(Path(tmp).resolve(), channel=channel)


if __name__ == "__main__":
    unittest.main()
