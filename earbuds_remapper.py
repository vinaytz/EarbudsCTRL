#!/usr/bin/env python3
"""
Earbuds to Controller - Remap earbuds media keys to keyboard actions.

Registers a fake MPRIS media player on D-Bus to intercept media commands
from Bluetooth earbuds, then simulates keyboard key presses using
xdotool/ydotool (works on both X11 and Wayland).
"""

import json
import os
import sys
import shutil
import subprocess

import dbus
import dbus.service
import dbus.mainloop.glib
from gi.repository import GLib

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# Map friendly config names -> xdotool key names
XDOTOOL_KEY_MAP = {
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "enter": "Return", "space": "space",
    "page_up": "Page_Up", "page_down": "Page_Down",
    "home": "Home", "end": "End", "tab": "Tab",
    "escape": "Escape", "backspace": "BackSpace", "delete": "Delete",
    "f5": "F5", "f11": "F11",
}

# Map friendly config names -> ydotool keycodes (evdev codes)
YDOTOOL_KEY_MAP = {
    "up": "103", "down": "108", "left": "105", "right": "106",
    "enter": "28", "space": "57",
    "page_up": "104", "page_down": "109",
    "home": "102", "end": "107", "tab": "15",
    "escape": "1", "backspace": "14", "delete": "111",
    "f5": "63", "f11": "87",
}


def detect_key_backend():
    """Find the best available key simulation tool."""
    if shutil.which("xdotool"):
        return "xdotool"
    if shutil.which("ydotool"):
        return "ydotool"
    return None


