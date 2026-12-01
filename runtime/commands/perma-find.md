---
description: "Find where a person (or any sensitive string) appears in Permanence — every file git lists (ignored files too, except machinery caches), every file name, each nested repository, and with --history every object in git history and every file in each .git folder. Every file on disk is searched or named. Read-only. Trigger phrases: \"where does Permanence mention\", \"find everything about\", \"who is in Permanence\"."
---

# /perma-find — where does someone appear?

For data protection: what does Permanence hold about a person, and where? It is also how you find
everything before erasing or correcting it.

## How to run it

1. **Ask for the identifiers if they weren't given.** A person can appear as a full name, a first name,
   initials, an email address. Every alias goes in one run: `~/permanence/runtime/perma-find.sh "<name>" "<initials>" "<email>"`.
   - Add `--history` to search git history too. It reads every object in each git store: every old
     version of every file, every old file name, every commit message and author line, the stash, the
     reflog and objects nothing points to. A git store is a `.git` folder, a bare repository, or a
     submodule's store in `.git/modules`. It also searches every other file in each git folder
     (config, refs, logs, messages such as MERGE_MSG).
   - Add `--partial` only if they ask to match inside words. The default is whole words.
   - Add `--all` to list every item. By default each list shows its count and its first 15 items, and
     each file shows its first 2 lines.
2. **`--people` with no subject** lists everyone named in a PEOPLE.md: `~/permanence/runtime/perma-find.sh --people`.
   A PEOPLE.md that is a link to a file outside Permanence, or to nothing, is named, not read; repeat that.
3. **Show the output as it is.** Don't summarise away the counts, the lists, or the lines at the end:
   "Total", "Searched", "On disk" and any "WARNING" lines.
   The line "On disk (counted by find): ..." shows where every file on disk went. `find`, a separate
   program, counts them. If a line starting "WARNING" appears, repeat it: some files were not
   accounted for, or a folder could not be read.
4. **Repeat two sections plainly**, after the output:
   - "Named, not searched": what it saw but could not fully search (links, binary and compressed
     files, FIFOs and other special files, unreadable files, folders it cannot read or enter, git
     stores it could not fully read or did not give to git, and without `--history` the git folders).
   - "For the erasure tool": files with NUL bytes, matching file names, and nested repositories.
5. **Say what it cannot find**, once. It cannot find: a person it wasn't told about; a description that
   identifies someone without naming them; anything outside `~/permanence`; text inside compressed
   files; a name split by anything but whitespace; a name in an encoding other than UTF-8,
   Windows-1252 (Latin-1), UTF-16 or JSON's `\uXXXX` escapes; a name written as HTML entities
   (`&eacute;`) or %-encoding (`%C3%A9`); an object git's folder listings refer to but that is
   missing from the store. Without `--history`, it does not search git history.

## What counts as a match

- Case does not matter, letter by letter (non-ASCII letters too). It is not full case folding:
  "ß" does not match "SS".
- An accented letter matches however it is stored (composed or decomposed).
- Words match across a line break or a non-breaking space.
- A straight apostrophe matches a curly one.
- A non-ASCII letter also matches in JSON's `\u00e9` form.
- Each file's number is its number of matches.
- Whole words: a match may not touch an ASCII letter or digit. So "Al" matches "Al_x" and "caféAl",
  but not "also". This can give an extra match; it never hides one.

## Guardrails

- **Read-only.** Never edit, move or delete anything because of what it found. Erasing is a separate,
  deliberate act the owner starts.
- **Gentle register** if you comment on what it found about a person; the people-rule applies.
- The output can contain personal data. Keep it in this conversation; never copy it into a project
  repo or another stream (one-way flow).

If `~/permanence` is missing, say so plainly.
