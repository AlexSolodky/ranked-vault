#!/usr/bin/env bash
# Downloads the free Kokoro voice model (~330 MB) into models/.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -f "models/$f" ] || curl -L --fail -o "models/$f" "$base/$f"
done
echo "Kokoro model ready in models/"
