import json
import os
import time

from ranked_vault import autoclip, captions, intake, reframe, transcribe
from ranked_vault.editor import EditJob, edit
from ranked_vault.render import probe
from tests.conftest import make_clip


def test_captions_highlight_each_word():
    words = captions.estimate_words("one two three four five", 0, 2.5)
    assert len(words) == 5 and words[-1].end <= 2.5 + 1e-6
    ev = captions.events(words, captions.TEMPLATES["highlight_lime"], 540, 1200)
    assert len(ev) == 5  # one line per highlighted word


def test_caption_pick_random_is_stable():
    assert captions.pick("random", "x").name == captions.pick("random", "x").name


def test_intake_matches_by_id_handle_then_order(tmp_path):
    files = []
    for name in ["snaptik_7400000000000000001.mp4", "dogdad_clip.mp4", "unknown.mp4"]:
        p = tmp_path / name
        p.write_bytes(b"x")
        files.append(p)
        time.sleep(0.01)
    sl = {"clips": [
        {"rank": 1, "url": "https://www.tiktok.com/@zed/video/7400000000000000001"},
        {"rank": 2, "url": "https://www.tiktok.com/@DogDad/video/9"},
        {"rank": 3, "url": ""}]}
    m = intake.match(sl, files)
    assert m[1].name.startswith("snaptik") and m[2].name == "dogdad_clip.mp4" and m[3].name == "unknown.mp4"


def test_ingest_writes_spec(tmp_path):
    dl = tmp_path / "dl"
    dl.mkdir()
    make_clip(dl / "a.mp4", 2)
    make_clip(dl / "b.mp4", 2)
    vid = tmp_path / "video"
    vid.mkdir()
    (vid / "shortlist.json").write_text(json.dumps({"title": "T", "clips": [
        {"rank": 2, "label": "two", "credit": "@b", "commentary": "c2", "url": ""},
        {"rank": 1, "label": "one", "credit": "@a", "commentary": "c1", "url": ""}]}))
    spec = json.loads(intake.ingest(vid / "shortlist.json", dl, None, log=lambda *_: None).read_text())
    assert [c["rank"] for c in spec["clips"]] == [2, 1]
    assert all((vid / c["file"]).exists() for c in spec["clips"])
    assert spec["watermark"] == "@RankVault-Daily"


def test_reframe_outputs_vertical(clip, tmp_path):
    out = reframe.reframe(clip, tmp_path / "v.mp4", 0, 2, log=lambda *_: None)
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)


def test_crop_expression_moves():
    track = reframe.smooth([(0, 0.2), (1, 0.8), (2, 0.8)], 2)
    expr = reframe.x_expr(track, 1920, 606)
    assert expr.startswith("if(") and expr.count("if(") <= 160


def test_editor_layouts(clip, tmp_path):
    for layout in ["full", "blurred", "blackbox"]:
        out = edit(EditJob(src=clip, out=tmp_path / f"{layout}.mp4", layout=layout, title="Test",
                           caption_source="text", caption_text="hello there world", end=2),
                   log=lambda *_: None)
        info = probe(out)
        assert (info["width"], info["height"]) == (1080, 1920)


def _segs(lines, gap=6.0):
    segs, t = [], 0.0
    for line in lines:
        ws = line.split()
        step = gap / len(ws)
        words = [transcribe.Word(w, t + i * step, t + (i + 1) * step) for i, w in enumerate(ws)]
        segs.append(transcribe.Segment(t, t + gap, line, words))
        t += gap
    return segs


def test_autoclip_candidates_prefer_hooks():
    dull = ["so we went to the store and bought some bread today"] * 10
    hot = ["wait what is the craziest thing you have ever seen honestly?",
           "nobody believes me but this actually happened haha!"] + ["and it was wild!"] * 3
    cands = autoclip.candidates(_segs(dull + hot + dull), top=3)
    best = max(cands, key=lambda c: c.score)
    assert 55 <= best.start <= 90
    for a in cands:
        for b in cands:
            assert a is b or a.end <= b.start or b.end <= a.start


def test_autoclip_end_to_end_with_picks(tmp_path):
    src = make_clip(tmp_path / "long.mp4", 30)
    folder = tmp_path / "ac"
    folder.mkdir()
    transcribe.save(_segs(["this is the best moment ever wow!"] * 5), folder / "transcript.json")
    (folder / "picks.json").write_text(json.dumps([{"start": 2, "end": 7, "title": "Best moment"}]))
    outs = autoclip.run(src, folder, folder / "picks.json", log=lambda *_: None)
    assert len(outs) == 1 and probe(outs[0])["height"] == 1920
    assert (folder / "candidates.md").exists()


def test_compilation_joins_and_trims(tmp_path):
    from ranked_vault import compile as comp
    make_clip(tmp_path / "a.mp4", 3)
    make_clip(tmp_path / "b.mp4", 3)
    (tmp_path / "c.json").write_text(json.dumps({
        "title": "Dogs who chose violence", "watermark": "@dogs", "max_seconds": 5,
        "clips": [{"file": "a.mp4", "caption": "first one", "credit": "@a"},
                  {"file": "b.mp4", "start": 0.5, "caption": "second", "credit": "@b"}]}))
    c = comp.load(tmp_path / "c.json")
    out = comp.render(c, tmp_path / "out.mp4", log=lambda *_: None)
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert 4.5 <= info["duration"] <= 5.6
    assert "@a" in out.with_suffix(".txt").read_text()
