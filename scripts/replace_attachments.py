#!/usr/bin/env python3
import re
from pathlib import Path

WIKI = Path(__file__).resolve().parents[1]
ASSETS_DIR = WIKI / 'assets'
PAT = re.compile(r'(!\[([^\]]*)\]\(|<img[^>]+src=")https://github.com/user-attachments/assets/[^")>]+')
# Also capture img src variation
IMG_SRC_PAT = re.compile(r'<img[^>]*src=["\'](https://github.com/user-attachments/assets/[^")>]+)["\'][^>]*>')
MARKDOWN_IMG_PAT = re.compile(r'!\[([^\]]*)\]\((https://github.com/user-attachments/assets/[^")>]+)\)')

# gather all asset files
asset_files = [p for p in ASSETS_DIR.rglob('*') if p.is_file()]
asset_map = {}
for p in asset_files:
    asset_map.setdefault(p.name.lower(), []).append(p)

# helper to find candidate
def find_asset_for_alt(alt):
    if not alt:
        return None
    name = alt.strip().lower()
    # normalize
    name = re.sub(r"[^a-z0-9._-]+", "_", name)
    candidates = []
    # direct exact name with common extensions
    exts = ['.png','.jpg','.jpeg','.webp','.svg']
    for ext in exts:
        key = (name + ext).lower()
        if key in asset_map:
            candidates.extend(asset_map[key])
    # basename match anywhere
    for fname, paths in asset_map.items():
        if fname.startswith(name) or name in fname:
            candidates.extend(paths)
    # unique
    if not candidates:
        return None
    # dedupe
    uniq = list(dict.fromkeys(candidates))
    if len(uniq) == 1:
        return uniq[0]
    # prefer exact startswith match
    for p in uniq:
        if p.name.lower().startswith(name):
            return p
    return None

replacements = []
skipped = []

md_files = list(WIKI.rglob('*.md'))
for md in md_files:
    if 'scripts' in str(md):
        continue
    txt = md.read_text(encoding='utf-8')
    orig = txt
    changed = False
    # handle markdown images
    for m in MARKDOWN_IMG_PAT.finditer(txt):
        alt = m.group(1)
        url = m.group(2)
        asset = find_asset_for_alt(alt)
        if asset:
            rel = asset.relative_to(WIKI).as_posix()
            new = f'!['+alt+']('+rel+')'
            txt = txt.replace(m.group(0), new)
            replacements.append((md.relative_to(WIKI).as_posix(), url, rel))
            changed = True
        else:
            skipped.append((md.relative_to(WIKI).as_posix(), url, alt))
    # handle <img src="..."> tags
    for m in IMG_SRC_PAT.finditer(txt):
        url = m.group(1)
        # try to extract alt from alt="..." if present
        alt_m = re.search(r'<img[^>]*alt=["\']([^"\']+)["\']', txt)
        alt = alt_m.group(1) if alt_m else ''
        asset = find_asset_for_alt(alt)
        if asset:
            rel = asset.relative_to(WIKI).as_posix()
            # replace the URL only
            txt = txt.replace(url, rel)
            replacements.append((md.relative_to(WIKI).as_posix(), url, rel))
            changed = True
        else:
            skipped.append((md.relative_to(WIKI).as_posix(), url, alt))
    if changed:
        md.write_text(txt, encoding='utf-8')

# print report
print('REPLACEMENTS:')
for f, old, new in replacements:
    print(f'{f}: {old} -> {new}')
print('\nSKIPPED (no unique asset found):')
for f, old, alt in skipped:
    print(f'{f}: {old} (alt="{alt}")')
print(f'\nSummary: {len(replacements)} replacements, {len(skipped)} skipped')
