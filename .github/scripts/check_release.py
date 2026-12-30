#!/usr/bin/env python3
"""Release checks for MapleRecall.

Usage:
  python3 .github/scripts/check_release.py questions
  python3 .github/scripts/check_release.py cache --base <sha> [--head <sha>]

"questions" checks that the embedded QUESTIONS array in index.html matches
backend/maplerecall_seed_questions.json field by field.

"cache" checks that CACHE_NAME in sw.js was raised when cached app files
changed between --base and --head. If --head is omitted, the current working
tree is compared with --base (useful for local runs).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_RE = re.compile(r'CACHE_NAME\s*=\s*["\'](maplerecall-v(\d+))["\']')

# index.html field -> seed question field
FIELD_MAP = {
    "id": "qid",
    "topic": "topic",
    "chapter": "chapter",
    "type": "q_type",
    "q": "prompt",
    "options": "options_json",
    "answer": "answer_index",
    "hint": "hint",
    "exp": "explanation",
}


def short(value, limit=120):
    text = repr(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def extract_questions_array(html):
    """Return the QUESTIONS array from index.html as parsed JSON."""
    match = re.search(r"const\s+QUESTIONS\s*=\s*\[", html)
    if not match:
        raise ValueError("Could not find 'const QUESTIONS = [' in index.html")
    start = html.index("[", match.start())
    depth = 0
    quote = None
    escaped = False
    for i in range(start, len(html)):
        ch = html[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return json.loads(html[start : i + 1])
    raise ValueError("Unterminated QUESTIONS array in index.html")


def check_questions():
    seed_path = ROOT / "backend" / "maplerecall_seed_questions.json"
    html_path = ROOT / "index.html"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    html = html_path.read_text(encoding="utf-8")
    embedded = extract_questions_array(html)

    problems = []

    def by_id(items, key, label):
        result = {}
        for i, item in enumerate(items):
            item_id = item.get(key)
            if not item_id:
                problems.append(f"{label}[{i}] has no {key}")
            elif item_id in result:
                problems.append(f"duplicate {key} {item_id!r} in {label}")
            else:
                result[item_id] = item
        return result

    seed_by_id = by_id(seed, "qid", "seed questions")
    emb_by_id = by_id(embedded, "id", "index.html QUESTIONS")

    missing = sorted(set(seed_by_id) - set(emb_by_id))
    extra = sorted(set(emb_by_id) - set(seed_by_id))
    if missing:
        shown = ", ".join(missing[:20]) + (" ..." if len(missing) > 20 else "")
        problems.append(f"missing from index.html: {shown}")
    if extra:
        shown = ", ".join(extra[:20]) + (" ..." if len(extra) > 20 else "")
        problems.append(f"only in index.html, not in seed: {shown}")

    mismatches = 0
    for qid in sorted(set(seed_by_id) & set(emb_by_id)):
        for emb_key, seed_key in FIELD_MAP.items():
            emb_val = emb_by_id[qid].get(emb_key)
            seed_val = seed_by_id[qid].get(seed_key)
            if emb_key == "hint":
                # Empty hints are left out of some embedded questions.
                emb_val = emb_val or ""
                seed_val = seed_val or ""
            if emb_val != seed_val:
                mismatches += 1
                if mismatches <= 25:
                    problems.append(
                        f"{qid}: {emb_key} differs from seed {seed_key}: "
                        f"index.html={short(emb_val)} seed={short(seed_val)}"
                    )
    if mismatches > 25:
        problems.append(f"... and {mismatches - 25} more field mismatches")

    if problems:
        print("QUESTION SYNC FAILED")
        for problem in problems:
            print(" -", problem)
        return 1

    print(
        f"QUESTION SYNC OK: {len(embedded)} questions in index.html match "
        f"{seed_path.name} ({len(seed)} seed questions)."
    )
    return 0


def git(*args):
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def read_sw(rev):
    """Read sw.js at a revision, or from the working tree when rev is None."""
    if rev is None:
        path = ROOT / "sw.js"
        return path.read_text(encoding="utf-8") if path.exists() else None
    result = git("show", f"{rev}:sw.js")
    return result.stdout if result.returncode == 0 else None


def release_files(sw_text):
    """Files that need a CACHE_NAME bump: PRECACHE_URLS entries plus sw.js."""
    match = re.search(r"PRECACHE_URLS\s*=\s*\[(.*?)\]", sw_text, re.S)
    if not match:
        return None
    files = {"sw.js"}
    for url in re.findall(r"""["']([^"']+)["']""", match.group(1)):
        url = url.strip()
        if url.startswith("./"):
            url = url[2:]
        if url and not url.endswith("/"):
            files.add(url)
    return files


def check_cache(base, head):
    head_ref = head or None

    if not base or set(base) == {"0"}:
        print("CACHE CHECK SKIPPED: no base revision (new branch or manual run).")
        return 0
    if git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        print(f"CACHE CHECK SKIPPED: base revision {base[:12]} is not in this checkout.")
        return 0
    if head_ref and git("rev-parse", "--verify", "--quiet", f"{head_ref}^{{commit}}").returncode != 0:
        print(f"CACHE CHECK FAILED: head revision {head_ref[:12]} is not in this checkout.")
        return 1

    diff_args = ["diff", "--name-only", base] + ([head_ref] if head_ref else [])
    result = git(*diff_args)
    if result.returncode != 0:
        print("CACHE CHECK FAILED: git diff failed:")
        print(result.stderr.strip())
        return 1

    changed = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    head_sw = read_sw(head_ref)
    if head_sw is None:
        print("CACHE CHECK FAILED: sw.js is missing at the head revision.")
        return 1
    release = release_files(head_sw)
    if not release:
        print("CACHE CHECK FAILED: could not read PRECACHE_URLS from sw.js.")
        return 1
    touched = sorted(set(changed) & release)
    if not touched:
        print("CACHE CHECK OK: no cached app files changed, so no CACHE_NAME bump is needed.")
        return 0

    base_sw = read_sw(base)
    head_match = CACHE_RE.search(head_sw)
    if not head_match:
        print('CACHE CHECK FAILED: sw.js has no CACHE_NAME like "maplerecall-vN".')
        return 1
    if base_sw is None:
        print(
            "CACHE CHECK SKIPPED: sw.js did not exist at the base revision "
            f"(head has {head_match.group(1)})."
        )
        return 0
    base_match = CACHE_RE.search(base_sw)
    if not base_match:
        print('CACHE CHECK FAILED: base sw.js has no CACHE_NAME like "maplerecall-vN".')
        return 1

    base_num = int(base_match.group(2))
    head_num = int(head_match.group(2))
    if head_num <= base_num:
        print("CACHE CHECK FAILED: CACHE_NAME was not bumped even though these cached files changed:")
        for name in touched:
            print(" -", name)
        print(
            f"Base has {base_match.group(1)}, head still has {head_match.group(1)}. "
            f"Raise the version in sw.js, for example maplerecall-v{base_num + 1}."
        )
        return 1

    print(
        f"CACHE CHECK OK: CACHE_NAME bumped {base_match.group(1)} -> "
        f"{head_match.group(1)} for changed files: {', '.join(touched)}"
    )
    return 0


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("questions", help="compare index.html QUESTIONS with the seed file")
    cache_parser = sub.add_parser("cache", help="check CACHE_NAME was bumped when needed")
    cache_parser.add_argument("--base", default="", help="base commit SHA")
    cache_parser.add_argument(
        "--head", default="", help="head commit SHA (default: current working tree)"
    )
    args = parser.parse_args()

    if args.command == "questions":
        return check_questions()
    return check_cache(args.base.strip(), args.head.strip())


if __name__ == "__main__":
    sys.exit(main())
