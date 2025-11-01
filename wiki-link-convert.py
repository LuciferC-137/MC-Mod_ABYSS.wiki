#!/usr/bin/env python3
import os
import re
import sys
import json
import argparse
from urllib.parse import urlsplit, urlunsplit

# Convert links for GitHub Wiki:
#   to-root  : filesystem-style -> root-based (Blocks.md -> Blocks, ../assets/x.png -> assets/x.png)
#   to-local : root-based -> filesystem-style, computed per file (Blocks -> ../general/Blocks.md, assets/x.png -> relative path)
#
# Examples:
#   python3 ./wiki-link-convert.py --wiki-dir . --direction to-root --write-mapping mapping.json
#   python3 ./wiki-link-convert.py --wiki-dir . --direction to-local

SKIP_SCHEMES = ('http://', 'https://', 'mailto:', 'data:')

# Markdown: capture full [text](url "title") including closing ')'
MD_LINK_RE = re.compile(r'(!?\[[^\]]*\]\()([^)\s]+)(\s+"[^"]*")?\)')
# HTML attributes
HTML_SRC_RE = re.compile(r'(\bsrc\s*=\s*["\'])([^"\']+)(["\'])', re.IGNORECASE)
HTML_HREF_RE = re.compile(r'(\bhref\s*=\s*["\'])([^"\']+)(["\'])', re.IGNORECASE)

def is_external_or_anchor(url: str) -> bool:
    if not url:
        return True
    if url.startswith(SKIP_SCHEMES):
        return True
    if url.startswith('#'):
        return True
    return False

def split_path_suffix(url: str):
    parts = urlsplit(url)
    path = urlunsplit(('', '', parts.path, '', ''))
    suffix = ''
    if parts.query:
        suffix += '?' + parts.query
    if parts.fragment:
        suffix += '#' + parts.fragment
    return path, suffix

def norm_slashes(p: str) -> str:
    return p.replace('\\', '/')

def build_page_index(wiki_dir: str):
    # Map page name (basename without .md) -> relative path (with forward slashes)
    index = {}
    dups = {}
    for root, _, files in os.walk(wiki_dir):
        for name in files:
            if not name.lower().endswith('.md'):
                continue
            page = name[:-3]
            rel = os.path.relpath(os.path.join(root, name), wiki_dir)
            rel = norm_slashes(rel)
            if page in index and index[page] != rel:
                dups.setdefault(page, set()).add(index[page])
                dups[page].add(rel)
            else:
                index[page] = rel
    if dups:
        sys.stderr.write("Warning: duplicate page names found (resolution may be ambiguous):\n")
        for k, vs in dups.items():
            sys.stderr.write(f"  {k} -> {sorted(vs)} (using: {index.get(k)})\n")
    return index

def to_root_transform(url: str) -> str:
    path, suffix = split_path_suffix(url)
    n = norm_slashes(path)

    # Assets: keep only from last 'assets/' onward
    if 'assets/' in n:
        i = n.rfind('assets/')
        return n[i:] + suffix

    # Markdown pages: drop folders and .md
    if n.lower().endswith('.md'):
        base = os.path.basename(n)
        return base[:-3] + suffix

    # Leave HTML anchors, external, and already-root-based alone (handled by caller)
    return url

def to_local_transform(url: str, wiki_dir: str, src_md_path: str, page_index: dict) -> str:
    # Convert root-based to file-relative
    if is_external_or_anchor(url):
        return url

    path, suffix = split_path_suffix(url)
    n = norm_slashes(path)

    # Root-based asset like 'assets/...' -> relative path from current file
    if 'assets/' in n and not n.startswith(('.', '/')):
        i = n.rfind('assets/')
        asset_rel = n[i:]  # assets/...
        abs_target = os.path.join(wiki_dir, asset_rel)
        rel_from_src = os.path.relpath(abs_target, os.path.dirname(src_md_path))
        return norm_slashes(rel_from_src) + suffix

    # Page name (no slash, no .md) -> relative path to that .md from current file
    if '/' not in n and not n.lower().endswith('.md'):
        page = n
        target_rel = page_index.get(page)
        if target_rel:
            abs_target = os.path.join(wiki_dir, target_rel)
            rel_from_src = os.path.relpath(abs_target, os.path.dirname(src_md_path))
            return norm_slashes(rel_from_src) + suffix
        else:
            sys.stderr.write(f"Warn: page '{page}' not found for {src_md_path}\n")
            return url

    return url

def replace_markdown_links(text: str, transform):
    def repl(m):
        prefix, url, title = m.group(1), m.group(2), m.group(3) or ''
        new_url = transform(url)
        return f"{prefix}{new_url}{title})"
    return MD_LINK_RE.sub(repl, text)

def replace_html_attr(text: str, pattern, transform):
    def repl(m):
        pre, url, post = m.group(1), m.group(2), m.group(3)
        new_url = transform(url)
        return f"{pre}{new_url}{post}"
    return pattern.sub(repl, text)

def process_file(md_abs_path: str, wiki_dir: str, direction: str, page_index: dict, mapping: dict | None):
    with open(md_abs_path, 'r', encoding='utf-8') as f:
        content = f.read()

    if direction == 'to-root':
        base_transform = to_root_transform # type: ignore
    else:
        def base_transform(u):
            return to_local_transform(u, wiki_dir, md_abs_path, page_index)

    def record_transform(u):
        new_u = base_transform(u)
        # Record mapping for to-root for ALL non-external links (even if unchanged)
        if mapping is not None and direction == 'to-root' and not is_external_or_anchor(u):
            if u in mapping and mapping[u] != new_u:
                sys.stderr.write(f"Conflict for '{u}': '{mapping[u]}' vs '{new_u}' (keeping first)\n")
            else:
                mapping[u] = new_u
        return new_u

    out = replace_markdown_links(content, record_transform)
    out = replace_html_attr(out, HTML_SRC_RE, record_transform)
    out = replace_html_attr(out, HTML_HREF_RE, record_transform)

    if out != content:
        with open(md_abs_path, 'w', encoding='utf-8') as f:
            f.write(out)
        return True
    return False

def main():
    ap = argparse.ArgumentParser(description='Convert GitHub Wiki links between local filesystem and root-based forms.')
    ap.add_argument('--wiki-dir', default='.', help='Path to wiki root (default: .)')
    ap.add_argument('--direction', choices=['to-root', 'to-local'], required=True, help='Conversion direction.')
    ap.add_argument('--write-mapping', default=None, help='If set (with to-root), write a JSON mapping of original->root-based links.')
    args = ap.parse_args()

    wiki_dir = os.path.abspath(args.wiki_dir)
    page_index = build_page_index(wiki_dir)

    mapping = {} if args.write_mapping and args.direction == 'to-root' else None

    changed = 0
    for root, _, files in os.walk(wiki_dir):
        for name in files:
            if not name.lower().endswith('.md'):
                continue
            md_abs = os.path.join(root, name)
            if process_file(md_abs, wiki_dir, args.direction, page_index, mapping):
                changed += 1

    if mapping is not None:
        out_path = os.path.join(wiki_dir, args.write_mapping) if not os.path.isabs(args.write_mapping) else args.write_mapping
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(mapping, f, indent=2, ensure_ascii=False)
        print(f"Wrote mapping with {len(mapping)} entries to {out_path}")

    print(f"Done. Files changed: {changed}")

if __name__ == '__main__':
    main()