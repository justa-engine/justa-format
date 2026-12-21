# Contributing to Justa

Thank you for your interest. We welcome bug reports, questions, conformance
cases, documentation fixes and code.

## Reporting bugs and asking questions

Open an issue at <https://github.com/justa-engine/justa-format/issues>. For a
bug, include:

* the smallest `.justa` or JSONL file that shows the problem;
* the command or code you ran;
* what you expected, and what happened instead.

If two readers disagree about a status, that is a bug in one of them or in the
specification. Please report it.

## Development setup

```bash
git clone https://github.com/justa-engine/justa-format
cd justa-format
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Pull requests

* Open an issue first for anything larger than a small fix, so that the design
  can be agreed before you write code.
* Add tests. A change to status semantics needs a new conformance case in
  `conformance/cases` and a matching update to `docs/spec.md`.
* Keep `justa_format.engine` free of I/O and model calls.
* Update `CHANGELOG.md` under "Unreleased".
* If you used generative AI tools, say so in the pull request and add a line to
  `AI_USAGE.md` (see that file for the format).

## Changes to the format

Until 1.0 the format may change, but every change must:

1. update `docs/spec.md`;
2. add or update conformance cases;
3. state in the changelog whether existing files are still read the same way.

## Code of conduct

Everyone taking part in this project must follow the
[code of conduct](CODE_OF_CONDUCT.md).
