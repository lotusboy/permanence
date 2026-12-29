"""Write Permanence's commands as skills, one <name>/SKILL.md each, for a tool that reads skills.

Usage: install-skills.py <tool> <commands folder> <skills folder>
Run by: runtime/bindings/devin/wire and runtime/bindings/antigravity/wire. The step stood in both, word for
word, and a repair of one missed the other; so it is written once, here."""
import json, os, re, shutil, sys

HARNESS, cmd_src, skills_dst = sys.argv[1], sys.argv[2], sys.argv[3]

def extract_description(content):
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if m:
        dm = re.search(r'^description:\s*(.*)$', m.group(1), re.MULTILINE)
        if dm:
            raw = dm.group(1).strip()
            if raw.startswith('"') and raw.endswith('"'):
                try:
                    return json.loads(raw)
                except Exception:
                    pass
            return raw
    for line in content.splitlines():
        line = line.strip()
        if line.startswith('#'):
            return line.lstrip('#').strip()
        if line and line != '---':
            return line
    return "A Permanence command."

# No command shipped today carries a harness: line (grep -i 'harness:' runtime/commands/*.md finds
# nothing), so wanted() is true for every shipped command and the "skipped" line below is not
# printed for one. The filter stays: an owner's own command in runtime/commands/ that carries
# harness: for another tool is still skipped.
def only_for(content):
    """The harnesses a command is limited to (frontmatter `harness:`, one name or several separated
    by commas), or None when it runs anywhere."""
    m = re.match(r'^\ufeff?---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    hm = re.search(r'^\s*harness:\s*([^#\n]+)', m.group(1), re.MULTILINE | re.IGNORECASE) if m else None
    names = re.findall(r'[\w-]+', hm.group(1).lower()) if hm else []
    return names or None

def wanted(path):
    try:
        names = only_for(open(path).read())
        return names is None or HARNESS in names
    except Exception:
        return True   # unreadable: let the translation loop report it, as before

failed = []
for fname in sorted(os.listdir(cmd_src)):
    if not fname.endswith(".md"):
        continue
    if not wanted(os.path.join(cmd_src, fname)):
        print(f"  skill: {fname[:-3]} — skipped (needs another harness; see docs/TOOL-SUPPORT.md)")
        continue
    name = fname[:-3]
    src_path = os.path.join(cmd_src, fname)
    skill_dir = os.path.join(skills_dst, name)
    try:
        content = open(src_path).read()
        description = extract_description(content)
        os.makedirs(skill_dir, exist_ok=True)
        fm_lines = ["---", f"name: {name}", f"description: {json.dumps(description)}", "---", ""]
        body = re.sub(r'^---\s*\n.*?\n---\s*\n', '', content, count=1, flags=re.DOTALL)
        skill_md = os.path.join(skill_dir, "SKILL.md")
        if os.path.exists(skill_md):
            shutil.copy(skill_md, skill_md + ".perma-bak")
        marker = f"\n<!-- installed-from: ~/permanence/runtime/commands/{fname} -->\n"
        with open(skill_md, "w") as f:
            f.write("\n".join(fm_lines) + body + marker)
        print(f"  skill: {name}")
    except Exception as e:
        print(f"  skill: {name} — FAILED to write ({e})")
        failed.append(name)

# Cleanup: remove a previously-installed skill with no matching source anymore, but ONLY if it
# carries Permanence's own "installed-from" marker — never touch a user's own same-named skill.
# Without this, a renamed/removed command stayed installed forever on every machine that had
# already run wire once (Two-Pass review, 2026-09-14).
current_names = {fn[:-3] for fn in os.listdir(cmd_src)
                 if fn.endswith(".md") and wanted(os.path.join(cmd_src, fn))}
if os.path.isdir(skills_dst):
    for entry in sorted(os.listdir(skills_dst)):
        if entry in current_names:
            continue
        entry_path = os.path.join(skills_dst, entry)
        if not os.path.isdir(entry_path):
            continue
        try:
            existing = open(os.path.join(entry_path, "SKILL.md")).read()
        except Exception:
            continue
        # The marker must name THIS skill: a user's copy under another name keeps the old marker
        # text and is theirs. Files a user added beside SKILL.md are kept (review 2026-10-11, C1).
        if f"installed-from: ~/permanence/runtime/commands/{entry}.md " not in existing:
            continue
        if os.listdir(entry_path) == ["SKILL.md"]:
            shutil.rmtree(entry_path)
            print(f"  skill: {entry} — removed (no longer in runtime/commands/)")
        else:
            os.remove(os.path.join(entry_path, "SKILL.md"))
            print(f"  skill: {entry} — SKILL.md removed (no longer in runtime/commands/); your other files in {entry}/ kept")

if failed:
    sys.exit(1)
