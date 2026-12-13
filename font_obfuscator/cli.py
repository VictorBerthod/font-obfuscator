"""Command line: font-obfuscator protect <files or folders> [options]."""

import argparse
import sys
from pathlib import Path

from .render import (
    UnsupportedCharacters,
    check,
    generated_hash,
    is_generated,
    protect_text,
    source_hash,
)


def collect(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files.extend(sorted(p.rglob("*.txt")))
        elif p.suffix == ".txt" and p.is_file():
            files.append(p)
        else:
            raise SystemExit(f"not a .txt file or a folder: {p}")
    return files


def cmd_protect(args):
    files = collect(args.paths)
    if args.output and len(files) != 1:
        raise SystemExit("--output needs exactly one input file")
    if not files:
        print("no .txt file found")
        return 0

    todo, skipped = [], []
    for src in files:
        out = Path(args.output) if args.output else src.with_suffix(".html")
        text = src.read_text(encoding="utf-8")
        if out.exists():
            existing = out.read_text(encoding="utf-8")
            if not is_generated(existing) and not args.force:
                skipped.append(f"{out}: written by hand or by another tool (use --force to replace it)")
                continue
            if is_generated(existing) and generated_hash(existing) == source_hash(text) and not args.all:
                continue  # up to date
        todo.append((src, out, text))

    # Check everything before writing anything.
    errors = []
    for src, _, text in todo:
        try:
            check(text, args.font)
        except UnsupportedCharacters as err:
            errors.append(f"{src}: {err}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print("nothing was written", file=sys.stderr)
        return 1

    for src, out, text in todo:
        result = protect_text(text, font_path=args.font, seed=args.seed)
        out.write_text(result.html, encoding="utf-8")
        print(f"protected {src} -> {out} ({len(result.html) // 1024} KB)")
    for line in skipped:
        print(f"skipped {line}")
    if not todo:
        print("everything is up to date")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="font-obfuscator",
        description="Make text readable for people but not for scrapers, "
                    "with a per-document scrambled font embedded in HTML.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("protect", help="convert .txt files into obfuscated .html fragments")
    p.add_argument("paths", nargs="+", help=".txt files or folders (searched recursively)")
    p.add_argument("-o", "--output", help="output file (single input only)")
    p.add_argument("--font", help="TrueType font to use (default: EB Garamond, OFL)")
    p.add_argument("--seed", type=int, help="reproducible output (tests only: weakens the protection)")
    p.add_argument("--all", action="store_true", help="regenerate files that are already up to date")
    p.add_argument("--force", action="store_true", help="also replace .html files not made by this tool")
    p.set_defaults(func=cmd_protect)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
