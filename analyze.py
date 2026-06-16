#!/usr/bin/env python3
"""
Workflow Session Analyzer
Usage: python3 analyze.py sessions/session_YYYY-MM-DD_HH-MM.jsonl
"""

import json
import sys
import datetime
from collections import defaultdict, Counter
from pathlib import Path


# ── Load session ──────────────────────────────────────────────────────────────
def load_session(path: str) -> list[dict]:
    events = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return events


# ── Helpers ───────────────────────────────────────────────────────────────────
def fmt_ts(iso: str) -> str:
    try:
        dt = datetime.datetime.fromisoformat(iso)
        return dt.strftime("%H:%M:%S")
    except Exception:
        return iso


def duration_str(events: list[dict]) -> str:
    timestamps = [e["timestamp"] for e in events if "timestamp" in e]
    if len(timestamps) < 2:
        return "unknown"
    t0 = datetime.datetime.fromisoformat(timestamps[0])
    t1 = datetime.datetime.fromisoformat(timestamps[-1])
    secs = int((t1 - t0).total_seconds())
    mins, s = divmod(secs, 60)
    return f"{mins}m {s:02d}s"


def truncate(text: str, max_len: int = 60) -> str:
    text = text.replace("\n", " ").replace("\r", "")
    return text[:max_len] + "…" if len(text) > max_len else text


# ── Analysis sections ─────────────────────────────────────────────────────────
def section(title: str):
    width = 60
    print()
    print("  " + "─" * width)
    print(f"  {title.upper()}")
    print("  " + "─" * width)


def print_timeline(events: list[dict]):
    section("Timeline by App")
    current_app = None
    app_events  = []

    def flush_app():
        if current_app and app_events:
            t0 = fmt_ts(app_events[0].get("timestamp", ""))
            t1 = fmt_ts(app_events[-1].get("timestamp", ""))
            print(f"\n  📱  {current_app}  ({t0} → {t1})")
            type_counts = Counter(e["type"] for e in app_events)
            for etype, cnt in sorted(type_counts.items()):
                label = {"click": "🖱  clicks", "copy": "📋 copies",
                         "paste": "📌 pastes", "clipboard_change": "📋 clipboard"}.get(etype, etype)
                print(f"       {label}: {cnt}")

    for e in events:
        etype = e.get("type")
        if etype == "app_switch":
            flush_app()
            current_app = e.get("to_app", "unknown")
            win = e.get("window", "")
            label = f"{current_app}"
            if win:
                label += f"  [{truncate(win, 40)}]"
            current_app = label
            app_events  = []
        elif etype not in ("session_start", "session_end"):
            app_events.append(e)

    flush_app()


def print_action_frequency(events: list[dict]):
    section("Action Frequency")
    counts = Counter(e.get("type") for e in events if e.get("type") not in ("session_start", "session_end"))
    labels = {
        "click":            "Mouse click",
        "copy":             "Cmd+C (copy)",
        "paste":            "Cmd+V (paste)",
        "app_switch":       "App switch",
        "clipboard_change": "Clipboard change",
    }
    total = sum(counts.values()) or 1
    for etype, cnt in counts.most_common():
        label = labels.get(etype, etype)
        bar   = "█" * int(cnt / total * 30)
        print(f"  {label:<22} {cnt:>4}  {bar}")


def print_most_pasted(events: list[dict]):
    section("Most-Pasted Clipboard Content")

    # We correlate: each "paste" event pastes whatever was in the clipboard
    # at that time. We track clipboard state across events.
    clipboard_at_paste = []
    current_clipboard  = ""

    for e in events:
        if e.get("type") == "clipboard_change":
            current_clipboard = e.get("content", "")
        elif e.get("type") == "paste" and current_clipboard:
            clipboard_at_paste.append(current_clipboard.strip())

    if not clipboard_at_paste:
        print("  (no paste events recorded)")
        return

    counts = Counter(clipboard_at_paste)
    print(f"  {len(clipboard_at_paste)} paste(s) detected. Top pasted content:\n")
    for i, (content, cnt) in enumerate(counts.most_common(10), 1):
        preview = truncate(content, 70)
        print(f'  {i:2}. ({cnt}x)  "{preview}"')


def print_summary(events: list[dict], path: str):
    section("Plain-English Summary")

    total     = len([e for e in events if e.get("type") not in ("session_start", "session_end")])
    dur       = duration_str(events)
    clicks    = sum(1 for e in events if e.get("type") == "click")
    copies    = sum(1 for e in events if e.get("type") == "copy")
    pastes    = sum(1 for e in events if e.get("type") == "paste")
    switches  = sum(1 for e in events if e.get("type") == "app_switch")
    cb_snaps  = sum(1 for e in events if e.get("type") == "clipboard_change")

    # App visit counts
    app_visits: dict[str, int] = defaultdict(int)
    for e in events:
        if e.get("type") == "app_switch":
            app_visits[e.get("to_app", "unknown")] += 1
    top_apps = sorted(app_visits.items(), key=lambda x: -x[1])[:5]

    print(f"""
  This session lasted {dur} and produced {total} logged events.

  The user clicked the mouse {clicks} time(s), used Cmd+C {copies} time(s),
  and pasted {pastes} time(s). They switched between applications {switches} time(s),
  with {cb_snaps} clipboard change(s) detected.
""")

    if top_apps:
        print("  Most-visited applications:")
        for app, cnt in top_apps:
            print(f"    • {app} ({cnt} visit(s))")

    print()

    # Automation suggestions
    suggestions = []
    if pastes >= 3 and copies >= 3:
        suggestions.append("Repetitive copy-paste detected — a text expander or macro tool could save time.")
    if switches >= 10:
        suggestions.append("Frequent app-switching — consider whether a consolidated dashboard could reduce context shifts.")
    if clicks >= 50:
        suggestions.append("High click volume — look for keyboard shortcuts or automation to reduce mouse usage.")

    if suggestions:
        print("  💡  Automation opportunities spotted:")
        for s in suggestions:
            print(f"    • {s}")
    else:
        print("  No obvious automation patterns detected in this session.")


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print("Usage: python3 analyze.py <session_file.jsonl>")
        sys.exit(1)

    path = sys.argv[1]
    if not Path(path).exists():
        print(f"❌  File not found: {path}")
        sys.exit(1)

    events = load_session(path)
    if not events:
        print("❌  No events found in session file.")
        sys.exit(1)

    print()
    print("  ╔══════════════════════════════════════════╗")
    print("  ║   Workflow Session Analyzer              ║")
    print("  ╚══════════════════════════════════════════╝")
    print(f"  File: {path}")
    print(f"  Events loaded: {len(events)}")

    print_timeline(events)
    print_action_frequency(events)
    print_most_pasted(events)
    print_summary(events, path)
    print()


if __name__ == "__main__":
    main()
