import subprocess
from pathlib import Path

import pytest


def make_clip(path: Path, seconds: float = 4, size: str = "1280x720") -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=d={seconds}", "-shortest", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@pytest.fixture
def clip(tmp_path):
    return make_clip(tmp_path / "wide.mp4")
