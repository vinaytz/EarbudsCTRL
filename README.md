# 🎧 Earbuds to Controller

Remap your Bluetooth earbuds' media controls (play/pause, next/prev track) to keyboard actions on your Linux laptop. Perfect for controlling presentation slides, scrolling documents, or any custom key mapping.

## How It Works

Your earbuds send **media key events** over Bluetooth → this script **intercepts** them → **simulates** the keyboard key you configured (e.g., arrow keys).

| Earbuds Gesture      | Media Event   | Default Action (slides profile) |
|----------------------|---------------|---------------------------------|
| Single tap           | Play/Pause    | → Right arrow (next slide)      |
| Double tap (or next) | Next Track    | → Down arrow                    |
| Triple tap (or prev) | Previous Track| → Up arrow                      |

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** On some Linux distros, you may need to install `python3-xlib` as well:
> ```bash
> sudo apt install python3-xlib
> ```

### 2. Connect your earbuds via Bluetooth

Make sure your earbuds are paired and connected to your laptop.

### 3. Run the remapper

```bash
python3 earbuds_remapper.py
```

This opens an interactive menu where you can pick a profile. Or start directly with a profile:

```bash
python3 earbuds_remapper.py --profile slides
```

### 4. Touch your earbuds to test!

You should see log output confirming each remap.

## Profiles

Pre-configured profiles in `config.json`:

- **slides** — Right/Up/Down arrows (for Google Slides, PowerPoint, etc.)
- **scroll** — Space/PageDown/PageUp (for scrolling documents)
- **arrow_keys** — Enter/Right/Left arrows

List all profiles:
```bash
python3 earbuds_remapper.py --list
```

## Custom Mappings

Edit `config.json` to create your own profiles:

```json
{
    "profiles": {
        "my_custom": {
            "play_pause": "space",
            "next_track": "down",
            "prev_track": "up"
        }
    },
    "active_profile": "my_custom"
}
```

### Supported key names

`up`, `down`, `left`, `right`, `enter`, `space`, `page_up`, `page_down`, `home`, `end`, `tab`, `escape`, `backspace`, `delete`, `f5`, `f11`, or any single character like `a`, `1`, etc.

## Troubleshooting

- **Media keys not detected?** Some earbuds send different key codes. Run the script and check if any output appears when you tap your earbuds.
- **Keys not simulated?** On Wayland (e.g., Ubuntu 22.04+), `pynput` may need X11. Try running with `XDG_SESSION_TYPE=x11` or switch to an X11 session.
- **Permission issues?** You may need to add your user to the `input` group:
  ```bash
  sudo usermod -aG input $USER
  ```
  Then log out and back in.

## Stop

Press `Ctrl+C` to stop the remapper. Your earbuds controls go back to normal immediately.
# EarbudsCTRL
