#!/usr/bin/env bash
# Makes 5 synthetic clips (mixed aspect ratios, some silent) for testing the renderer.
set -euo pipefail
cd "$(dirname "$0")/../examples/demo"
mk() { ffmpeg -hide_banner -loglevel error -y -f lavfi -i "testsrc2=size=$2:rate=30:duration=$3" $4 \
  -vf "drawtext=text='$5':fontsize=64:fontcolor=white:box=1:boxcolor=black@0.6:x=(w-tw)/2:y=(h-th)/2" \
  -c:v libx264 -pix_fmt yuv420p $6 "$1"; }
mk clip1.mp4 1080x1920 8 "-f lavfi -i sine=frequency=440:duration=8" "CLIP A (vertical)" "-c:a aac -shortest"
mk clip2.mp4 1920x1080 10 "-f lavfi -i sine=frequency=330:duration=10" "CLIP B (wide)" "-c:a aac -shortest"
mk clip3.mp4 720x1280 6 "" "CLIP C (silent)" ""
mk clip4.mp4 1080x1080 9 "-f lavfi -i sine=frequency=550:duration=9" "CLIP D (square)" "-c:a aac -shortest"
mk clip5.mp4 1280x720 7 "-f lavfi -i sine=frequency=660:duration=7" "CLIP E (wide)" "-c:a aac -shortest"
echo "test clips written to examples/demo/"
