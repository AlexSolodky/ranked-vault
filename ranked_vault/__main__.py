"""Ranked Vault command line.

  python -m ranked_vault render   videos/x/spec.json -o out/x.mp4      ranking Short (viblo "Ranking")
  python -m ranked_vault ingest   videos/x/shortlist.json              saved TikTok files -> spec.json
  python -m ranked_vault edit     clip.mp4 -o out/e.mp4 --layout blurred --title "..."   (Simple Editor)
  python -m ranked_vault reframe  wide.mp4 -o out/v.mp4                 16:9 -> 9:16 following faces
  python -m ranked_vault autoclip podcast.mp4 -d out/pod [--picks picks.json]   long video -> Shorts
  python -m ranked_vault compile  videos/x/compilation.json -o out/x.mp4   themed clip compilation
  python -m ranked_vault post-next ddod [--dry-run]                     post the oldest queued video
  python -m ranked_vault check video.mp4                                quality gate (sharpness, size, bitrate)
  python -m ranked_vault studio                                        open RankVault Studio (the app) in the browser
  python -m ranked_vault studio-import URL [URL...]                     download links into the Studio library
  python -m ranked_vault studio-render project.json -o out.mp4 [--preview N]   render a Studio project headless
  python -m ranked_vault voices                                         list voices, tones, caption styles
"""
import argparse
import sys

from . import captions, tts


