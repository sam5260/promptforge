#!/bin/sh
# run.sh — start PromptForge locally. Works on Termux, Linux and macOS.
# Usage: ./run.sh [--no-open] [--port N]
set -eu
cd "$(dirname "$0")"
exec python3 website.py "$@"
