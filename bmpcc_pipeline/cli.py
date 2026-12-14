"""Command-line interface for the BMPCC OG firmware patcher."""

import argparse
import hashlib
import json
import os
import sys

from . import CameraSetup, PATCHES, build_patched, inspect
from .patches import check, ordered


def _lang(args):
    lang = getattr(args, "lang", None) or os.environ.get("BMPCC_LANG") or "en"
    return "zh" if lang.lower().startswith("zh") else "en"


def _print_issues(issues, lang):
    order = {"error": 0, "warn": 1, "notice": 2, "info": 3}
    for i in sorted(issues, key=lambda i: order.get(i.level, 9)):
        who = f"{i.patch}: " if i.patch else ""
        print(f"  {i.level:6s} {who}{i.text(lang)}")


def _selected_keys(args):
    keys = []
    for item in args.patch or []:
        keys.extend(k.strip() for k in item.split(",") if k.strip())
    return list(dict.fromkeys(keys))


def _param_values(args, keys):
    """Parameter values given on the command line, by param id.

    A flag that belongs to a patch which is not selected is an error: it would
    otherwise be silently ignored.
    """
    values = {}
    selected = {p.key for p in ordered(keys)} if keys else set()
    for patch in PATCHES.values():
        for p in patch.params:
            v = getattr(args, "param_" + p.id, None)
            if v is None:
                continue
            if patch.key not in selected:
                raise ValueError(f"{p.flag} belongs to patch {patch.key!r}, "
                                 f"which is not selected (add --patch {patch.key})")
            values[p.id] = v
    return values


def _cmd_list(args):
    lang = _lang(args)
    if args.json:
        print(json.dumps([p.to_dict() for p in PATCHES.values()],
                         ensure_ascii=False, indent=2))
        return 0
    width = max(len(k) for k in PATCHES) + 2
    for key, p in PATCHES.items():
        flag = "  [experimental]" if p.experimental else ""
        print(f"{key:<{width}}{p.code or '-':<3} {p.category:<13}"
              f"{p.tr('summary', lang)}{flag}")
    return 0


def _cmd_info(args):
    lang = _lang(args)
    try:
        p = PATCHES[args.key]
    except KeyError:
        print(f"error: unknown patch {args.key!r}; available: {', '.join(PATCHES)}",
              file=sys.stderr)
        return 2
    flag = "  [experimental]" if p.experimental else ""
    print(f"{p.key}  ({p.code or '-'}, {p.category}){flag}")
    print(p.tr("name", lang))
    print(f"\n{p.tr('description', lang)}")
    limits = p.tr("limits", lang)
    if limits:
        print("\nLimits:")
        for t in limits:
            print(f"  - {t}")
    if p.side_effects:
        print("\nAfter flashing:")
        for s in p.side_effects:
            print(f"  - {s.zh if lang == 'zh' and s.zh else s.en}")
    print(f"\nVerified: {p.tr('verified', lang)}")
    print(f"Writes  : {p.tr('writes', lang)}")
    if p.credits:
        print("Credits :")
        for t in p.tr("credits", lang):
            print(f"  - {t}")
    if p.params:
        print("Parameters:")
        for q in p.params:
            hint = q.hint_zh if lang == "zh" and q.hint_zh else q.hint
            print(f"  {q.flag} <{q.type.__name__}>  default {q.default!r}  {hint}")
    return 0