def main(argv=None):
    p = argparse.ArgumentParser(prog="ranked_vault", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("studio", help="open RankVault Studio (web app)")
    st.add_argument("--port", type=int, default=8765)
    st.add_argument("--host", default="127.0.0.1")
    st.add_argument("--no-browser", action="store_true")
    si = sub.add_parser("studio-import", help="download links into the Studio library")
    si.add_argument("urls", nargs="+")
    sr = sub.add_parser("studio-render", help="render a Studio project JSON")
    sr.add_argument("project")
    sr.add_argument("-o", "--out", default="out/studio.mp4")
    sr.add_argument("--preview", type=int, metavar="N", help="only write a PNG of clip N (playback order)")
    sr.add_argument("--fast", action="store_true", help="quicker, slightly larger encode")

    r = sub.add_parser("render", help="render a ranking spec to a 9:16 Short")
    r.add_argument("spec")
    r.add_argument("-o", "--out", default="out/video.mp4")
    r.add_argument("--keep-work", metavar="DIR", help="keep intermediate files in DIR")
    r.add_argument("--no-voice", action="store_true")

    i = sub.add_parser("ingest", help="match saved TikTok downloads to a shortlist, write spec.json")
    i.add_argument("shortlist")
    i.add_argument("--downloads", default="~/Downloads")
    i.add_argument("--since", type=float, default=180, help="only files saved in the last N minutes (0 = any)")

    e = sub.add_parser("edit", help="Simple Editor: layout + title card + captions + watermark")
    e.add_argument("src")
    e.add_argument("-o", "--out", default="out/edit.mp4")
    e.add_argument("--layout", default="blurred", choices=["full", "blurred", "blackbox", "split"])
    e.add_argument("--split-with", help="bottom clip for --layout split")
    e.add_argument("--title", default="")
    e.add_argument("--title-style", default="whitebox", choices=["whitebox", "plain", "blackbox", "none"])
    e.add_argument("--captions", default="random", help="caption template name or 'random'")
    e.add_argument("--caption-source", default="clip", choices=["clip", "text", "none"])
    e.add_argument("--caption-text", default="")
    e.add_argument("--watermark", default="@RankVault-Daily", help="text or a .png path ('' for none)")
    e.add_argument("--start", type=float, default=0)
    e.add_argument("--end", type=float)

    f = sub.add_parser("reframe", help="crop a landscape video to 9:16, following faces")
    f.add_argument("src")
    f.add_argument("-o", "--out", default="out/vertical.mp4")
    f.add_argument("--start", type=float, default=0)
    f.add_argument("--end", type=float)

    c = sub.add_parser("autoclip", help="long video -> several captioned vertical Shorts")
    c.add_argument("src")
    c.add_argument("-d", "--dir", default="out/autoclip")
    c.add_argument("--picks", help="picks.json [{start,end,title}]; default = top scored candidates")
    c.add_argument("--top", type=int, default=5)
    c.add_argument("--captions", default="random")
    c.add_argument("--whisper", default="base.en", help="Whisper model size")

    k = sub.add_parser("compile", help="themed compilation: clips + hook title + one caption each")
    k.add_argument("spec")
    k.add_argument("-o", "--out", default="out/compilation.mp4")

    sub.add_parser("voices", help="list voices, tones and caption templates")

    pn = sub.add_parser("post-next", help="post the oldest queued video for an account")
    pn.add_argument("account")
    pn.add_argument("--dry-run", action="store_true")
    pn.add_argument("--no-check", action="store_true", help="skip the quality gate")

    ck = sub.add_parser("check", help="quality gate for finished videos (or --source for clips)")
    ck.add_argument("files", nargs="+")
    ck.add_argument("--source", action="store_true")

    a = p.parse_args(argv)
    if a.cmd == "studio":
        from .studio.server import serve
        serve(a.host, a.port, not a.no_browser)
        return
    if a.cmd == "studio-import":
        from .studio import library
        import json as _j
        for u in a.urls:
            m = library.import_url(u)
            print(_j.dumps({k: m.get(k) for k in ("file", "creator", "views", "engagement", "duration", "box", "quality", "shots")}))
        return
    if a.cmd == "studio-render":
        from .studio import engine, project
        pr = project.load(a.project)
        if a.preview is not None:
            print(engine.preview(pr, a.preview, a.out))
        else:
            rep = engine.render(pr, a.out, log=lambda m, f=0: print(f"[{int(f * 100):3d}%] {m}"), fast=a.fast)
            for c in rep["clips"]:
                print(f"  #{c['rank']} {c['dur']}s {c['placement']}")
            if rep.get("warnings"):
                for w in rep["warnings"]:
                    print("WARNING:", w)
                sys.exit(2)
        return
    if a.cmd == "render":
        from .render import render
        from .spec import load_spec
        spec = load_spec(a.spec)
        if a.no_voice:
            spec.voice = "none"
        render(spec, a.out, workdir=a.keep_work)
    elif a.cmd == "ingest":
        from .intake import ingest
        ingest(a.shortlist, a.downloads, a.since or None)
    elif a.cmd == "edit":
        from .editor import EditJob, edit
        edit(EditJob(src=a.src, out=a.out, layout=a.layout, title=a.title, title_style=a.title_style,
                     caption_style=a.captions, caption_source=a.caption_source, caption_text=a.caption_text,
                     watermark=a.watermark, start=a.start, end=a.end, split_with=a.split_with))
    elif a.cmd == "reframe":
        from .reframe import reframe
        reframe(a.src, a.out, a.start, a.end)
    elif a.cmd == "autoclip":
        from .autoclip import run
        outs = run(a.src, a.dir, a.picks, a.top, a.captions, whisper_size=a.whisper)
        print("\n".join(map(str, outs)))
    elif a.cmd == "compile":
        from .compile import load, render as render_comp
        render_comp(load(a.spec), a.out)
    elif a.cmd == "post-next":
        import json as _json
        from . import publish, quality
        rec = publish.post_next(a.account, dry_run=a.dry_run,
                                check=None if a.no_check else quality.video_problems)
        print(_json.dumps(rec, indent=1) if rec else f"queue for {a.account} is empty")
    elif a.cmd == "check":
        from . import quality
        bad = 0
        for f in a.files:
            probs = (quality.source_problems if a.source else quality.video_problems)(f)
            bad += bool(probs)
            print(f"{'FAIL' if probs else 'ok  '} {f}" + (": " + "; ".join(probs) if probs else ""))
        return 1 if bad else 0
    elif a.cmd == "voices":
        print(f"voice backend: {tts.backend()}")
        print("voices: " + ", ".join(tts.VOICES))
        print("tones:  " + ", ".join(f"{k} ({v}x)" for k, v in tts.TONES.items()))
        print("captions: random, " + ", ".join(captions.TEMPLATES))


if __name__ == "__main__":
    sys.exit(main())
