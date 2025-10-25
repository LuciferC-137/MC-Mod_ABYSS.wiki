# python
"""
Usage:
  python3 scripts/refactor_wiki.py MC-Mod_ABYSS.wiki mapping.json

mapping.json example:
{
  "Abyss-Dimension.md": "dimension/Abyss-Dimension.md",
  "Abyss-Diver.md": "items/Abyss-Diver.md"
}
"""
import sys, os, json, re, subprocess
from pathlib import Path

def is_git_repo(p:Path):
    return (p / ".git").exists()

def git_mv(src, dst):
    try:
        subprocess.run(["git","mv",src,dst], check=True)
        return True
    except Exception:
        return False

def safe_mv(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(src, dst)
    except Exception as e:
        print("mv error:", e)

def replace_links_in_file(path:Path, mapping):
    text = path.read_text(encoding="utf-8")
    orig = text
    for old_fname, new_rel in mapping.items():
        old_basename = Path(old_fname).name
        old_slug = old_basename[:-3] if old_basename.lower().endswith(".md") else old_basename
        alt_space = old_slug.replace('-', ' ')
        new_slug = Path(new_rel).with_suffix('').as_posix()  # folder/.../Name (no .md)
        # 1) Markdown links with filename or without extension
        # ( ...Abyss-Dimension.md) or ( ...Abyss-Dimension)
        text = re.sub(r'\]\(\s*([^)\s]*?/)?' + re.escape(old_basename) + r'\s*\)',
                      lambda m: '](%s)' % (os.path.relpath(Path(m.group(0)).parent if False else Path(new_rel), path.parent).replace('\\','/')), text)
        text = re.sub(r'\]\(\s*' + re.escape(old_slug) + r'(\.md)?\s*\)',
                      lambda _ : '](%s)' % os.path.relpath(Path(new_rel), path.parent).replace('\\','/'), text)
        # 2) Wiki-style links [[Abyss-Dimension]] or [[Abyss Dimension]]
        text = re.sub(r'\[\[' + re.escape(old_slug) + r'(\|[^\]]+)?\]\]',
                      lambda m: '[[' + new_slug + (m.group(1) or '') + ']]', text)
        text = re.sub(r'\[\[' + re.escape(alt_space) + r'(\|[^\]]+)?\]\]',
                      lambda m: '[[' + new_slug + (m.group(1) or '') + ']]', text, flags=re.IGNORECASE)
        # 3) Raw references (Abyss-Dimension.md) or plain links in text (best-effort)
        text = text.replace(old_basename, os.path.basename(new_rel))
        text = text.replace(old_slug, Path(new_rel).with_suffix('').name)
    if text != orig:
        path.write_text(text, encoding="utf-8")
        return True
    return False

def main():
    if len(sys.argv) < 3:
        print("Usage: refactor_wiki.py <wiki-folder> <mapping.json>")
        return
    wiki_folder = Path(sys.argv[1])
    mapping_file = Path(sys.argv[2])
    if not wiki_folder.exists():
        print("wiki folder not found:", wiki_folder)
        return
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    # 1) Move files (git mv if possible)
    for old, new in mapping.items():
        src = wiki_folder / old
        dst = wiki_folder / new
        if not src.exists():
            print("SKIP missing:", src)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if is_git_repo(wiki_folder):
            rel_src = os.path.relpath(src, wiki_folder)
            rel_dst = os.path.relpath(dst, wiki_folder)
            if git_mv(str(rel_src), str(rel_dst)):
                print("git mv", rel_src, "->", rel_dst)
            else:
                safe_mv(src, dst)
                subprocess.run(["git","add",str(rel_dst)], cwd=wiki_folder)
        else:
            safe_mv(src, dst)
            print("moved", src, "->", dst)
    # 2) Update links in all .md files
    changed = []
    for md in wiki_folder.rglob("*.md"):
        if replace_links_in_file(md, mapping):
            changed.append(md)
            if is_git_repo(wiki_folder):
                subprocess.run(["git","add", str(os.path.relpath(md, wiki_folder))], cwd=wiki_folder)
    print("Updated files:", len(changed))
    # 3) Commit changes if in a git repo
    if is_git_repo(wiki_folder):
        try:
            subprocess.run(["git","commit","-m","Refactor wiki: move pages and fix links"], check=True, cwd=wiki_folder)
            print("Committed changes. Push the wiki repo to update GitHub.")
        except Exception as e:
            print("git commit failed (maybe nothing to commit):", e)

if __name__ == "__main__":
    main()