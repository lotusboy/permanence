"""Write Permanence's commands as skills, one <name>/SKILL.md each, for a tool that reads skills.

Usage: install-skills.py <tool> <commands folder> <skills folder>
Run by: runtime/bindings/devin/wire and runtime/bindings/antigravity/wire. The step stood in both, word for
word, and a repair of one missed the other; so it is written once, here.

What must hold, and where it comes from:
1. An owner's text is kept, whichever step fails, but for one limit. An installed SKILL.md that no record vouches for, and that
   differs from the new text, is kept beside it BEFORE it is replaced; when it cannot be kept, it is not
   replaced (reviews S-4 and S-28). The limit: an edit saved in the moment between the read of a SKILL.md and
   its replacement, well under a millisecond, is lost. The commands block of the Claude Code wire has a
   limit of this kind too, between its copy and its replacement. That time is many times longer, some
   milliseconds, because it starts other programs there.
2. A backup never goes over a file that is there, nor through a link (S-4).
3. The record is a plain copy of the text as installed, in skills-perma-installed/. It stands OUTSIDE the
   skills folder, where a tool would load it. Without it, each release that changes a command would leave a
   needless backup (S-17). A plain copy, not a checksum: an empty or cut-short one matches by accident never.
4. The record is made from the text that was written, never read back from the installed copy, which the
   owner may edit meanwhile (W15).
5. The old record goes before the new text arrives (W15). A record that is a link, or that is also an
   installed SKILL.md, is no record: it is not read, removed or written (W15).
6. Bytes are compared, not text: a line that is not valid UTF-8 counts, and on Windows the line ends on the
   disk are not those in the program (W15).
7. The folder of a command that is no longer shipped is moved whole and nothing in it is deleted (S-12). It
   goes OUTSIDE the skills folder, for the reason in 3.
8. One skill or folder that fails does not stop the others; the exit code is then 1."""
import errno, itertools, json, locale, os, re, shutil, stat, sys, tempfile, time

HARNESS, cmd_src, skills_dst = sys.argv[1], sys.argv[2], sys.argv[3]
records = os.path.join(os.path.dirname(skills_dst), "skills-perma-installed")
gone = os.path.join(os.path.dirname(skills_dst), "skills-perma-removed")
COMMANDS = "~/permanence/runtime/commands/"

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

def say(line):
    """Print a line; a name that the output's encoding has no letter for is escaped, never a trace."""
    enc = sys.stdout.encoding or "utf-8"
    print(line.encode(enc, "backslashreplace").decode(enc))

def skill_bytes(name, src_path):
    """The SKILL.md for a command, as the bytes a text-mode write of it puts on this system's disk."""
    with open(src_path) as f:
        content, encoding = f.read(), f.encoding
    fm_lines = ["---", f"name: {name}", f"description: {json.dumps(extract_description(content))}", "---", ""]
    body = re.sub(r'^---\s*\n.*?\n---\s*\n', '', content, count=1, flags=re.DOTALL)
    marker = f"\n<!-- installed-from: {COMMANDS}{name}.md -->\n"
    return ("\n".join(fm_lines) + body + marker).replace("\n", os.linesep).encode(encoding)

def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()

def usable(record):
    """True when `record` may be read, removed and written: nothing is there yet, or a plain file of our
    own is, in a folder of our own. Not through a link, and not a file that is also an installed
    SKILL.md, this skill's or another's: that one can hold an owner's text."""
    if os.path.islink(records):
        return False
    if not os.path.lexists(record):
        return True
    st = os.lstat(record)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        return False
    for entry in os.listdir(skills_dst):
        try:
            if os.path.samestat(st, os.stat(os.path.join(skills_dst, entry, "SKILL.md"))):
                return False
        except OSError:
            pass
    return True

def retire(record, old):
    """Take the old record away before the new text arrives, so that it can never vouch for a later copy.
    True when it vouched for `old`, the installed bytes. One that can be neither removed nor emptied
    cannot be brought up to date either, so it vouches for nothing."""
    try:
        if not usable(record) or not os.path.lexists(record):
            return False
        try:
            vouched = old != b"" and read_bytes(record) == old
        except OSError:
            vouched = False
        try:
            os.remove(record)
        except OSError:
            open(record, "wb").close()
        return vouched
    except OSError:
        return False

def write_record(record, new):
    """Best effort: with no record, the next install keeps a copy that differs, which loses nothing."""
    try:
        os.makedirs(records, exist_ok=True)
        if usable(record):
            with open(record, "wb") as f:
                f.write(new)
    except OSError:
        pass

def keep(skill_md, old):
    """Write `old` beside SKILL.md under a name that no file has, and return that name. Mode "x" makes the
    file or fails, so no earlier backup is written over and no link is followed."""
    base = skill_md + ".perma-bak"
    stamped = f"{base}.{time.strftime('%Y%m%d%H%M%S')}"
    names = itertools.chain([base, stamped], (f"{stamped}.{n}" for n in itertools.count(1)))
    for path in names:
        try:
            f = open(path, "xb")
        except FileExistsError:
            continue
        try:
            with f:
                shutil.copymode(skill_md, path)
                f.write(old)
        except BaseException:
            os.remove(path)   # what a failed copy left is no backup
            raise
        return os.path.basename(path)

