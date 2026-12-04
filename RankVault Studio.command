#!/bin/bash
# Double-click to open RankVault Studio. First run installs everything it needs (a few minutes).
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv (Python manager)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
git pull -q 2>/dev/null || true
exec uv run --quiet --python 3.12 --with-requirements studio-requirements.txt python -m ranked_vault studio
