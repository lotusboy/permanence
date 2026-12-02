---
description: "Find where a person (or any sensitive string) appears in Permanence — every file git lists (ignored files too), every file and folder name, each nested repository, and with --history every object in git history and every file in each .git folder. Every entry on disk has its name matched, and every file is searched or named. Read-only. Trigger phrases: \"where does Permanence mention\", \"find everything about\", \"who is in Permanence\"."
---

# /perma-find — where does someone appear?

For data protection: what does Permanence hold about a person, and where? It is also how you find
everything before erasing or correcting it.

## How to run it

1. **Ask for the identifiers if they weren't given.** A person can appear as a full name, a first name,
   initials, an email address. Every alias goes in one run: `~/permanence/runtime/perma-find.sh "<name>" "<initials>" "<email>"`.
   - If the owner runs it in a terminal themselves, tell them to run it with no terms:
     `~/permanence/runtime/perma-find.sh` asks for them at a prompt, one per line, and a blank line
     starts the search. The terms then stay out of shell history; a term typed on the command line is
     saved there. With `-`, it reads terms from standard input, one per line, to its end, and adds
     them to any terms on the command line. A term read that is not valid UTF-8 stops it (exit 2). With no terms, no `-` and no terminal, it prints its usage line and exits 2.
   - When you (the agent) run it, always pass the terms on the command line. Never run it with no
     terms: it would print its usage line and stop.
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
   The line "On disk (counted by find): ..." shows that every entry's name was matched, and where
   every file went (searched, named, or both). `find`, a separate program, lists them. If a line
   starting "WARNING" appears, repeat it: an entry `find` sees was not matched, searched or named, or
   the other way round. If a line starting "Not readable:" appears, repeat it: those folders' names
   were matched, but nothing inside them could be seen.
4. **Repeat two sections plainly**, after the output:
   - "Named, not searched": what it saw but could not fully search (links, binary and compressed
     files, FIFOs and other special files, unreadable files, folders it cannot read or enter, git
     stores it could not fully read or did not give to git, and without `--history` the git folders).
     Its heading counts the items not searched, and then the items searched and also named (binary
     files, files git does not list).
   - "For the erasure tool": files with NUL bytes, matching file names, and nested repositories.
   - In both name lists, a folder whose own name matches is listed once, with a count of the entries
     inside it. An entry whose own name also matches is listed on its own line.
5. **Say what it cannot find**, once. It cannot find: a person it wasn't told about; a description that
   identifies someone without naming them; anything outside `~/permanence`; text inside compressed
   files; a name whose words touch with nothing between them (`AliceSmith`); a name in an encoding other than UTF-8, Windows-1252 (Latin-1), UTF-16 or JSON's `\uXXXX` escapes; a
   name written as HTML entities (`&eacute;`, `&nbsp;`) or %-encoding (`%C3%A9`, `%20`); an object
   git's folder listings refer to but that is missing from the store. Without `--history`, it does
   not search git history.

## What counts as a match

- Case does not matter, letter by letter (non-ASCII letters too). It is not full case folding:
  "ß" does not match "SS".
- An accented letter matches however it is stored (composed or decomposed).
- Words match across any run of whitespace (a line break and a non-breaking space too), punctuation
  (`-`, `_`, `/`, `.`, `—`, `·` and the rest), or any other ASCII character that is not a letter or
  digit (`+`, `|`). So a name in a link or a path is found: `[notes](alice-smith.md)`, `/alice_smith/`.
- Because any of these joins two words, a match can cross a comma ("Sam, Lee and Ann" matches "Sam
  Lee"), the end of a sentence ("met Sam. Lee said"), table cells (`| Sam | Lee |`) or folders in a path
  (`acme/sam/lee.md`). These are extra matches; read them before acting on them.
- Words match across JSON's escaped form of whitespace or non-ASCII punctuation: `\n`, `\r`, `\t`, `\f`,
  and `\uXXXX` (`\u00A0`, `\u2014`), in either case of hex. JSON inside a JSON string has more
  backslashes (`\\n`); any number match. A backslash on its own joins too, but not where it starts an
  escape: `Bo\tom` does not match "Bo Tom".
- Words match across a line break and the line-number prefix of Claude Code's file-read output: spaces,
  the line number, then a TAB (or "→" in older versions), raw or JSON-escaped (`\n    13\t`). So a name
  that wraps in a note is found where a file-read output of that note was saved.
- A straight apostrophe matches a curly one.
- A non-ASCII letter also matches in JSON's `\u00e9` form.
- Each file's number is its number of matches.
- Whole words: a match may not touch an ASCII letter or digit. So "Al" matches "Al_x" and "caféAl",
  but not "also". A JSON escape (such as `\n` or `\u201c`) is a word edge too, so "Al" matches in
  `\nAl`. This can give an extra match; it never hides one. A Latin subject next to an
  accented letter matches too: "Jo" matches in "Joëlle".
- There is no exception by name, suffix or kind: `.DS_Store`, `*.lock`, `__pycache__/` and `*.pyc` are
  searched like any other file, and every folder's name is matched, empty or not.

## Guardrails

- **Read-only.** Never edit, move or delete anything because of what it found. Erasing is a separate,
  deliberate act the owner starts.
- **Gentle register** if you comment on what it found about a person; the people-rule applies.
- The output can contain personal data. Keep it in this conversation; never copy it into a project
  repo or another stream (one-way flow).

If `~/permanence` is missing, say so plainly.
