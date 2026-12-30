# TrendKnip

SPECIFICATION.md leads. Read that document completely before you start.

## Way of working

- Work out all phases of chapter 14 in order, from phase 0 up to and including phase 7.
- Make a separate branch and pull request for each phase. Build each next phase on the previous branch. Do not merge pull requests into `main` yourself.
- A phase is done when its acceptance criteria are met. If you cannot test a criterion here, say so in the pull request.
- Keep track in `docs/PROGRESS.md` of what is done, what is still to do, and what the owner has to test.
- If you deviate from the specification, change that document first, in the same pull request.
- For open decisions, use the advice in chapter 15.2 and report that. Stop and ask when a choice costs money, makes something public, or cannot be undone.

## Rules

- YouTube import with yt-dlp exactly as described in 7.2 and not before phase 4. Always behind the choice of rights, without working around bot checks or login walls.
- Documents and pull requests in English. Code and comments in English. Texts in the interface through i18n, in Dutch and English.
- Never put keys, videos, or model files in the repository.
- Code taken from others: name the origin and licence in `THIRD_PARTY_NOTICES.md`.
- Run lint, type checks, and tests before every pull request. Report what was not tested.
- macOS and Windows cannot be tested in a cloud session. Say so, and use GitHub Actions. The repository is private, so macOS and Windows runners cost credit: only start them by hand or with a version tag.
