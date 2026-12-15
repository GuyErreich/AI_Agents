#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""The command-line interface for installing and maintaining Ankyr."""

from __future__ import annotations

import argparse
import sys
from typing import Protocol

import build_harness
import build_release_bundle
import harness_doctor
import install_rules
import install_skills
import validate_plugin


class _Handler(Protocol):
    def __call__(self, args: list[str], *, prog: str) -> int: ...


class _Command(argparse.Namespace):
    handler: _Handler | None = None
    group: argparse.ArgumentParser | None = None
    prog: str = "ankyr"


def _install_skill(args: list[str], *, prog: str) -> int:
    if args and not args[0].startswith("-"):
        args = ["--skill", args[0], *args[1:]]
    return install_skills.main(args, prog=prog)


def _validate(args: list[str], *, prog: str) -> int:
    argparse.ArgumentParser(prog=prog, description=validate_plugin.__doc__).parse_args(
        args
    )
    return validate_plugin.main()


def main(argv: list[str] | None = None) -> int:
    """Dispatch commands through the existing script entry points."""
    parser = argparse.ArgumentParser(prog="ankyr", description=__doc__)
    commands = parser.add_subparsers(dest="command")
    install = commands.add_parser("install", help="install skills or Claude rules")
    installers = install.add_subparsers(dest="component")
    skill = installers.add_parser(
        "skill", add_help=False, help="manage standalone skills"
    )
    skill.set_defaults(handler=_install_skill, prog=skill.prog)
    rules = installers.add_parser("rules", add_help=False, help="manage Claude rules")
    rules.set_defaults(handler=install_rules.main, prog=rules.prog)
    install.set_defaults(group=install)

    release = commands.add_parser("release", help="build release artifacts")
    releases = release.add_subparsers(dest="component")
    bundle = releases.add_parser("bundle", add_help=False, help="archive a Git ref")
    bundle.set_defaults(handler=build_release_bundle.main, prog=bundle.prog)
    release.set_defaults(group=release)

    for name, help_text, handler in (
        ("doctor", "check which skill sources an agent loads", harness_doctor.main),
        ("build", "regenerate provider artifacts", build_harness.main),
        ("validate", "validate plugins and check generated files", _validate),
    ):
        command = commands.add_parser(name, add_help=False, help=help_text)
        command.set_defaults(handler=handler, prog=command.prog)

    selected = _Command()
    _, options = parser.parse_known_args(argv, namespace=selected)
    if selected.handler is not None:
        return selected.handler(options, prog=selected.prog)

    group = selected.group or parser
    if options:
        group.error(f"unrecognized arguments: {' '.join(options)}")
    group.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
