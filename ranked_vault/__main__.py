"""Usage: python -m ranked_vault render examples/demo/spec.json -o out/demo.mp4"""
import argparse
import sys

from .render import render
from .spec import load_spec


def main(argv=None):
    p = argparse.ArgumentParser(prog="ranked_vault")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="render a spec to a 9:16 Short")
    r.add_argument("spec")
    r.add_argument("-o", "--out", default="out/video.mp4")
    r.add_argument("--keep-work", metavar="DIR", help="keep intermediate files in DIR")
    r.add_argument("--no-voice", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "render":
        spec = load_spec(a.spec)
        if a.no_voice:
            spec.voice = "none"
        render(spec, a.out, workdir=a.keep_work)


if __name__ == "__main__":
    sys.exit(main())
