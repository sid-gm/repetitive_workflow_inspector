#!/usr/bin/env python3
"""
Workflow Session Recorder for macOS
Records mouse clicks, clipboard changes, app switches, and Cmd+C/V events
to a timestamped JSONL file for later analysis.
"""

import json
import os
import sys
import time
import datetime
import threading
import subprocess
from pathlib import Path

# ── Accessibility permission check ──────────────────────────────────────────
def check_accessibility():
    """Return True if this process has Accessibility access."""
    script = 'tell application "System Events" to return name of first process whose frontmost is true'
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True
    )
    return result.returncode == 0

# ── pynput import with graceful failure ──────────────────────────────────────
try:
    from pynput import mouse, keyboard
    from pynput.keyboard import Key, KeyCode
except ImportError:
    print("❌  pynput not found. Run ./start.sh to install dependencies.")
    sys.exit(1)

# ── Config ───────────────────────────────────────────────────────────────────
SESSIONS_DIR = Path(__file__).parent / "sessions"
POLL_INTERVAL = 0.5   # seconds between app/clipboard polls

# ── State ────────────────────────────────────────────────────────────────────
session_start = datetime.datetime.now()
session_file  = SESSIONS_DIR / f"session_{session_start.strftime('%Y-%m-%d_%H-%M')}.jsonl"
events        = []
events_lock   = threading.Lock()

_current_app   = {"name": "", "window": ""}
_last_clipboard = {"content": None}
_cmd_held      = {"left": False, "right": False}

# ── Helpers ──────────────────────────────────────────────────────────────────
def ts() -> str:
    return datetime.datetime.now().isoformat(timespec="milliseconds")

def log_event(event: dict):
    event.setdefault("timestamp", ts())
    with events_lock:
        events.append(event)
    with open(session_file, "a") as f:
        f.write(json.dumps(event) + "\n")

def get_active_app() -> dict:
    """Return {name, window} of the frontmost app via osascript."""
    script = '''
    tell application "System Events"
        set frontApp to first application process whose frontmost is true
        set appName to name of frontApp
    end tell
    set winTitle to ""
    try
        tell application appName
            set winTitle to name of front window
        end tell
    end try
    return appName & "|" & winTitle
    '''
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True, timeout=2
    )
    if result.returncode == 0:
        parts = result.stdout.strip().split("|", 1)
        return {"name": parts[0], "window": parts[1] if len(parts) > 1 else ""}
    return {"name": "unknown", "window": ""}

def get_clipboard() -> str | None:
    """Return current clipboard text content, or None."""
    result = subprocess.run(
        ["pbpaste"], capture_output=True, text=True, timeout=1
    )
    if result.returncode == 0:
        return result.stdout
    return None

# ── Mouse listener ───────────────────────────────────────────────────────────
def on_click(x, y, button, pressed):
    if pressed:
        log_event({
            "type":   "click",
            "x":      x,
            "y":      y,
            "button": str(button),
            "app":    _current_app["name"],
            "window": _current_app["window"],
        })

# ── Keyboard listener ────────────────────────────────────────────────────────
def on_press(key):
    # Track Cmd key state
    if key in (Key.cmd, Key.cmd_r, Key.cmd_l):
        _cmd_held["left"] = True
        return

    if _cmd_held["left"]:
        char = None
        if hasattr(key, "char"):
            char = key.char
        if char == "c":
            log_event({
                "type":   "copy",
                "app":    _current_app["name"],
                "window": _current_app["window"],
            })
        elif char == "v":
            log_event({
                "type":   "paste",
                "app":    _current_app["name"],
                "window": _current_app["window"],
            })

def on_release(key):
    if key in (Key.cmd, Key.cmd_r, Key.cmd_l):
        _cmd_held["left"] = False

