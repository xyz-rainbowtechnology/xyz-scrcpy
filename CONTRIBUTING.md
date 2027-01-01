**English** | [Español](CONTRIBUTING.es.md)

# Contributing to xyz-scrcpy

Thanks for taking the time to contribute. Interactive Android scrcpy launcher and device monitor (Python 3.10+), with a neon TUI and cross-platform installers.

## License and contributions

By opening an issue or sending a pull request you accept the contribution clause in [LICENSE](LICENSE): you assign to Rainbow Technology all rights in your contribution, or, if that assignment is not effective, you grant a perpetual, irrevocable, exclusive license, and you warrant that you have the right to contribute it.

Please do not open a public issue for a security vulnerability; use the repository Security advisory form if it is available.

## Development setup

The default branch is `master`. Follow [README.md](README.md) for OS-specific install (`install_xyz.py`, `installer.sh`, or `installer.bat`). Third-party binaries under `vendor/` keep their upstream licenses; see [NOTICE](NOTICE).

CI is `.github/workflows/ci.yml`.

## Pull requests

1. Create a topic branch from the default branch (`master`).
2. Keep the change focused.
3. Update [CHANGELOG.md](CHANGELOG.md) and add a line to `docs/logs/YYYY-MM.md` when the change is user-visible or touches process or docs.
4. Never commit secrets, API keys, or private data.
5. Wait for CI to go green when the repository has workflows. Maintainers squash-merge into the default branch.
