# Workflow Recorder

A simple macOS tool to record your daily manual workflows — clicks, copy-pastes, clipboard contents, and app switches — so you can later spot what's worth automating.

---

## Requirements

- macOS 12+
- Python 3 (comes pre-installed on modern Macs, or install via [python.org](https://www.python.org))
- **Accessibility permission** granted to your Terminal app (see below)

---

## Grant Accessibility Permission (required — one-time setup)

The recorder needs to watch your mouse and keyboard. macOS requires you to approve this explicitly.

1. Open **System Settings** → **Privacy & Security** → **Accessibility**
2. Click the **+** button and add your Terminal app (Terminal, iTerm2, Warp, etc.)
3. Make sure the toggle next to your Terminal is **ON**

If you skip this step, the recorder will print a clear message telling you what to do.

---

## How to Start Recording

Open a Terminal window, navigate to this folder, and run:

```bash
./start.sh
```

This will:
1. Install `pynput` and `pyobjc` if they're not already present
2. Start the recorder

You'll see a live status line showing elapsed time and event count.

---

## How to Stop

Press **Ctrl+C** in the Terminal window.

The recorder will print a summary and tell you exactly where your session log was saved (e.g. `sessions/session_2026-06-07_14-30.jsonl`).

---

## How to Analyze a Session

```bash
python3 analyze.py sessions/session_2026-06-07_14-30.jsonl
```

Replace the filename with your actual session file. The analysis will show:

- A **timeline** of what happened in each app
- **Action frequency** (clicks, copies, pastes, app switches)
- **Most-pasted content** — great for spotting repetitive data entry
- A **plain-English summary** with automation suggestions

---

## What Gets Recorded

| Event | What's captured |
|---|---|
| Mouse click | Timestamp, x/y coordinates, active app |
| Cmd+C | Timestamp, active app |
| Cmd+V | Timestamp, active app |
| Clipboard change | Timestamp, content (first 2000 chars), app |
| App switch | Timestamp, from-app, to-app, window title |

Everything is stored locally in the `sessions/` folder as JSONL (one JSON object per line). Nothing is sent anywhere.

---

## Folder Structure

```
workflow-recorder/
├── record.py       ← main recorder
├── analyze.py      ← analysis tool
├── start.sh        ← launcher (installs deps + starts recording)
├── README.md       ← this file
└── sessions/       ← your recorded session logs live here
```
