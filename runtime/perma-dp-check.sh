#!/usr/bin/env bash
# perma-dp-check.sh — a data-protection check of this machine's Permanence (v1.16.0).
# ---------------------------------------------------------------------------------
# Why: data protection (GDPR Article 32) asks for "appropriate measures" around personal data. Most of
# them are this machine's settings, not Permanence's: full-disk encryption is the OS's switch. This
# script cannot set any of them. It checks each one and says what to do about a gap.
#
# Seven checks, each ✅ fine, ⚠️ look at it, ❌ a real gap, or ❓ can't tell (said plainly, never guessed):
#   1. Disk encryption. macOS: `fdesetup status` (still encrypting or decrypting is ⚠️, not ✅). Linux:
#      whether the volume holding ~/permanence sits on a LUKS (crypt) device, via `findmnt` and `lsblk`.
#      Windows (Git Bash): `manage-bde -status <drive>`, for the drive that holds ~/permanence.
#      Off is ❌: without it a lost laptop is a data breach; with it, generally not.
#   2. Not in a cloud-synced folder: a synced folder is a remote store by another name. It knows the
#      folders of iCloud, Dropbox, OneDrive, Google Drive, Box, Nextcloud, ownCloud, pCloud, MEGA,
#      Sync.com, Syncthing, Seafile, Tresorit and Proton Drive, by name; a service it does not know
#      passes. On macOS a path under ~/Documents or ~/Desktop is ❓, because macOS can sync those to
#      iCloud and only System Settings says whether it does.
#   3. Folder permissions: no one but the owner can read ~/permanence.
#   4. No remote can receive pushes. Every push address of every remote is checked. Only the exact
#      value update.sh writes on `_machinery` (DISABLED-private-notes-never-push) counts as disabled.
#   5. Backups: the newest ~/Backups/perma-*.bundle.age is at most 7 days old, and no unencrypted
#      perma-*.bundle sits beside it. Only ~/Backups/perma-* is looked at: not Time Machine, and not
#      other copies.
#   6. Each stream that has a PROJECT.md records its data-protection status there, on a line of the
#      form "Data protection: <value>" (SPEC.md), optionally bold, quoted (>) or a list item. The colon
#      is required; a placeholder ("<...>"), a line inside a fenced code block, and a line inside an
#      HTML comment do not count.
#   7. `git filter-repo` is installed: erasing a person's data from git history needs it.
#
# Read-only; changes nothing. Always exits 0. PERMA_DP_OS (Darwin, Linux, Windows) overrides the
# detected system, for tests.

PERMA="${PERMA_DIR:-$HOME/permanence}"
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ ! -d "$PERMA" ]; then echo "No Permanence at $PERMA."; exit 0; fi
command -v python3 >/dev/null 2>&1 || { echo "perma-dp-check: python3 is missing."; exit 0; }

python3 - "$PERMA" "$HERE/list-streams.sh" <<'PY'
import glob
import os
import platform
import re
import stat
import subprocess
import sys
import time

PERMA, LISTER = sys.argv[1], sys.argv[2]
HOME = os.path.expanduser("~")
OS = os.environ.get("PERMA_DP_OS") or platform.system()
if OS.startswith(("MINGW", "MSYS", "CYGWIN")):
    OS = "Windows"
results = []
DISABLED = "DISABLED-private-notes-never-push"  # the push address update.sh sets on _machinery
try:
    sys.stdout.reconfigure(errors="replace")  # a cp1252 console prints "?" for a mark, not a traceback
except (AttributeError, ValueError):
    pass


def report(mark, title, text, fix=None):
    results.append((mark, title, text, fix))


def run(*cmd):
    try:
        p = subprocess.run(list(cmd), capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        return p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.SubprocessError):
        return None, ""


