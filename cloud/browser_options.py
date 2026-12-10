"""User-facing options for the dedicated cloud browser.

`main_cloud` resolves the configured browser channel before Playwright starts;
the GUI exposes it through ok-script's global "Cloud Browser" config page.
"""

import json
import os

from ok import ConfigOption, Icon

CONFIG_NAME = "Cloud Browser"
CONFIG_FOLDER = "configs/cloud"
BROWSER_CHANNEL = "Browser Channel"
CHANNELS = ("Microsoft Edge", "Google Chrome")
# Value stored in configs/cloud/Cloud Browser.json -> Playwright channel.
CHANNEL_ALIASES = {
    "Microsoft Edge": "msedge",
    "Google Chrome": "chrome",
    "msedge": "msedge",
    "chrome": "chrome",
}


def create_cloud_browser_options():
    """ConfigOption rendered by ok-script's settings page (drop-down + description)."""
    return ConfigOption(
        CONFIG_NAME,
        default={BROWSER_CHANNEL: CHANNELS[0]},
        config_type={
            BROWSER_CHANNEL: {"type": "drop_down", "options": list(CHANNELS)},
        },
        config_description={
            BROWSER_CHANNEL: "云游戏专用浏览器使用的浏览器内核，选择本机已安装的那个。",
        },
        icon=Icon.APPLICATION,
    )


def normalize_channel(value):
    """Playwright channel for a saved label; 'msedge' whenever unrecognized."""
    return CHANNEL_ALIASES.get(value) or CHANNEL_ALIASES[CHANNELS[0]]


def resolve_browser_channel(folder=CONFIG_FOLDER):
    """Playwright channel from the saved config; 'msedge' whenever unavailable.

    Reads configs/cloud/Cloud Browser.json directly so both the launcher
    process (before ok-script init) and tests can call it without a GUI.
    """
    try:
        with open(os.path.join(folder, f"{CONFIG_NAME}.json"), encoding="utf-8-sig") as file:
            value = json.load(file).get(BROWSER_CHANNEL)
    except (OSError, ValueError):
        return normalize_channel(None)
    return normalize_channel(value)
