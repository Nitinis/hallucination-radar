# Contributing

Thanks for helping. Keep changes small and focused.

## Setup

See [docs/installation.md](docs/installation.md). Use Python 3.12 and a virtual environment.

## Rules

- Run the tests for the part you change: `python -m pytest redactor/tests` or `python -m pytest backend/tests`. Run one suite at a time.
- Never commit secrets, `.env`, `*.db`, or real community reports. Test secrets must be fake.
- Do not add a command to the docs for a part that is not built yet.
- Mark anything you did not check as UNVERIFIED.
- Report security problems privately. See `SECURITY.md`.

## Pull requests

1. One topic per PR.
2. Add or update a test for new logic.
3. Say what you ran and what you did not.

By contributing, you agree your code is licensed under Apache-2.0.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
