#!/usr/bin/env python3
"""
Fix asset folder mismatches in the wiki markdown files.

Rules (conservative):
- If an image path points to assets/crafts but the surrounding context is an item/block description (or 'Item Model'), try to replace it with a matching file in assets/items or assets/blocks when a clear match exists.
- If an image path points to assets/items or assets/blocks but the surrounding context is a craft section (keywords like 'Crafted from', 'Craft the', 'Shapeless craft', 'Smelt into', 'Crafted from', 'Craft', 'Shapeless'), try to replace it with a matching file in assets/crafts when a clear match exists.

This script is intentionally conservative: it only replaces when a clear candidate exists in the target folder (exact filename or unique stem match).
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT
ASSETS = WIKI / 'assets'

IMG_MD_RE = re.compile(r"(!\[[^\]]*\]\()(?P<src>assets/[\w\-_/\.]+)(\))")
IMG_HTML_RE = re.compile(r"(<img[^>]+src=\")(?P<src>assets/[\w\-_/\.]+)(\")")

CRAFT_KEYWORDS = [
    'crafted from', 'craft the', 'shapeless craft', 'smelt into', 'shaped craft', 'craft from', 'crafting', 'shapeless', 'shaped', 'craft', 'crafted',
]

ITEM_MODEL_KEYWORDS = ['item model', 'item model |', 'item model|', 'Item Model']

def find_candidate(folder: Path, basename: str):
    """Return Path if exact basename exists in folder, else try to find unique stem match."""
    f = folder / basename
    if f.exists():
        return f
    stem = Path(basename).stem
    # accept a unique stem match only (avoid startswith to prevent false positives)
    candidates = list(folder.rglob(f"{stem}.*"))
    if len(candidates) == 1:
        return candidates[0]
    return None

def decide_desired_folder(lines, idx):
    # look at a sliding window of lines around idx
    # If the image is near the top of the file, prefer a block/item depiction over craft (headers should show the object)
    top = '\n'.join(lines[:8]).lower()
    if idx is not None and idx < 4:
        if 'block' in top:
            return 'blocks'
        if 'item' in top:
            return 'items'

    window = '\n'.join(lines[max(0, idx-4): idx+5]).lower()
    for kw in CRAFT_KEYWORDS:
        if kw in window:
            return 'crafts'
    for kw in ITEM_MODEL_KEYWORDS:
        if kw.lower() in window:
            return 'items'

    # fallback heuristics: if the file talks about "block" in top area -> blocks
    if 'block' in top:
        return 'blocks'
    if 'item' in top:
        return 'items'

    # no strong clue
    return None

def fix_file(md: Path):
    text = md.read_text(encoding='utf-8')
    lines = text.splitlines()
    changed = False
    report = []

    def replace_match(m, is_html=False):
        nonlocal changed
        src = m.group('src')
        parts = Path(src).parts
        if len(parts) < 2:
            return m.group(0)
        current_folder = parts[1]
        basename = parts[-1]
        # find which line index contains this match to get context
        prefix = m.group(0)
        # brute-force find line index by searching for the snippet
        line_idx = None
        for i, l in enumerate(lines):
            if src in l:
                line_idx = i
                break
        desired = decide_desired_folder(lines, line_idx if line_idx is not None else 0)
        # prefer desired if present, else try to infer by available assets
        candidates = {}
        for folder in ('crafts', 'items', 'blocks'):
            p = find_candidate(ASSETS / folder, basename)
            if p:
                candidates[folder] = p

        # If desired is None, do not auto-select a target folder (be conservative)
        if desired is None:
            return m.group(0)

        # if current_folder is already desired, nothing to do
        if current_folder == desired:
            return m.group(0)

        # check candidate in desired
        if desired in candidates:
            new_rel = Path('assets') / desired / candidates[desired].name
            new_src = str(new_rel).replace('\\', '/')
            changed = True
            report.append((src, new_src))
            if is_html:
                return m.group(1) + new_src + m.group(3)
            else:
                return m.group(1) + new_src + m.group(3)
        # no candidate in desired -> no change
        return m.group(0)

    # First pass: md images
    new_text = IMG_MD_RE.sub(lambda m: replace_match(m, is_html=False), text)
    # Second pass: html img
    new_text = IMG_HTML_RE.sub(lambda m: replace_match(m, is_html=True), new_text)

    if new_text != text:
        md.write_text(new_text, encoding='utf-8')
        return True, report
    return False, []

def main():
    md_files = list(WIKI.rglob('*.md'))
    total_changed = 0
    total_replacements = 0
    details = {}
    for md in md_files:
        # skip the script itself and assets folder
        if 'assets' in md.parts:
            continue
        changed, report = fix_file(md)
        if changed:
            total_changed += 1
            total_replacements += len(report)
            details[str(md.relative_to(WIKI))] = report

    print(f"Files changed: {total_changed}")
    print(f"Total replacements: {total_replacements}")
    for f, reps in details.items():
        print('---', f)
        for old, new in reps:
            print(f"{old} -> {new}")

if __name__ == '__main__':
    main()
