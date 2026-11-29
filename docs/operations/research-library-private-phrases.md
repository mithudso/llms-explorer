---
title: Private phrases in the research library
type: operation
created: 2026-11-28
updated: 2026-11-28
sources:
  - code: hub/research-library/src/research_library_service/terms.py
  - code: hub/research-library/src/research_library_service/purge.py
  - code: hub/research-library/src/research_library_service/purge_rows.py
  - code: hub/research-library/src/research_library_service/redact_rows.py
  - code: hub/research-library/src/research_library_service/runs.py
  - code: hub/research-library/README.md
verified_at: f05b5d12
---

# Private phrases in the research library

A private phrase is a customer name or a forbidden topic that must not sit in the library. The
operator gives the phrases in a file, one per line. They are never stored in the library, logged
or returned: every command answers in counts. All four commands run only on the library's own
machine (`hub/research-library/src/research_library_service/service.py:245`), never through MCP.
The exact command lines are in the [library README](../../hub/research-library/README.md).

## Which command

| Need | Command | What it changes |
|---|---|---|
| Know where a phrase sits | `find-terms` | Nothing. `--bodies` also reads file and snapshot bodies. |
| Remove a concept that names a customer | `purge-concepts` | Erases the concept with its history and its identity in other concepts. |
| Remove a run, a source or a receipt | `purge-rows` | Erases a run whole, with its saved progress. |
| Keep a run and remove only the phrase | `redact-rows` | Masks the phrase in place. Nothing is erased. |

## How a phrase is matched

`compile_terms` (`hub/research-library/src/research_library_service/terms.py:30`) matches whole
words and phrases without regard to case. The words of a phrase may be joined by white space,
a hyphen or an underscore, so `Acme Corp` is also found in `c:acme-corp-renewal`.

## What a redaction keeps

`redact_rows` (`hub/research-library/src/research_library_service/redact_rows.py`) writes a mask
that is as long as the text it replaces, in characters and in UTF-8 bytes, and keeps white
space. A file therefore keeps its size, its 512 KB parts and its search units keep their
boundaries, and only the parts and units that held a phrase are written again.

A file is named by the hash of its original body, and other rows refer to it by that name. The
name and `body_utf8_sha256` stay. The file's row gains `redaction.stored_utf8_sha256`, the hash
of the body now stored, which the reader checks instead
(`_stored_sha`, `hub/research-library/src/research_library_service/runs.py:87`).

> ⚠️ After a redaction `body_utf8_sha256` no longer describes the stored text. Compare a body
> you read with `redaction.stored_utf8_sha256` when the row has `redaction`.

> ⚠️ A publisher's or a compiler's own check of a masked file fails
> (`hub/research-library/src/research_library_service/publication_archive.py:392`), and a local
> archive no longer verifies against its source files. This is intended: the file is no longer
> what they wrote. Compile or publish again when the output is still needed.

> ⚠️ What names a row is never masked: a ledger key, an owner label, a file's name, kind and
> metadata, a field name, and every source. They are counted under `left`. Use `purge-rows` for
> those.

> ⚠️ One pass is not proof. A row that a writer saved while the command read is counted under
> `changed_meanwhile` and left, and a file indexed in that moment keeps search units of its old
> text until the next pass. Run it until `masked` is empty.

> ⚠️ `body_utf8_sha256` still names the original body, and a mask shows the length of what it
> hides. A reader of the library could test a guessed phrase against that hash. When that is
> not acceptable, erase the run with `purge-rows` instead.

> ⚠️ The search indexes embed every replaced search unit again, and the database bills that.
> The dry run reports `files.search_unit_characters`, from which the cost follows.

> ⚠️ `--journal-file` receives each original text with its place. It is the one copy of what was
> masked and it holds the phrases. Keep it out of every repository, report and upload.

## Order of work

1. `find-terms --bodies` to see what holds a phrase.
2. `purge-concepts` for concepts. A purge of a concept cannot be redone as a redaction.
3. `redact-rows` without `--apply`, then with it until `masked` is empty, for the runs to
   keep; or `purge-rows` for runs that may go. Do it while nothing archives or publishes files.
4. `find-terms --bodies` again. It is the independent check that nothing is left.