def disk_encryption():
    t = "Disk encryption"
    if OS == "Darwin":
        code, out = run("fdesetup", "status")
        low = out.lower()
        if "decryption in progress" in low:  # checked before "On": fdesetup says both while it runs
            return report("⚠️", t, "FileVault is being turned off: the disk is decrypting.",
                          "If that was not meant, turn FileVault back on when it finishes.")
        if "in progress" in low:
            return report("⚠️", t, "FileVault is still encrypting the disk.", "Leave it to finish.")
        if "FileVault is On" in out:
            return report("✅", t, "FileVault is on.")
        if "FileVault is Off" in out:
            return report("❌", t, "FileVault is off: a lost or stolen laptop would expose everything in Permanence.",
                          "System Settings → Privacy & Security → FileVault → Turn On.")
        return report("❓", t, "can't tell: `fdesetup status` gave no answer.")
    if OS == "Linux":
        code, src = run("findmnt", "-n", "-o", "SOURCE", "--target", PERMA)
        src = src.strip().splitlines()[0] if src.strip() else ""
        src = re.sub(r"\[[^\]]*\]$", "", src)  # btrfs: /dev/sda2[/home] names a subvolume
        if code != 0 or not src.startswith("/dev/"):
            return report("❓", t, "can't tell which device holds Permanence.")
        code, types = run("lsblk", "-s", "-n", "-o", "TYPE", src)
        if code == 0 and "crypt" in types.split():
            return report("✅", t, "Permanence is on an encrypted (LUKS) volume.")
        if code == 0:
            return report("❌", t, "Permanence's volume (%s) is not encrypted." % src,
                          "Use full-disk encryption (LUKS); usually chosen when the system is installed.")
        return report("❓", t, "can't tell: `lsblk` gave no answer.")
    if OS == "Windows":
        m = re.match(r"^([A-Za-z]):", PERMA) or re.match(r"^/([A-Za-z])(/|$)", PERMA)  # D:\... or /d/...
        if not m:
            return report("❓", t, "can't tell which drive holds %s." % PERMA)
        drive = m.group(1).upper() + ":"
        code, out = run("manage-bde", "-status", drive)
        if "Protection On" in out:
            return report("✅", t, "BitLocker protection is on for %s." % drive)
        if "Protection Off" in out:
            return report("❌", t, "BitLocker protection is off for %s." % drive,
                          "Turn on BitLocker (Settings → Privacy & security → Device encryption).")
        return report("❓", t, "can't tell: `manage-bde` gave no answer (it needs an administrator shell).")
    return report("❓", t, "can't tell on this system (%s)." % OS)


# Folder names cloud services sync, matched as a whole path component, or as its start followed by a
# space or "-" ("Dropbox (Personal)", "OneDrive - Company"). Not complete: a service not named here passes.
CLOUD = ("iCloud Drive", "iCloudDrive", "Dropbox", "OneDrive", "Google Drive", "GoogleDrive", "My Drive",
         "Box", "Box Sync", "Nextcloud", "ownCloud", "pCloud", "pCloud Drive", "MEGA", "MEGAsync", "Sync",
         "Syncthing", "Seafile", "Tresorit", "Proton Drive")
CLOUD_NAMES = "iCloud, Dropbox, OneDrive, Google Drive, Box, Nextcloud, ownCloud, pCloud, MEGA, Sync.com, " \
              "Syncthing, Seafile, Tresorit, Proton Drive"


def cloud_folder():
    t = "Cloud-synced folder"
    fold = (lambda p: p.lower()) if OS in ("Darwin", "Windows") else (lambda p: p)  # case-insensitive disks
    real = fold(os.path.realpath(PERMA))
    move = "Move ~/permanence out of the synced folder."
    for p in ("Library/Mobile Documents", "Library/CloudStorage"):
        root = fold(os.path.realpath(os.path.join(HOME, p)))
        if real == root or real.startswith(root + os.sep):
            return report("⚠️", t, "Permanence is inside ~/%s, which a cloud service syncs off this machine." % p, move)
    for part in re.split(r"[\\/]", os.path.realpath(PERMA)):
        low = part.lower()  # a folder name is matched case-insensitively everywhere: a false alarm beats false comfort
        for n in (c.lower() for c in CLOUD):
            if low == n or low.startswith(n + " ") or low.startswith(n + "-"):
                return report("⚠️", t, "Permanence's path has a folder named \"%s\", which looks cloud-synced." % part, move)
    if OS == "Darwin":
        for p in ("Documents", "Desktop"):
            root = fold(os.path.realpath(os.path.join(HOME, p)))
            if real.startswith(root + os.sep):
                return report("❓", t, "can't tell: macOS may sync ~/%s to iCloud." % p,
                              "Check System Settings → Apple Account → iCloud → iCloud Drive → Desktop & Documents.")
    return report("✅", t, "Permanence is not inside any cloud-synced folder this check knows (%s)." % CLOUD_NAMES)


def permissions():
    t = "Folder permissions"
    if OS == "Windows":
        return report("❓", t, "can't tell on Windows from here.")
    mode = stat.S_IMODE(os.stat(PERMA).st_mode)
    if mode & 0o077:
        return report("⚠️", t, "other users on this machine can open %s (mode %o)." % (PERMA, mode),
                      "chmod 700 %s" % PERMA)
    return report("✅", t, "only you can open %s." % PERMA)


def remotes():
    t = "Remotes"
    code, out = run("git", "-C", PERMA, "remote")
    if code is None or code != 0:
        return report("❓", t, "can't tell: git could not list remotes.")
    live = []
    for name in out.split():
        c, urls = run("git", "-C", PERMA, "remote", "get-url", "--push", "--all", name)
        urls = [u.strip() for u in urls.splitlines() if u.strip()] if c == 0 else []
        bad = [u for u in urls if u != DISABLED]
        if bad or not urls:
            live.append("%s (%s)" % (name, ", ".join(bad) or "can't read its push address"))
    if live:
        return report("⚠️", t, "a remote can receive pushes: %s. Permanence would leave this machine." % ", ".join(live),
                      "Remove it: git -C %s remote remove <name>. /perma-upgrade fetches through `_machinery` "
                      "only, so removing `origin` does not affect upgrades. Or decide which streams may sync "
                      "first (SPEC.md, invariant 7: custody)." % PERMA)
    return report("✅", t, "no remote can receive pushes; Permanence stays on this machine.")


