# Copyright 2013-2026 Allan Johns, Shotgun Software Inc., rez-shotgun AUTHORS
#
# This library is free software: you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation, either
# version 3 of the License, or (at your option) any later version.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with this library.  If not, see <http://www.gnu.org/licenses/>.
"""tk-config-default2 hook to run applications, potentially in a Rez context.

Intended to work as a robust, customisable, 1-file replacement to use as the
``hook_app_launch`` path value for ``tk-multi-launchapp`` settings.
"""

from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from shutil import which
from tempfile import TemporaryFile
from typing import TYPE_CHECKING, TypedDict, Union

import sgtk

if TYPE_CHECKING:
    from types import ModuleType

    from rez.config import Config
    from rez.resolved_context import ResolvedContext


def __import_rez_symbols() -> tuple[ModuleType, type, type]:
    # https://docs.python.org/3.9/library/importlib.html#checking-if-a-module-can-be-imported
    if ("rez" not in sys.modules) and (importlib.util.find_spec("rez") is None):
        if not (rez_python := which("rez-python")):
            msg = "Unable to find 'rez-python' to calculate rez libs path"
            raise OSError(msg)
        result = subprocess.run(
            [rez_python],
            input="import rez\nprint(rez.__path__[0], end='')",
            encoding="utf-8",
            capture_output=True,
            check=True,
        )
        folder_with_rez = str(Path(result.stdout).parent)
        if folder_with_rez not in sys.path:
            sys.path.append(folder_with_rez)

    rez_config = importlib.import_module("rez.config")
    resolved_context = importlib.import_module("rez.resolved_context")
    return rez_config, rez_config.Config, resolved_context.ResolvedContext


_rez_config, _Config, _ResolvedContext = __import_rez_symbols()
del __import_rez_symbols

if not TYPE_CHECKING:
    Config = _Config
    ResolvedContext = _ResolvedContext


def recalculated_config() -> Config:
    """Reload and return re-calculated rez config instance."""
    return importlib.reload(_rez_config).config


@dataclasses.dataclass
class RezEnv:
    """Config for setting up ``rez-env`` equivalent environment."""

    packages: list[str] = dataclasses.field(default_factory=list)
    parent_variables: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass(frozen=True)
class App:
    """Launch settings for a given app."""

    path: str
    args: str
    version: str
    engine_name: str
    software_entity: dict | None = None


_Cmd = Union[str, Sequence[str]]


class _Result(TypedDict):
    command: str
    return_code: int


# ruff: disable[ARG002]  # Placeholders args available when overriding


class NewAppLaunch(sgtk.get_hook_baseclass()):
    """Hook to run an application (version already substituted in path and args)."""

    def calculate_cmd(
        self,
        app: App,
        *,
        for_rez: bool = False,
    ) -> _Cmd:
        """Calculate full, flattened shell comamand for running the app.

        Default implementation imitates tk-multi-launchapp repo's
        ``/hooks/app_launch.py`` to keep things consistend, regardless of its flaws.

        Overriding this is strongly encouraged.
        """
        if sgtk.util.is_linux():
            cmd = f"{app.path} {app.args} &"
        elif sgtk.util.is_macos():
            if not app.path.endswith(".app"):
                cmd = f"{app.path} {app.args} &"
            else:
                cmd = f'open -n -a "{app.path}"'
                if app.args:
                    cmd = f"{cmd} --args {app.args}"
        else:
            cmd = f'start /B "App" "{app.path}" {app.args}'
        return cmd

    def calculate_env(
        self,
        app: App,
        rez_config_context: tuple[Config, ResolvedContext] | None = None,
    ) -> dict[str, str]:
        """Calculate env vars to use for running the application."""
        return {str(k): str(v) for k, v in sorted(os.environ.items())}

    def execute_no_rez(self, app: App) -> _Result:
        """Execute app without rez (i.e. default behaviour)."""
        cmd = self.calculate_cmd(app)
        cmd_results = subprocess.run(cmd, check=False, env=self.calculate_env(app))
        command = (
            cmd if isinstance(cmd, str) else subprocess.list2cmdline(cmd_results.args)
        )
        return {"command": command, "return_code": cmd_results.returncode}

    def execute_with_rez(self, rez_env: RezEnv, app: App) -> _Result:
        """Execute app using rez."""
        config = recalculated_config()

        rez_packages = [
            request.format(version=app.version) for request in rez_env.packages
        ]
        self.logger.debug("rez parent variables: %r", rez_env.parent_variables)
        self.logger.debug("rez packages: %r", rez_packages)

        config.parent_variables = rez_env.parent_variables
        context = ResolvedContext(rez_packages)
        cmd = self.calculate_cmd(app, for_rez=True)
        command = cmd if isinstance(cmd, str) else subprocess.list2cmdline(cmd)
        parent_env = self.calculate_env(app, rez_config_context=(config, context))

        with TemporaryFile(mode="w+") as info_buffer:
            context.print_info(buf=info_buffer)
            info_buffer.seek(0)
            self.logger.debug(
                "Executing in rez context: %s\n%s",
                cmd,
                info_buffer.read(),
            )

        launcher_process = context.execute_shell(
            command=cmd,
            parent_environ=parent_env,
            block=False,
        )
        return {"command": command, "return_code": launcher_process.wait()}

    def execute(
        self,
        app_path: str,
        app_args: str,
        version: str,
        engine_name: str,
        software_entity: dict | None = None,
        **not_implemented: object,
    ) -> _Result:
        """Run app from given settings."""
        multi_launchapp = self.parent
        if not_implemented:
            self.logger.debug(
                "kwargs from newer %r which are currently ignored: %r",
                multi_launchapp.instance_name,
                not_implemented,
            )
        app = App(
            app_path,
            app_args,
            version,
            engine_name,
            software_entity=software_entity,
        )
        if rez_env_kwargs := multi_launchapp.get_setting("extra", {}).get("rez", {}):
            result = self.execute_with_rez(RezEnv(**rez_env_kwargs), app)
        else:
            result = self.execute_no_rez(app)
        return result


# ruff: enable[ARG002]
