# Rules for coding agents

These rules apply to every pull request, whichever tool wrote it. They are not all checked by CI, so a green pull request can still break them. [docs/development.md](docs/development.md) explains how to run everything named here.

## Before you open a pull request

- **Work on a branch from `origin/main`.** `main` takes pull requests only.
- **Run the whole test suite once in one process**, as CI does: `python -m pytest`.
- **Run the replay check if you changed the engine**: any module in `src/` outside `src/gui/`, or a table in `data/`. It compares every fight of the maintainer's own logs before and after your change. See [Replay check](docs/development.md#replay-check).
  - Always run `--set quick`.
  - Run `--set full` as well when the change touches fight boundaries, the roster or what a fight's entry holds.
  - Add `--speed` when the change touches what the engine does with every line. See [The speed](docs/development.md#the-speed).
  - Paste the report's *For the pull request* block into the description as it is, and say which fields you meant to change. Do not replace it with a summary.
  - Claim only what the set you ran can show. "No uptime changes" after `--set quick` is true of that set's logs, not of every log.
  - The logs are on the maintainer's machine. If you cannot reach them, say in the pull request that the check was not run, so that someone runs it before the merge.
- **Add a changelog fragment** in [changelog.d/](changelog.d/README.md), or the `no-changelog` label for a change the app's users would not notice. Only the release commit edits `CHANGELOG.md` and `docs/design.md`.
- **Put the reasoning in the docstring** of the code it explains, with the measurements behind it. `docs/design.md` is built from those.

## When you open it

- **Get a critical review straight away, from a reviewer that did not write the change** and has not been told your conclusions: a new session, another agent or a person.
  - It looks for wrong results first, then for behaviour the description leaves out, gaps in the tests, and whether the change does what its issue asked.
  - Its findings go on the pull request.
- **Answer every finding on the pull request before the merge**: fixed, naming the commit, or declined, with the reason.
- **Review again only if the pull request changes in substance.** A merge of `main` needs no new review, nor does a release commit.

## Merging and releasing

- **Merge only when the maintainer asks**, with every required check green and every finding answered.
- **Run the replay check with `--set full --speed` before a release**, and give its result in the release's pull request.
- **Every release is a beta first.** Only the maintainer decides when one becomes Stable. See [Releasing](docs/development.md#releasing).

## Keep players private

Encounter logs hold other people's names and account handles. Never put them, or a log, in a commit, an issue or a pull request. The replay report's lines above its last block can hold names.