def simulate_key(key_name, backend):
    """Simulate a keyboard key press using the detected backend."""
    if backend == "xdotool":
        xkey = XDOTOOL_KEY_MAP.get(key_name, key_name)
        subprocess.Popen(
            ["xdotool", "key", "--clearmodifiers", xkey],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    elif backend == "ydotool":
        ykey = YDOTOOL_KEY_MAP.get(key_name)
        if ykey:
            # key down then key up
            subprocess.Popen(
                ["ydotool", "key", f"{ykey}:1", f"{ykey}:0"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )


# ─── MPRIS2 D-Bus Service ─────────────────────────────────────────────

MPRIS_BUS_NAME = "org.mpris.MediaPlayer2.EarbudsController"
MPRIS_OBJECT_PATH = "/org/mpris/MediaPlayer2"
MPRIS_IFACE = "org.mpris.MediaPlayer2"
MPRIS_PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"


class FakeMPRISPlayer(dbus.service.Object):
    """
    A fake MPRIS2 media player that intercepts PlayPause/Next/Previous
    commands from the desktop environment and remaps them to keyboard keys.
    """

    def __init__(self, bus, mappings, backend):
        self.mappings = mappings
        self.backend = backend
        bus_name = dbus.service.BusName(MPRIS_BUS_NAME, bus=bus)
        super().__init__(bus_name, MPRIS_OBJECT_PATH)

    # ── org.mpris.MediaPlayer2.Player methods ──

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def PlayPause(self):
        self._handle("play_pause", "PlayPause")

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def Play(self):
        self._handle("play_pause", "Play")

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def Pause(self):
        self._handle("play_pause", "Pause")

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def Next(self):
        self._handle("next_track", "Next")

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def Previous(self):
        self._handle("prev_track", "Previous")

    @dbus.service.method(MPRIS_PLAYER_IFACE)
    def Stop(self):
        self._handle("play_pause", "Stop")

    # ── org.mpris.MediaPlayer2 root methods/properties ──

    @dbus.service.method(MPRIS_IFACE)
    def Raise(self):
        pass

    @dbus.service.method(MPRIS_IFACE)
    def Quit(self):
        pass

    # ── Properties (required for MPRIS2 compliance) ──

    @dbus.service.method(dbus.PROPERTIES_IFACE,
                         in_signature="ss", out_signature="v")
    def Get(self, interface, prop):
        return self.GetAll(interface).get(prop, "")

    @dbus.service.method(dbus.PROPERTIES_IFACE,
                         in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        if interface == MPRIS_IFACE:
            return {
                "CanQuit": False,
                "CanRaise": False,
                "HasTrackList": False,
                "Identity": "Earbuds Controller",
                "DesktopEntry": "earbuds-controller",
                "SupportedUriSchemes": dbus.Array([], signature="s"),
                "SupportedMimeTypes": dbus.Array([], signature="s"),
            }
        elif interface == MPRIS_PLAYER_IFACE:
            return {
                "PlaybackStatus": "Playing",  # Pretend we're playing
                "Rate": 1.0,
                "MinimumRate": 1.0,
                "MaximumRate": 1.0,
                "Volume": 1.0,
                "Position": dbus.Int64(0),
                "CanGoNext": True,
                "CanGoPrevious": True,
                "CanPlay": True,
                "CanPause": True,
                "CanSeek": False,
                "CanControl": True,
            }
        return {}

    @dbus.service.method(dbus.PROPERTIES_IFACE, in_signature="ssv")
    def Set(self, interface, prop, value):
        pass

    @dbus.service.signal(dbus.PROPERTIES_IFACE, signature="sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalidated):
        pass

    # ── Internal ──

    def _handle(self, action, signal_name):
        key = self.mappings.get(action)
        if key:
            print(f"  🎧 [{signal_name}] → pressing '{key}'")
            simulate_key(key, self.backend)
        else:
            print(f"  🎧 [{signal_name}] (no mapping for {action})")


# ─── Config & Profiles ────────────────────────────────────────────────

def load_config(profile_name=None):
    """Load key mappings from config.json."""
    try:
        with open(CONFIG_PATH, "r") as f:
            config = json.load(f)
    except FileNotFoundError:
        print(f"  [!] Config not found at {CONFIG_PATH}, using defaults")
        return {"play_pause": "right", "next_track": "down", "prev_track": "up"}, "slides", {}
    except json.JSONDecodeError as e:
        print(f"  [!] Invalid config JSON: {e}")
        sys.exit(1)

    profiles = config.get("profiles", {})
    active = profile_name or config.get("active_profile", "slides")

    if active in profiles:
        mappings = profiles[active]
    else:
        mappings = config.get("mappings", {})

    return mappings, active, profiles


def print_banner():
    print()
    print("  ╔══════════════════════════════════════════╗")
    print("  ║      🎧 Earbuds → Controller 🎮         ║")
    print("  ║   Remap earbuds media keys to anything   ║")
    print("  ╚══════════════════════════════════════════╝")


def start_remapper(profile_name=None):
    """Start the D-Bus MPRIS fake player."""
    backend = detect_key_backend()
    if not backend:
        print("  [!] No key simulation tool found!")
        print("  Install one of: xdotool, ydotool")
        print("    sudo apt install xdotool")
        sys.exit(1)

    mappings, active_profile, profiles = load_config(profile_name)

    print_banner()
    print(f"\n  Backend: {backend}")
    print(f"  Profile: {active_profile}")
    for action, key in mappings.items():
        print(f"    {action} → {key}")

    print(f"\n  Remapping is ACTIVE — tap your earbuds!")
    print("  Press Ctrl+C to stop.\n")

    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()

    player = FakeMPRISPlayer(bus, mappings, backend)

    loop = GLib.MainLoop()
    try:
        loop.run()
    except KeyboardInterrupt:
        print("\n  Bye! Earbuds controls restored to normal.")


def interactive_menu():
    """Show profile selection menu."""
    _, current, profiles = load_config()

    print_banner()
    print("\n  Available profiles:")
    profile_list = list(profiles.keys())
    for i, name in enumerate(profile_list, 1):
        marker = " (active)" if name == current else ""
        print(f"    {i}. {name}{marker}")
        for action, key in profiles[name].items():
            print(f"       {action} → {key}")

    print(f"\n    0. Start with current profile ({current})")
    print()

    try:
        choice = input("  Select profile [0]: ").strip()
        if choice == "" or choice == "0":
            start_remapper()
        elif choice.isdigit() and 1 <= int(choice) <= len(profile_list):
            start_remapper(profile_list[int(choice) - 1])
        else:
            print("  Invalid choice, using current profile.")
            start_remapper()
    except (EOFError, KeyboardInterrupt):
        print("\n  Cancelled.")
        sys.exit(0)


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] in ("--help", "-h"):
            print("Usage: python3 earbuds_remapper.py [--profile NAME] [--list]")
            print()
            print("Options:")
            print("  --profile NAME   Start with the specified profile")
            print("  --list           List available profiles and exit")
            print("  --help, -h       Show this help message")
            sys.exit(0)

        elif sys.argv[1] == "--list":
            with open(CONFIG_PATH, "r") as f:
                config = json.load(f)
            print("\nAvailable profiles:")
            for name, mappings in config.get("profiles", {}).items():
                active = " (active)" if name == config.get("active_profile") else ""
                print(f"  {name}{active}:")
                for action, key in mappings.items():
                    print(f"    {action} → {key}")
            sys.exit(0)

        elif sys.argv[1] == "--profile" and len(sys.argv) > 2:
            start_remapper(sys.argv[2])
        else:
            print(f"Unknown argument: {sys.argv[1]}")
            sys.exit(1)
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
