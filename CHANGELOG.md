# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [Unreleased]

This will be adjusted as we slowly update everything for 1.0.0 release, tracked via staging `release-major-1` branch

- [ ] Remove support for old `tk-config-default` (the one not suffixed by `2`)
- [ ] Target Python 3.9 as a minimum
  - [ ] Modernise Python language and libraries used
- [x] Date all releases


## [0.6.0] - 2026-11-29

### Added

- `pre-commit` config that uses `ruff`
  - Switched CI from `black` to `pre-commit`

### Changed

- Switched to `ruff` for format and lint
  - Formatted and linted non `tk-config-default*` files
- Modernised Sphinx CI deploy steps


## [0.5.1] - 2026-11-28

### Fixed

- Auto-release CI contents formatting


## [0.5.0] - 2026-11-28

### Added

- `pyproject.toml` to centralise future tools and configs
- Dates to all previous releases in this `CHANGELOG.md`
- Dynamically load authors for Sphinx docs build
- Auto-release CI

### Changed

- Modernised docs build with `furo` theme and Python 3 syntax/libraries
  - Moved previous `doc_requirements.txt` into `pyproject.toml`
- Modernised CI calls and versions (targeting Python 3.13)
- Updated `README.md` wording to reflect 2026 branding
- `.gitignore` contents to match `Python.gitignore` from github.com/github/gitignore
- Modernised URL to Rez docs website


## [0.4.1] - 2020-10-27

### Fixed

- Quotation in Sphinx Documentation deploy workflow.
- Missing badges for Sphinx Workflow and GitHub Pages URL.


## [0.4.0] - 2020-10-27

### Added

- Sphinx Documentation and GitHub Pages deployment (#3).


## [0.3.0] - 2020-10-27

### Added

- `create_shell_parent_env()` method to hooks to setup `parent_env` kwarg.

### Changed

- Renamed `tk-config-default2`'s `AppLaunch` class to `RezAppLaunch`.
- Slimmed down `env/*` configuration yaml files
- Cleaned up links in README


## [0.2.0] - 2020-07-28

### Added

- Substitute `{version}` in package request ([GitHub #4])
- Links in `CHANGELOG.md`
- CI for [black formatting][black]

### Changed

- [Black formatted][black] ([GitHub #5])


## [0.1.0] - 2020-04-20

### Added

- `rez_app_launch.py` hooks per `tk-config-default*` configurations.
- `tk-config-default*/env/**` example configurations folders.
- GitHub CI workflow to test patching/installing against
  official Shotgun `tk-config-default*`


[black]: https://black.readthedocs.io/en/stable/
[GitHub #5]: https://github.com/nerdvegas/rez-shotgun/pull/5
[GitHub #4]: https://github.com/nerdvegas/rez-shotgun/issues/4
[0.6.0]: https://github.com/nerdvegas/rez-shotgun/compare/0.5.1...0.6.0
[0.5.1]: https://github.com/nerdvegas/rez-shotgun/compare/0.5.0...0.5.1
[0.5.0]: https://github.com/nerdvegas/rez-shotgun/compare/0.4.1...0.5.0
[0.4.1]: https://github.com/nerdvegas/rez-shotgun/compare/0.4.0...0.4.1
[0.4.0]: https://github.com/nerdvegas/rez-shotgun/compare/0.3.0...0.4.0
[0.3.0]: https://github.com/nerdvegas/rez-shotgun/compare/0.2.0...0.3.0
[0.2.0]: https://github.com/nerdvegas/rez-shotgun/compare/0.1.0...0.2.0
[0.1.0]: https://github.com/nerdvegas/rez-shotgun/releases/tag/0.1.0
