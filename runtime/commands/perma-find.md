---
description: "Find where a person (or any sensitive string) appears in Permanence — every stream's files, the local files git ignores (except machinery caches), file names, and optionally git history. Read-only. Trigger phrases: \"where does Permanence mention\", \"find everything about\", \"who is in Permanence\"."
---

# /perma-find — where does someone appear?

For data protection: what does Permanence hold about a person, and where? It is also how you find
everything before erasing or correcting it.

## How to run it

1. **Ask for the identifiers if they weren't given.** A person can appear as a full name, a first name,
   initials, an email address. Every alias goes in one run: `~/permanence/runtime/perma-find.sh "<name>" "<initials>" "<email>"`.
   - Add `--history` to search git history too, the reflog included (the commits that changed how often
     it appears, and commit messages that name it; both match inside words).
   - Add `--partial` only if they ask to match inside words; the default is whole words.
   - Add `--all` to list every match; by default each file shows its count and first 2 lines.
2. **`--people` with no subject** lists everyone named in a PEOPLE.md: `~/permanence/runtime/perma-find.sh --people`.
3. **Show the output as it is.** Don't summarise away the counts or the file list.
4. **Say what it cannot find**, once, plainly, after the output. It finds the identifiers given, also
   across a line break or spelled with a curly apostrophe. It cannot find: a person it wasn't told
   about; a description that identifies someone without naming them; anything outside `~/permanence`;
   folders behind a link that leads outside it; binary files; in history, a name that was only ever
   in an old file name. Whatever it skipped (binary or unreadable files, links to folders outside
   Permanence) is named under "Not searched"; repeat that part.

## Guardrails

- **Read-only.** Never edit, move or delete anything because of what it found. Erasing is a separate,
  deliberate act the owner starts.
- **Gentle register** if you comment on what it found about a person; the people-rule applies.
- The output can contain personal data. Keep it in this conversation; never copy it into a project
  repo or another stream (one-way flow).

If `~/permanence` is missing, say so plainly.
