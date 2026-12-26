#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ! -x .venv/bin/python ]]; then
  python_bin=""
  for candidate in python3.12 python3.11 /opt/homebrew/opt/python@3.12/bin/python3.12 /usr/local/opt/python@3.12/bin/python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(not ((3,11) <= sys.version_info[:2] <= (3,12)))'; then
      python_bin="$candidate"
      break
    fi
  done
  if [[ -z "$python_bin" ]]; then
    echo "Python 3.11 or 3.12 required. On Mac: brew install python@3.12"
    exit 1
  fi
  "$python_bin" -m venv .venv
fi
echo "Checking project dependencies..."
.venv/bin/python -m pip install -r requirements.txt
echo "Starting custom web app at http://127.0.0.1:8601"
export PORT=8601
exec .venv/bin/python web_server.py