def backups():
    t = "Backups"
    folder = os.path.join(HOME, "Backups")
    enc = glob.glob(os.path.join(folder, "perma-*.bundle.age"))
    plain = glob.glob(os.path.join(folder, "perma-*.bundle"))
    if plain:
        return report("⚠️", t, "%d unencrypted backup%s in %s." % (len(plain), "" if len(plain) == 1 else "s", folder),
                      "Delete the unencrypted perma-*.bundle files; runtime/make-backup.sh writes encrypted ones.")
    if not enc:
        return report("⚠️", t, "no encrypted backup in %s." % folder, "Run ~/permanence/runtime/make-backup.sh.")
    newest = max(enc, key=os.path.getmtime)
    days = int((time.time() - os.path.getmtime(newest)) // 86400)
    if days > 7:
        return report("⚠️", t, "the newest encrypted backup is %d days old (%s)." % (days, os.path.basename(newest)),
                      "Run ~/permanence/runtime/make-backup.sh.")
    return report("✅", t, "an encrypted backup from %s. Only %s/perma-* was checked: not Time Machine, "
                  "and not other copies." % ("today" if days == 0 else "%d day%s ago" % (days, "" if days == 1 else "s"),
                                             folder))


RECORD = re.compile(r"^ {0,3}(?:[-*+] +)?(?:> *)*(?:[-*+] +)?(?:\*\*|__)?Data protection(?:\*\*|__)?:(?:\*\*|__)?(.*)$",
                    re.I)


def recorded(text):
    """True when a line outside fenced code and HTML comments reads "Data protection: <value>"."""
    kept, fence = [], None
    for ln in text.splitlines():
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", ln)
        if fence is None and m:
            fence = m.group(1)
            kept.append("")
        elif fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not ln.strip().strip(fence[0]):
                fence = None
            kept.append("")
        else:
            kept.append(ln)
    text = re.sub(r"<!--.*?(-->|$)", "", "\n".join(kept), flags=re.S)
    for ln in text.splitlines():
        m = RECORD.match(ln)
        if m:
            value = m.group(1).strip().strip("*_").strip()
            if value and not value.startswith("<"):
                return True
    return False


def records():
    t = "Data-protection records"
    out = subprocess.run(["bash", LISTER], capture_output=True, encoding="utf-8", errors="replace").stdout
    streams = [ln.split("\t", 1) for ln in out.splitlines() if "\t" in ln]
    missing, checked = [], []
    for name, folder in streams:
        try:
            with open(os.path.join(PERMA, folder, "PROJECT.md"), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue  # no PROJECT.md (perma-meta on a new install): nowhere to record it
        checked.append(name)
        if not recorded(text):
            missing.append(name)
    streams = checked
    if not streams:
        return report("✅", t, "no streams yet.")
    if missing:
        return report("⚠️", t, "not yet recorded in %d of %d streams: %s." % (len(missing), len(streams), ", ".join(missing)),
                      "Add a line to each PROJECT.md: \"Data protection: no third-party personal data.\" or "
                      "\"Data protection: client personal data; authorised YYYY-MM-DD by <role>; basis: <contract>.\"")
    return report("✅", t, "every stream (%d) records its data-protection status." % len(streams))


def filter_repo():
    t = "Erasure tool"
    code, out = run("git", "filter-repo", "--version")
    if code == 0:
        return report("✅", t, "git filter-repo is installed: erasing a person's data from git history needs it. "
                      "The reflog, backups and any other copies need handling too.")
    return report("⚠️", t, "git filter-repo is not installed; erasing a person's data from git history needs it.",
                  "brew install git-filter-repo   (or: pip install git-filter-repo)")


for check in (disk_encryption, cloud_folder, permissions, remotes, backups, records, filter_repo):
    try:
        check()
    except Exception as e:
        report("❓", check.__name__.replace("_", " "), "can't tell: the check failed (%s)." % type(e).__name__)

print("Data-protection check — %s" % PERMA)
for mark, title, text, fix in results:
    print("%s %s: %s" % (mark, title, text))
    if fix:
        print("   Fix: %s" % fix)
n = lambda m: sum(1 for r in results if r[0] == m)
print("Summary: %d fine, %d to look at, %d gap%s, %d can't tell." % (
    n("✅"), n("⚠️"), n("❌"), "" if n("❌") == 1 else "s", n("❓")))
print("Not legal advice: these are the technical measures. Whether a stream's personal data belongs in "
      "Permanence at all is a question for whoever owns data protection for that work.")
PY
exit 0
