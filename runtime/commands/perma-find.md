---
description: "Find where a person (or any sensitive string) appears in Permanence — every file git lists (ignored files too, except machinery caches), every file name, each nested repository, and with --history every object in git history. Read-only. Trigger phrases: \"where does Permanence mention\", \"find everything about\", \"who is in Permanence\"."
---

# /perma-find — where does someone appear?

For data protection: what does Permanence hold about a person, and where? It is also how you find
everything before erasing or correcting it.

## How to run it

1. **Ask for the identifiers if they weren't given.** A person can appear as a full name, a first name,
   initials, an email address. Every alias goes in one run: `~/permanence/runtime/perma-find.sh "<name>" "<initials>" "<email>"`.
   - Add `--history` to search git history too. It reads every object in each repository's store: every
     old version of every file, every old file name, every commit message and author line, the stash,
     the reflog and objects nothing points to.
   - Add `--partial` only if they ask to match inside words. The default is whole words.
   - Add `--all` to list every item. By default each list shows its count and its first 15 items, and
     each file shows its first 2 lines.
2. **`--people` with no subject** lists everyone named in a PEOPLE.md: `~/permanence/runtime/perma-find.sh --people`.
3. **Show the output as it is.** Don't summarise away the counts, the lists or the last two lines.
4. **Repeat two sections plainly**, after the output:
   - "Named, not searched": what it saw but did not search (links, compressed insides, unreadable files).
   - "For the erasure tool": files with NUL bytes, matching file names, and nested repositories.
5. **Say what it cannot find**, once. It cannot find: a person it wasn't told about; a description that
   identifies someone without naming them; anything outside `~/permanence`; text inside compressed
   files; a name split by anything but whitespace; a name in an encoding other than UTF-8,
   Windows-1252 (Latin-1) or UTF-16. Without `--history`, it does not search git history.

## What counts as a match

- Case does not matter, in any alphabet.
- An accented letter matches however it is stored (composed or decomposed).
- Words match across a line break or a non-breaking space.
- A straight apostrophe matches a curly one.
- Whole words: a match may not touch an ASCII letter or digit. So "Al" matches "Al_x" and "caféAl",
  but not "also". This can give an extra match; it never hides one.

## Guardrails

- **Read-only.** Never edit, move or delete anything because of what it found. Erasing is a separate,
  deliberate act the owner starts.
- **Gentle register** if you comment on what it found about a person; the people-rule applies.
- The output can contain personal data. Keep it in this conversation; never copy it into a project
  repo or another stream (one-way flow).

If `~/permanence` is missing, say so plainly.