def _cmd_build(args):
    lang = _lang(args)
    keys = _selected_keys(args)
    if not keys:
        print("error: no patch selected; choose one or more with --patch. "
              "Available patches:", file=sys.stderr)
        for key, p in PATCHES.items():
            print(f"  {key:<20s}{p.summary}", file=sys.stderr)
        return 2
    try:
        values = _param_values(args, keys)
        issues = check(keys, values)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    errors = [i for i in issues if i.level == "error"]
    if issues:
        print("checks:")
        _print_issues(issues, lang)
    if errors:
        print("\nrefused: fix the errors above.", file=sys.stderr)
        return 2
    experimental = [i.patch for i in issues if i.code == "experimental"]
    if experimental and not args.allow_experimental:
        print("\nrefused: experimental patch(es) selected: "
              + ", ".join(experimental) + ". Add --allow-experimental to build.",
              file=sys.stderr)
        return 2

    data = open(args.stock, "rb").read()
    patches = ordered(keys)
    try:
        out = build_patched(data, patches, values, dry_run=args.dry_run)
    except ValueError as e:
        print(f"\nerror: {e}", file=sys.stderr)
        return 2

    applied = ", ".join(
        p.key + ("(" + ", ".join(f"{k}={v}" for k, v in
                                 p.resolve_params(values).items()) + ")" if p.params else "")
        for p in patches)
    print(f"\nstock    : OK")
    print(f"patches  : {applied}")
    if args.dry_run:
        print("dry-run  : all checks passed; nothing was built or written.")
        return 0
    open(args.output, "wb").write(out)
    info = inspect(out)
    print(f"output   : {args.output} ({len(out)} bytes)  "
          f"sha256 {hashlib.sha256(out).hexdigest()}")
    print(f"version  : {info['version']}")
    print(f"integrity: digest_ok={info['digest_ok']} "
          f"section_checksums_ok={info['sections_ok']}")
    notices = [i for i in issues if i.level == "notice"]
    if notices:
        print("\nAfter flashing:")
        for i in notices:
            print(f"  - {i.patch}: {i.text(lang)}")
    print("\nNext: use the GUI, or copy this over the data-bd73.bin next to")
    print("CameraSetup.exe and run it (use 'camsetup-patch' for same-version images).")
    return 0


def _cmd_verify(args):
    info = inspect(open(args.image, "rb").read())
    for k, v in info.items():
        print(f"{k}: {v}")
    return 0 if (info["digest_ok"] and info["sections_ok"]) else 2


def _cmd_camsetup_patch(args):
    print(CameraSetup.patch(args.exe))


def _cmd_camsetup_restore(args):
    print(CameraSetup.restore(args.exe))


def _add_lang(p):
    p.add_argument("--lang", choices=("en", "zh"),
                   help="language of patch texts (default: $BMPCC_LANG, else en)")


def build_parser():
    ap = argparse.ArgumentParser(prog="bmpcc-pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="list available patches")
    p.add_argument("--json", action="store_true",
                   help="machine-readable output with both languages")
    _add_lang(p)
    p.set_defaults(func=_cmd_list)

    p = sub.add_parser("info", help="show everything about one patch")
    p.add_argument("key", help="patch key, see 'list'")
    _add_lang(p)
    p.set_defaults(func=_cmd_info)

    p = sub.add_parser("build", help="build a patched data-bd73.bin")
    p.add_argument("stock", help="stock data-bd73.bin (from Camera Setup 2.8.1)")
    p.add_argument("output", help="output file")
    p.add_argument("--patch", action="append", metavar="KEY",
                   help="patch to apply; repeat or comma-separate to combine. "
                        "Applied in registry order, whatever order you give.")
    p.add_argument("--allow-experimental", action="store_true",
                   help="consent to building experimental patches")
    p.add_argument("--dry-run", action="store_true",
                   help="run every check but build and write nothing")
    _add_lang(p)
    seen = {}
    for patch in PATCHES.values():
        for q in patch.params:
            if q.flag in seen:
                raise RuntimeError(f"flag {q.flag} declared by both "
                                   f"{seen[q.flag]} and {patch.key}")
            seen[q.flag] = patch.key
            p.add_argument(q.flag, dest="param_" + q.id, type=q.type, default=None,
                           help=f"{patch.key}: {q.hint or q.label} "
                                f"(default {q.default!r})")
    p.set_defaults(func=_cmd_build)

    p = sub.add_parser("verify", help="verify an image's integrity")
    p.add_argument("image")
    p.set_defaults(func=_cmd_verify)

    p = sub.add_parser("camsetup-patch", help="allow CameraSetup to re-flash same version")
    p.add_argument("exe", help="path to CameraSetup.exe (2.8.1)")
    p.set_defaults(func=_cmd_camsetup_patch)

    p = sub.add_parser("camsetup-restore", help="restore CameraSetup from backup")
    p.add_argument("exe", help="path to CameraSetup.exe")
    p.set_defaults(func=_cmd_camsetup_restore)

    return ap


def main(argv=None):
    ap = build_parser()
    ns = ap.parse_args(argv)
    return ns.func(ns) or 0


if __name__ == "__main__":
    sys.exit(main())
