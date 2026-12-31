"""put(path, text): a tool's settings file gets its new text whole, or keeps the old one (W24).

Imported by the three wires (runtime/bindings/*/wire) for settings.json, hooks.json and config.json. Until W24
they wrote with open(path, "w"), which empties the file first: a tool or a second install that read it in that
moment found a part, and an install that was stopped there left it cut short. Standard library only.

The text goes into a private copy beside the file, and one rename puts that in place. Through a link the file
that it points to is replaced, so the link stays a link. The file keeps its mode and its owner. A rename gives
the name a new file, so it does not keep an ACL or extended attributes that you gave it (set them again after an
install that changed the file), and another hard link to the old one keeps the old text. An install that is killed can leave
a private copy behind, <file>.tmp.<number>: no later install reads it or trips over it, and it can be deleted."""
import os
import shutil


def put(path, text):
    """Raises OSError, with the file as it was, when the text cannot be written."""
    real = os.path.realpath(path)
    old = os.stat(real) if os.path.exists(real) else None
    # A write-protected file is refused, as before: a rename would replace it without a word. A link that leads
    # nowhere (a loop) goes the old way too. Both are for the last lines, where the system says no.
    if not os.path.islink(real) and (old is None or os.access(real, os.W_OK)):
        try:
            tmp = _private(real)
        except OSError:
            tmp = None   # no file can be made in that folder
        if tmp:
            try:
                if old:
                    os.chmod(tmp, 0o600)   # until it has the file's own mode: the text can be private
                with open(tmp, "w") as f:
                    f.write(text)          # a full disk stops here, before the file is touched
                if _rename(tmp, real, old):
                    return
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
    # The folder cannot be written, or the system refused the rename: written in place, as before W24.
    with open(path, "w") as f:
        f.write(text)


def _private(real):
    """A new, empty file beside the real one that is this process's alone ("x": the kernel gives a name once)."""
    n = 0
    while True:
        tmp = f"{real}.tmp.{os.getpid()}.{n}"
        try:
            open(tmp, "x").close()
            return tmp
        except FileExistsError:
            n += 1


def _rename(tmp, real, old):
    """True when tmp now stands at real, with the old file's owner and mode."""
    try:
        if old:
            if hasattr(os, "chown"):   # not on Windows. Matters when root runs the install
                os.chown(tmp, old.st_uid, old.st_gid)
            shutil.copymode(real, tmp)
        os.replace(tmp, real)
        return True
    except OSError:
        return False