# ── Polling thread ───────────────────────────────────────────────────────────
def poll_loop(stop_event: threading.Event):
    """Poll app focus and clipboard every POLL_INTERVAL seconds."""
    while not stop_event.is_set():
        # ── Active app ──
        try:
            app = get_active_app()
            if app["name"] != _current_app["name"] or app["window"] != _current_app["window"]:
                prev_app = _current_app["name"]
                _current_app["name"]   = app["name"]
                _current_app["window"] = app["window"]
                log_event({
                    "type":       "app_switch",
                    "from_app":   prev_app,
                    "to_app":     app["name"],
                    "window":     app["window"],
                })
        except Exception:
            pass

        # ── Clipboard ──
        try:
            content = get_clipboard()
            if content is not None and content != _last_clipboard["content"]:
                _last_clipboard["content"] = content
                log_event({
                    "type":    "clipboard_change",
                    "content": content[:2000],   # cap at 2 KB per snapshot
                    "app":     _current_app["name"],
                })
        except Exception:
            pass

        stop_event.wait(POLL_INTERVAL)

# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    print()
    print("  ╔══════════════════════════════════════════╗")
    print("  ║   Workflow Recorder  •  macOS            ║")
    print("  ╚══════════════════════════════════════════╝")
    print()

    # Accessibility check
    if not check_accessibility():
        print("  ⚠️  Accessibility permission required.")
        print()
        print("  Please go to:")
        print("  System Settings › Privacy & Security › Accessibility")
        print("  and enable your Terminal (or iTerm / Warp).")
        print()
        print("  Then re-run this script.")
        sys.exit(1)

    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"  📁  Logging to: {session_file.name}")
    print(f"  🕐  Started at: {session_start.strftime('%H:%M:%S')}")
    print()
    print("  Recording… Press Ctrl+C to stop.")
    print()

    # Seed current app + clipboard state
    try:
        app = get_active_app()
        _current_app["name"]   = app["name"]
        _current_app["window"] = app["window"]
    except Exception:
        pass
    _last_clipboard["content"] = get_clipboard()

    # Log session start
    log_event({"type": "session_start", "file": str(session_file)})

    stop_event = threading.Event()

    # Start polling thread
    poll_thread = threading.Thread(target=poll_loop, args=(stop_event,), daemon=True)
    poll_thread.start()

    # Start listeners
    mouse_listener    = mouse.Listener(on_click=on_click)
    keyboard_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    mouse_listener.start()
    keyboard_listener.start()

    try:
        while True:
            with events_lock:
                count = len(events)
            elapsed = (datetime.datetime.now() - session_start).seconds
            mins, secs = divmod(elapsed, 60)
            print(
                f"\r  ⏺  {mins:02d}:{secs:02d}  |  {count} events logged   ",
                end="", flush=True
            )
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n")

    # Graceful shutdown
    stop_event.set()
    mouse_listener.stop()
    keyboard_listener.stop()
    log_event({"type": "session_end"})

    # Summary
    duration = datetime.datetime.now() - session_start
    with events_lock:
        total = len(events)
        clipboard_snaps = sum(1 for e in events if e["type"] == "clipboard_change")
        copies  = sum(1 for e in events if e["type"] == "copy")
        pastes  = sum(1 for e in events if e["type"] == "paste")
        clicks  = sum(1 for e in events if e["type"] == "click")
        switches = sum(1 for e in events if e["type"] == "app_switch")

    mins, secs = divmod(int(duration.total_seconds()), 60)
    print("  ┌─────────────────────────────────────────┐")
    print("  │           Session Summary               │")
    print("  ├─────────────────────────────────────────┤")
    print(f"  │  Duration        {mins:02d}m {secs:02d}s               │")
    print(f"  │  Total events    {total:<5}                   │")
    print(f"  │  Mouse clicks    {clicks:<5}                   │")
    print(f"  │  Copies          {copies:<5}                   │")
    print(f"  │  Pastes          {pastes:<5}                   │")
    print(f"  │  App switches    {switches:<5}                   │")
    print(f"  │  Clipboard snaps {clipboard_snaps:<5}                   │")
    print("  └─────────────────────────────────────────┘")
    print()
    print(f"  📄  Log saved: {session_file}")
    print()
    print(f"  Run analysis with:")
    print(f"  python3 analyze.py {session_file}")
    print()

if __name__ == "__main__":
    main()
