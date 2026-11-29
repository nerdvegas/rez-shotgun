#!/bin/env python3.13
# Copyright 2026 rez-shotgun/AUTHORS
"""Automatically create a release from the latest version in CHANGELOG.md.

This is intended to run via 2 GitHub Worflow sequential jobs:

    # Prep Job
    auto-release.py calculate

    # Release Job, uses RELEASE_NAME env var
    auto-release.py release  # Release based on job's "if" statement

"calculate" exports empty "name" output to indicate abort/skip release, else "name"
value is the intended, sanitized tag name to GiHub Release as. That value is then set
as ``RELEASE_NAME`` env var for the release job to use.

When testing locally, mock both GITHUB_STEP_SUMMARY and GITHUB_OUTPUT variables to paths
of temporary files.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from types import MappingProxyType
from typing import Literal, NoReturn

_THIS_FILE = Path(__file__).resolve()

REPO_ROOT = _THIS_FILE.parent.parent.parent
"""Path to this repository's root folder."""

CHANGELOG = REPO_ROOT / "CHANGELOG.md"
"""Path to the CHANGELOG file."""

SILENCED = MappingProxyType(
    {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL},
)
"""Kwargs to silence subprocesses."""

SUMMARY = Path(os.environ["GITHUB_STEP_SUMMARY"])
"""Path to GitHub file that stores Markdown to render as current step's summary."""

OUTPUT = Path(os.environ["GITHUB_OUTPUT"])
"""Path to GitHub file that stores variable=value pairs for current step's output."""


def latest_changelog_release() -> str | None:
    """Name of the latest release from the `.CHANGELOG` i.e. closest to top of file."""
    result = None
    if CHANGELOG.is_file():
        # It's not big so ok to load into memory
        contents = CHANGELOG.read_text(encoding="utf-8")
        regex = re.compile(r"(?<=^## \[)(?!Unreleased)[^\]]+", flags=re.MULTILINE)

        # extracts SemVer version numbers found
        iter_versions = (found[0] for found in regex.finditer(contents))
        result = next(iter_versions, result)
    return result


def release_notes(release: str) -> str:
    """Contents of the given release including any links from `.CHANGELOG` file."""
    notes_lines = []

    if CHANGELOG.is_file():
        start_re = re.compile(rf"## \[{re.escape(release)}\]")
        end_re = re.compile(r"## \[")
        link_re = re.compile(r"\[[^\]]+\]:")

        # Only fetch first instance of release found from top to bottom
        in_block: re.Match | Literal[False] | None = None
        for line in CHANGELOG.read_text(encoding="utf-8").splitlines():
            if link_re.match(line):
                notes_lines.append(line)
            elif in_block is None:
                in_block = start_re.match(line)
            elif in_block:
                if end_re.match(line):
                    in_block = False
                else:
                    notes_lines.append(line)

    non_found = [f"_No `{release}` notes found in `{CHANGELOG.name}`_"]
    return "\n".join(notes_lines or non_found)


def gh(*args: str, **kwargs: object) -> subprocess.CompletedProcess:
    """Call "gh" GitHub CLI command and return result (default with ``check=False``)."""
    check = kwargs.pop("check", False)
    return subprocess.run(["gh", *map(str, args)], check=check, **kwargs)


def git_check_remote_tags(tag: str, **kwargs: object) -> subprocess.CompletedProcess:
    """Get result from checking git origin for existance of given tag name."""
    args = ["git", "ls-remote", "--exit-code", "--tags", "origin", f"refs/tags/{tag}"]
    check = kwargs.pop("check", False)
    return subprocess.run(args, check=check, **kwargs)


def ci_print(level: Literal["error", "warning"], msg: str, **kwargs: object) -> None:
    """Print with formatting that GitHub can use to decorate CI output with."""
    args = (f"{key}={value}" for key, value in kwargs.items() if value is not None)
    heading = " ".join([level, *args])
    print(f"::{heading}::{msg}")


def warn_skip_creation(msg: str) -> None:
    """Warn skipping release creation with message related to CHANGELOG."""
    ci_print("warning", f"{msg}, skipping creation.", title="CHANGELOG")


def fail_bad_release_name(msg: str) -> NoReturn:
    """Exit CLI with given error message."""
    ci_print("error", msg, title="Release Name")
    sys.exit(1)


def calculate() -> None:
    """Calculate and output new tag name to release, if any."""
    release_name = ""
    changelog_tag = latest_changelog_release()

    if not (changelog_tag and isinstance(changelog_tag, str)):
        warn_skip_creation(f"No releases found in {CHANGELOG.name}")

    elif gh("release", "view", changelog_tag, **SILENCED).returncode == 0:
        warn_skip_creation(f"Release already exists for {changelog_tag}")

    elif git_check_remote_tags(changelog_tag, **SILENCED).returncode == 0:
        warn_skip_creation(f"Tag {changelog_tag} already exists")

    elif not (tag := changelog_tag.strip()):
        fail_bad_release_name(
            f"{changelog_tag!r} must not be empty after trimming whitespace",
        )

    elif re.search(r"[^\w.-]", tag, flags=re.IGNORECASE):
        fail_bad_release_name(
            f"{tag!r} should only contain letters, numbers, '.', '_' and '-'",
        )

    else:
        release_name = tag

    summary = f"""
    Results      | Values
    -------------|----------------
    Release Name | {str(release_name)!r}
    """
    OUTPUT.write_text(f"name={release_name}")
    SUMMARY.write_text(dedent(summary).strip())


def release() -> None:
    """Release tag name fetched from ``RELEASE_NAME`` env var."""
    tag = os.environ["RELEASE_NAME"]
    gh(
        "release",
        "create",
        tag,
        "--latest",
        f"--title={tag}",
        "--notes-file=-",
        input=release_notes(tag),
        encoding="utf-8",
        check=True,
    )
    with SUMMARY.open("r", encoding="utf-8") as summary:
        gh("release", "view", tag, stdout=summary, encoding="utf-8", check=True)


def _cli() -> None:
    description, epilog = str(__doc__).split("\n\n", maxsplit=1)
    parser = argparse.ArgumentParser(
        prog="auto-release",
        description=description,
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("COMMAND", choices=["calculate", "release"])
    match parser.parse_args().COMMAND:
        case "calculate":
            calculate()
        case "release":
            release()


if __name__ == "__main__":
    _cli()
