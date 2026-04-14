#!/usr/bin/env python3
"""
Debug script to figure out HOW your earbuds send media key events.
Run this, then tap your earbuds and see which method detects the events.
"""

import subprocess
import threading
import time
import os

def test_pynput():
    """Test 1: pynput keyboard listener"""
    print("\n  [TEST 1] pynput keyboard listener...")
    try:
        from pynput import keyboard

        def on_press(key):
            print(f"    ✓ pynput detected KEY PRESS: {key}")

        def on_release(key):
            pass

        listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        listener.start()
        return listener
    except Exception as e:
        print(f"    ✗ pynput failed: {e}")
        return None


def test_evdev():
    """Test 2: evdev (raw input device) listener"""
    print("\n  [TEST 2] evdev raw input devices...")
    try:
        import evdev

        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
        if not devices:
            print("    ✗ No input devices found (may need sudo)")
            return []

        print(f"    Found {len(devices)} input devices:")
        for d in devices:
            caps = d.capabilities(verbose=True)
            has_keys = any("KEY" in str(c) or "EV_KEY" in str(c) for c in caps)
            print(f"      - {d.path}: {d.name} {'[has keys]' if has_keys else ''}")

        # Listen on all devices that have key capabilities
        threads = []
        for dev in devices:
            def listen(device=dev):
                try:
                    for event in device.read_loop():
                        if event.type == 1:  # EV_KEY
                            import evdev.ecodes as e
                            key_name = e.KEY.get(event.code, f"unknown({event.code})")
                            state = {0: "UP", 1: "DOWN", 2: "HOLD"}.get(event.value, "?")
                            print(f"    ✓ evdev [{device.name}] key: {key_name} ({state})")
                except Exception:
                    pass

            t = threading.Thread(target=listen, daemon=True)
            t.start()
            threads.append(t)

        return threads
    except PermissionError:
        print("    ✗ Permission denied - try running with: sudo python3 debug_keys.py")
        return []
    except Exception as e:
        print(f"    ✗ evdev failed: {e}")
        return []


def test_dbus_mpris():
    """Test 3: D-Bus MPRIS media player events"""
    print("\n  [TEST 3] D-Bus MPRIS media signals...")
    try:
        import subprocess
        proc = subprocess.Popen(
            ["dbus-monitor", "--session",
             "interface='org.mpris.MediaPlayer2.Player'"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        def read_output():
            for line in proc.stdout:
                line = line.strip()
                if "PlayPause" in line or "Next" in line or "Previous" in line or "Play" in line or "Stop" in line:
                    print(f"    ✓ D-Bus MPRIS signal: {line}")

        t = threading.Thread(target=read_output, daemon=True)
        t.start()
        return proc
    except Exception as e:
        print(f"    ✗ D-Bus monitoring failed: {e}")
        return None


def test_dbus_general():
    """Test 4: General D-Bus signals for media keys"""
    print("\n  [TEST 4] D-Bus general media key signals...")
    try:
        proc = subprocess.Popen(
            ["dbus-monitor", "--session",
             "interface='org.gnome.SettingsDaemon.MediaKeys'"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        def read_output():
            for line in proc.stdout:
                line = line.strip()
                if "MediaKey" in line or "media" in line.lower() or "key" in line.lower():
                    print(f"    ✓ D-Bus MediaKeys signal: {line}")

        t = threading.Thread(target=read_output, daemon=True)
        t.start()
        return proc
    except Exception as e:
        print(f"    ✗ D-Bus general monitoring failed: {e}")
        return None


def check_bluetooth():
    """Check connected Bluetooth devices"""
    print("\n  [CHECK] Bluetooth devices:")
    try:
        result = subprocess.run(
            ["bluetoothctl", "devices", "Connected"],
            capture_output=True, text=True, timeout=5,
        )
        if result.stdout.strip():
            for line in result.stdout.strip().split("\n"):
                print(f"    {line}")
        else:
            # fallback for older bluetoothctl
            result = subprocess.run(
                ["bluetoothctl", "info"],
                capture_output=True, text=True, timeout=5,
            )
            connected = "Connected: yes" in result.stdout
            if connected:
                for line in result.stdout.split("\n"):
                    if "Name:" in line or "Connected:" in line:
                        print(f"    {line.strip()}")
            else:
                print("    ⚠ No Bluetooth device seems connected!")
                print("    Make sure your earbuds are paired and connected.")
    except FileNotFoundError:
        print("    ⚠ bluetoothctl not found")
    except Exception as e:
        print(f"    ⚠ Could not check: {e}")


def check_session_type():
    """Check if running X11 or Wayland"""
    session = os.environ.get("XDG_SESSION_TYPE", "unknown")
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "unknown")
    print(f"\n  [CHECK] Session: {session}, Desktop: {desktop}")
    if session == "wayland":
        print("    ⚠ Wayland detected! pynput may NOT work for key simulation.")
        print("    Consider switching to X11 session or using evdev approach.")


def main():
    print()
    print("  ╔══════════════════════════════════════════════╗")
    print("  ║     🔍 Earbuds Debug - Key Event Detector    ║")
    print("  ╚══════════════════════════════════════════════╝")

    check_session_type()
    check_bluetooth()

    print("\n  Starting all listeners... tap your earbuds now!")
    print("  (Press Ctrl+C to stop)\n")
    print("  " + "=" * 50)

    pynput_listener = test_pynput()
    evdev_threads = test_evdev()
    dbus_proc1 = test_dbus_mpris()
    dbus_proc2 = test_dbus_general()

    print("\n  " + "=" * 50)
    print("  👆 Now TAP your earbuds and watch which test detects it!")
    print("  " + "=" * 50)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\n  Done! Check which tests showed ✓ above.")
        print("  If only evdev detected events → need sudo or evdev-based approach")
        print("  If only D-Bus detected events → need D-Bus-based approach")
        print("  If nothing detected → earbuds may send AVRCP commands differently")
        if pynput_listener:
            pynput_listener.stop()
        if dbus_proc1:
            dbus_proc1.terminate()
        if dbus_proc2:
            dbus_proc2.terminate()


if __name__ == "__main__":
    main()