def install(name, src_path):
    """Write one skill. False when it could not be written, or an edited copy could not be kept."""
    skill_md = os.path.join(skills_dst, name, "SKILL.md")
    record = os.path.join(records, name + ".md")
    try:
        new = skill_bytes(name, src_path)
        os.makedirs(os.path.dirname(skill_md), exist_ok=True)
    except Exception as e:
        say(f"  skill: {name} — FAILED to write ({e})")
        return False
    kept = None
    try:
        old = read_bytes(skill_md) if os.path.exists(skill_md) else None
        if old is not None and not os.access(skill_md, os.W_OK):
            # Asked first: a locked copy that is backed up and then not replaced gets a backup each install.
            raise PermissionError(errno.EACCES, "it is write-protected", skill_md)
        if not retire(record, old) and old not in (None, new):
            kept = keep(skill_md, old)
    except OSError as e:
        say(f"  skill: {name} — FAILED to back up or replace the installed copy ({e}); left as it is, not replaced")
        return False
    if kept:
        say(f"  skill: {name} — the installed copy differed from this version; it is kept in {kept}")
    try:
        with open(skill_md, "wb") as f:   # through a link, which stays a link
            f.write(new)
    except OSError as e:
        # SKILL.md may now be empty or cut short. Permanence's text comes back with the next install; an
        # owner's is in the backup named above.
        say(f"  skill: {name} — FAILED to write ({e}); run the install again")
        return False
    write_record(record, new)
    say(f"  skill: {name}")
    return True

def markers(entry):
    """The marker that names this skill, in the encodings a SKILL.md of ours is most likely in. It is written
    in that of the locale of that day, which need not be today's, nor the one of file names. The list is short on
    purpose: in a rarer encoding one name's bytes can be another name's, and an owner's folder would be moved."""
    text = f"installed-from: {COMMANDS}{entry}.md "
    found = {os.fsencode(text)}
    for codec in ("utf-8", "latin-1", locale.getpreferredencoding(False)):
        try:
            found.add(text.encode(codec))
        except (LookupError, ValueError):   # Python does not know it, or it has not all of these letters
            pass
    return found

def is_ours(folder, entry):
    """True when SKILL.md, or an old backup where there is no SKILL.md, holds the marker that names THIS
    skill: a user's copy under another name keeps the old marker text and is theirs."""
    source = os.path.join(folder, "SKILL.md")
    if not os.path.lexists(source):
        source += ".perma-bak"
    try:
        content = read_bytes(source)
        return any(marker in content for marker in markers(entry))
    except OSError:
        return False

def move_out(folder, entry):
    """Move the folder of a command that is no longer shipped, whole, to a new folder of its own under
    `gone`. os.rename moves all of it or nothing; shutil.move can fail after the files have left."""
    if os.path.islink(folder):
        # Its real folder lives elsewhere (a dotfiles repository, say): not this step's to move.
        say(f"  skill: {entry} — a symbolic link to the skill of a command that is no longer shipped; left as it is (remove the link by hand if you no longer want it)")
        return True
    own = None
    try:
        os.makedirs(gone, exist_ok=True)
        own = tempfile.mkdtemp(prefix=f"{entry}.{time.strftime('%Y%m%d%H%M%S')}.", dir=gone)
        os.rename(folder, os.path.join(own, entry))
    except OSError as e:
        for empty in filter(None, (own, gone)):
            try:
                os.rmdir(empty)   # takes away an empty folder only
            except OSError:
                pass
        say(f"  skill: {entry} — no longer in runtime/commands/, and FAILED to move it out ({e}); left in place. Put right what the error names, or move {folder} by hand to any folder outside {skills_dst}")
        return False
    say(f"  skill: {entry} — no longer in runtime/commands/; moved, with every file in it, to {os.path.join(own, entry)}")
    return True

def main():
    try:
        files = [fn for fn in sorted(os.listdir(cmd_src)) if fn.endswith(".md")]
    except OSError as e:
        say(f"  skills: FAILED to read Permanence's commands ({e}); no skill was touched")
        return 1
    ok, current_names = True, set()
    for fname in files:
        name, src_path = fname[:-3], os.path.join(cmd_src, fname)
        if not wanted(src_path):
            say(f"  skill: {name} — skipped (needs another harness; see docs/TOOL-SUPPORT.md)")
            continue
        current_names.add(name)
        ok = install(name, src_path) and ok

    # Cleanup: without it, a renamed or removed command stayed installed forever on every machine that had
    # already run wire once (Two-Pass review, 2026-09-14).
    try:
        entries = sorted(os.listdir(skills_dst)) if os.path.isdir(skills_dst) else []
    except OSError as e:
        say(f"  skills: FAILED to look for the skills of commands no longer shipped ({e})")
        return 1
    for entry in entries:
        folder = os.path.join(skills_dst, entry)
        if entry not in current_names and os.path.isdir(folder) and is_ours(folder, entry):
            ok = move_out(folder, entry) and ok
    return 0 if ok else 1

sys.exit(main())
