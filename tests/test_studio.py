"""Studio engine: picture-box detection, text graphics, project round trip, a tiny render."""
import json
import subprocess

import pytest

from ranked_vault.studio import engine, graphics, media
from ranked_vault.studio.project import ClipRef, Project, load


def _clip(path, vf, dur=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1080x1920:d={dur}:r=30",
                    "-f", "lavfi", "-i", f"sine=d={dur}", "-vf", vf, "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_finds_landscape_picture_inside_black_bars(tmp_path):
    f = _clip(tmp_path / "lb.mp4", "scale=1080:608,pad=1080:1920:0:656:black")
    b = media.content_box(f)
    assert b.w == 1080 and abs(b.y - 656) <= 12 and abs(b.h - 608) <= 24


def test_full_frame_clip_is_left_alone(tmp_path):
    f = _clip(tmp_path / "full.mp4", "null")
    assert media.content_box(f).as_dict() == {"x": 0, "y": 0, "w": 1080, "h": 1920}


def test_title_marks_and_wrap():
    st = graphics.TextStyle(size=80)
    runs = graphics.parse_marks("Ranking Funniest *Dog* Videos", st)
    assert ("Dog", st.highlight) in runs
    img = graphics.render_text("Ranking Funniest *Dog* Videos", st, 700)
    assert img.height > 150          # wrapped onto two lines
    assert img.width <= 700 + 60


def test_project_roundtrip_and_render(tmp_path):
    f = _clip(tmp_path / "a.mp4", "scale=1080:608,pad=1080:1920:0:656:black")
    p = Project(name="t", preset="band", title="Top *2*",
                clips=[ClipRef(str(f), 0, 1.2, 1, "one 😂"), ClipRef(str(f), 0.5, 1.5, 2, "two")])
    p.save(tmp_path / "p.json")
    p2 = load(tmp_path / "p.json")
    assert [c.rank for c in p2.playback()] == [2, 1]
    rep = engine.render(p2, tmp_path / "out.mp4", log=lambda *a: None, fast=True)
    info = media.probe(tmp_path / "out.mp4")
    assert (info.width, info.height) == (1080, 1920)
    assert abs(info.duration - 2.2) < 0.3
    assert all(c["placement"] == "letterboxed" for c in rep["clips"])
    assert (tmp_path / "out.txt").exists()


def test_landscape_canvas_with_cards(tmp_path):
    f = _clip(tmp_path / "v.mp4", "null")          # a vertical clip inside a 16:9 long-form video
    p = Project(name="lf", template="compilation", preset="native", canvas="16:9",
                cards={"enabled": True, "text": "Lovely Puppy 😂", "seconds": 0.67},
                clips=[ClipRef(str(f), 0, 1.0), ClipRef(str(f), 0.5, 1.5, card="DOG 😂")])
    rep = engine.render(p, tmp_path / "lf.mp4", log=lambda *a: None, fast=True)
    info = media.probe(tmp_path / "lf.mp4")
    assert (info.width, info.height) == (1920, 1080)
    assert abs(info.duration - 2.67) < 0.3
    assert rep["clips"][0]["placement"] == "fit"
