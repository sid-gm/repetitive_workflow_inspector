#!/bin/bash
# Workflow Recorder — launcher script
# Installs dependencies if needed, then starts recording.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo ""
echo "  Workflow Recorder — startup"
echo "  ─────────────────────────────────────────"

# Check Python 3
if ! command -v python3 &>/dev/null; then
  echo "  ❌  Python 3 is not installed."
  echo "      Install it from https://www.python.org or via Homebrew: brew install python"
  exit 1
fi

PYTHON=$(command -v python3)
echo "  ✅  Python: $($PYTHON --version)"

# Set up a virtual environment if not already present
VENV_DIR="$SCRIPT_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
  echo "  🔧  Creating virtual environment..."
  $PYTHON -m venv "$VENV_DIR"
  echo "  ✅  Virtual environment created"
fi

PYTHON="$VENV_DIR/bin/python"

# Install pynput if missing
if ! $PYTHON -c "import pynput" 2>/dev/null; then
  echo "  📦  Installing pynput..."
  $PYTHON -m pip install --quiet pynput
  echo "  ✅  pynput installed"
else
  echo "  ✅  pynput already installed"
fi

# Install pyobjc-framework-Cocoa if missing (used for app detection fallback)
if ! $PYTHON -c "import AppKit" 2>/dev/null; then
  echo "  📦  Installing pyobjc-framework-Cocoa..."
  $PYTHON -m pip install --quiet pyobjc-framework-Cocoa
  echo "  ✅  pyobjc installed"
else
  echo "  ✅  pyobjc already installed"
fi

echo "  ─────────────────────────────────────────"
echo ""

# Run the recorder
cd "$SCRIPT_DIR"
exec $PYTHON record.py
