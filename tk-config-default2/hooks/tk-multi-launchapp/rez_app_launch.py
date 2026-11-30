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

Implemented ``extra:rez:`` options

- ``packages``: List of strings of individual package requests
- ``no_local``: If evaluates to True, same as ``rez env --no-local`` flag
- ``no_cache``: If evaluates to True, same as ``rez env --no-cache`` flag
- ``no_pkg_cache``: If evaluates to True, same as ``rez env --no-pkg-cache`` flag
- ``parent_variables``: Overrides for rez ``parent_variables`` config
- ``dump_config_used``: If evaluates to True, dumps config used as debug log messages

.. code-block:: yaml

    extra:
      rez:
        packages: ["nuke==15.0.1"]
        no_local: true
        no_cache: true
        no_pkg_cache: true
        parent_variables: ["MY_VAR"]
        dump_config_used: true

"""

from __future__ import annotations

import contextlib
import dataclasses
import importlib
import importlib.util
import json
import logging
import os
import subprocess
import sys
from collections.abc import Generator, Sequence
from io import StringIO
from pathlib import Path
from shutil import which
from typing import TYPE_CHECKING, Any, TypedDict, Union

import sgtk

if TYPE_CHECKING:
    from types import ModuleType

    from rez.config import Config
    from rez.resolved_context import ResolvedContext


def __import_rez_symbols() -> tuple[ModuleType, type, type, ModuleType, ModuleType]:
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
    return (
        rez_config,
        rez_config.Config,
        importlib.import_module("rez.resolved_context").ResolvedContext,
        importlib.import_module("rez.system"),
        importlib.import_module("rez.utils.formatting"),
    )


_rez_config, _Config, _ResolvedContext, _system, _formatting = __import_rez_symbols()
del __import_rez_symbols

if not TYPE_CHECKING:
    Config = _Config
    ResolvedContext = _ResolvedContext


@dataclasses.dataclass
class Settings:
    """Config for setting up ``rez-env`` equivalent environment."""

    packages: list[str] = dataclasses.field(default_factory=list)
    parent_variables: list[str] = dataclasses.field(default_factory=list)
    dump_config_used: bool = False
    no_local: bool = False
    no_cache: bool = False
    no_pkg_cache: bool = False
    timestamp: int | None = None

    @staticmethod
    def _timestamp(raw: float | str | None) -> int | None:
        if not raw:
            value = None
        elif isinstance(raw, (int, float)):
            value = int(raw)
        else:
            value = _formatting.get_epoch_time_from_str(str(raw))
        return value

    @staticmethod
    def _bool(raw: float | str | None) -> bool:
        if not raw:
            value = False
        elif isinstance(raw, (int, float)):
            value = bool(raw)
        else:
            string = str(raw).casefold()
            value = bool(string) and (string in ("true", "yes", "t", "y", "1"))
        return value

    def __setattr__(self, name: str, value: Any) -> None:  # noqa: ANN401  # Any is ok in this context
        """Extend to validate/format raw values before setting them."""
        if name == "timestamp":
            value = self._timestamp(value)
        else:
            for field in dataclasses.fields(self):
                # Only deal with strict boolean fields, not unions
                if field.name == name and field.type is bool:
                    value = self._bool(value)
                    break
        super().__setattr__(name, value)


class ContextBuilder:
    """Builder for constructing rez-env command context and arguments."""

    def __init__(self, logger: logging.Logger) -> None:
        """Initialize the context builder with a logger."""
        self.logger = logger
        self._options_args: list[str] = []
        self._request_args: list[str] = []
        self._build_kwargs: dict[str, object] = {}
        self._env_kwargs: dict[str, str] = {}

    @property
    def env(self) -> dict[str, str]:
        """Environment variables to run the rez-env command under, if any."""
        return self._env_kwargs

    @property
    def requests(self) -> list[str]:
        """CLI requests for the rez-env command."""
        return self._request_args

    @property
    def options(self) -> list[str]:
        """CLI options for the rez-env command."""
        return self._options_args

    def shell_equivalent_args(
        self,
        cmd: _Cmd | None = None,
    ) -> list[str]:
        """Create the shell equivalent command arguments for the current builder state.

        Optional ``cmd`` can be passed in to log what the full command would be for
        running it inside the rez environment.
        """
        args: list[str] = []
        if self.env:
            args.append("env")
            args += [f"{key}={value}" for key, value in sorted(self.env.items())]
        args += [str(option) for option in self.options]
        args += [str(req) for req in self.requests]
        if cmd:
            args += [
                "-c",
                cmd if isinstance(cmd, str) else subprocess.list2cmdline(map(str, cmd)),
            ]
        return args

    def log_shell_equivalent(
        self,
        cmd: _Cmd | None = None,
        level: int = logging.INFO,
    ) -> None:
        """Log the shell equivalent command for the current builder state.

        Optional ``cmd`` can be passed in to log what the full command would be for
        running it inside the rez environment. ``level`` can also be set to override the
        default `.logging.INFO` message level.
        """
        lines = [
            "#",
            "# Equivalent Command (careful if truncated in Console)",
            "#",
            f"# {subprocess.list2cmdline(self.shell_equivalent_args(cmd=cmd))}",
            "#",
        ]
        for line in lines:
            self.logger.log(level, line)

    @contextlib.contextmanager
    def update_from_config_changes(self, config: Config) -> Generator[None, None, None]:
        """Update the builder from changes in the given config."""
        original_parent_variables = set(config.parent_variables)
        yield
        new_parent_variables = set(config.parent_variables)
        if original_parent_variables != new_parent_variables:
            self.env["REZ_PARENT_VARIABLES_JSON"] = json.dumps(
                sorted(new_parent_variables),
            )

    def update_from_rez(self, settings: Settings, config: Config) -> None:
        """Update the builder from the given rez environment and config."""
        self.options.clear()
        self._build_kwargs.clear()

        if settings.no_local:  # Match logic in rez.cli.env.command()
            self.options.append("--no-local")
            self._build_kwargs["package_paths"] = config.nonlocal_packages_path

        self._build_kwargs["caching"] = not settings.no_cache
        if settings.no_cache:
            self.options.append("--no-cache")

        self._build_kwargs["package_caching"] = not settings.no_pkg_cache
        if settings.no_pkg_cache:
            self.options.append("--no-pkg-cache")

        self._build_kwargs["timestamp"] = settings.timestamp
        if settings.timestamp:
            self.options.append(f"--time={settings.timestamp}")

    def build(self) -> ResolvedContext:
        """Return the built ResolvedContext for current state.

        Lots of messages are logged as this is usually the most failure-prone part of
        the process.
        """
        self.logger.debug("calling rez.resolved_context.ResolvedContext(")
        for line in self.requests:
            self.logger.debug("    %s", line)
        for key, value in sorted(self._build_kwargs.items()):
            self.logger.debug("    %s=%r", key, value)
        self.logger.debug(")")

        try:
            context = ResolvedContext(self.requests, **self._build_kwargs)
        except Exception:
            self.log_shell_equivalent(level=logging.ERROR)
            raise

        with StringIO() as info_buffer:
            context.print_info(buf=info_buffer)
            for line in info_buffer.getvalue().splitlines():
                self.logger.info("rez context: %s", line)

        return context


@dataclasses.dataclass(frozen=True)
class App:
    """Launch settings for a given app."""

    path: str
    args: str
    version: str
    engine_name: str
    software_entity: dict | None = None


class _Result(TypedDict):
    command: str
    return_code: int


_Cmd = Union[str, Sequence[str]]

# ruff: disable[ARG002]  # Placeholders args available when overriding


class RezAppLaunch(sgtk.get_hook_baseclass()):
    """Hook to run an application (version already substituted in path and args).

    Start from `.execute` as that's the main entry point. Then slowly unfold into new
    methods and properties introduced by this class.
    """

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
        app = self.App(
            app_path,
            app_args,
            version,
            engine_name,
            software_entity=software_entity,
        )
        if rez_env_kwargs := multi_launchapp.get_setting("extra", {}).get("rez", {}):
            result = self.execute_with_rez(app, self.Settings(**rez_env_kwargs))
        else:
            result = self.execute_no_rez(app)
        return result

    # --- end of inherited interface, begin methods that we introduce ---

    # Expose for hook sub-classes
    App = App
    ContextBuilder = ContextBuilder
    Settings = Settings

    @property
    def is_dev(self) -> bool:
        """Whether the current in a dev pipeline configuration."""
        pipe_config = self.sgtk.pipeline_configuration
        return pipe_config.get_configuration_descriptor().is_dev()

    def execute_no_rez(self, app: App) -> _Result:
        """Execute app without rez (i.e. default behaviour).

        Default implementation imitates tk-multi-launchapp repo's
        ``/hooks/app_launch.py`` to keep things consistent, regardless of its flaws.

        Overriding this is strongly encouraged.
        """
        cmd = self.calculate_cmd(app)
        command = cmd if isinstance(cmd, str) else subprocess.list2cmdline(cmd)
        return {"command": command, "return_code": os.system(command)}  # noqa: S605  # Match default behavior

    def calculate_cmd(
        self,
        app: App,
        for_rez: tuple[Settings, Config, ResolvedContext] | None = None,
    ) -> _Cmd:
        """Calculate full, flattened shell command for running the app.

        Default implementation imitates tk-multi-launchapp repo's
        ``/hooks/app_launch.py`` to keep things consistent, regardless of its flaws.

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

    def execute_with_rez(self, app: App, settings: Settings) -> _Result:
        """Execute app using rez."""
        self.reset_session_resolves()
        config = self.re_fetched_config()

        builder = self.ContextBuilder(self.logger)
        with builder.update_from_config_changes(config):
            self.configure_rez_config(app, settings, config)
        if settings.dump_config_used:
            for key, value in sorted(config.data.items()):
                self.logger.debug("rez config:%s: %r", key, value)

        builder.requests.extend(self.create_rez_requests(app, settings, config))
        builder.update_from_rez(settings, config)
        context = builder.build()

        cmd = self.calculate_cmd(app, for_rez=(settings, config, context))
        command = cmd if isinstance(cmd, str) else subprocess.list2cmdline(cmd)

        shell_cmd = command
        if env := self.calculate_env(app, for_rez=(settings, config, context)):
            iter_env_args = (f"{key}={value}" for key, value in sorted(env.items()))
            shell_cmd = f"{subprocess.list2cmdline(['env', *iter_env_args])} {command}"

        builder.log_shell_equivalent(cmd=shell_cmd)
        launcher_process: subprocess.Popen = context.execute_shell(
            **self.calculate_rez_shell_kwargs(app, settings, config, cmd, env),
        )
        return {"command": command, "return_code": launcher_process.wait()}

    @staticmethod
    def re_fetched_config() -> Config:
        """Reload and return re-calculated rez config instance."""
        return importlib.reload(_rez_config).config

    @staticmethod
    def reset_session_resolves() -> None:
        """Reset cached resolves in for the current Python/rez runtime."""
        _system.system.clear_caches()

    def configure_rez_config(
        self,
        app: App,
        settings: Settings,
        config: Config,
    ) -> Config:
        """Modify the attributes of the rez config given for running the application.

        PYTHONPATH is ensured to be passed-through by default so toolkit scripts can
        properly bootstrap within the rez environment.
        """
        if parent_variables := settings.parent_variables:
            config.parent_variables = parent_variables

        if "PYTHONPATH" not in config.parent_variables:
            config.parent_variables.append("PYTHONPATH")
        else:
            self.logger.debug("PYTHONPATH already in rez config parent_variables")

    def create_rez_requests(
        self,
        app: App,
        settings: Settings,
        config: Config,
    ) -> list[str]:
        """Create rez package requests for the given app and rez environment.

        This is used to construct `.ResolvedContext`.
        """
        return [req.format(version=app.version) for req in settings.packages]

    def calculate_env(
        self,
        app: App,
        for_rez: tuple[Settings, Config, ResolvedContext] | None = None,
    ) -> dict[str, str] | None:
        """Calculate env vars to use for running the application.

        Return value should be compatible for both:

        - ``env`` kwarg for `.subprocess` calls, and
        - ``parent_environ`` kwarg for `.ResolvedContext.execute_shell`

        """
        return None

    def calculate_rez_shell_kwargs(
        self,
        app: App,
        settings: Settings,
        config: Config,
        cmd: _Cmd,
        env: dict[str, str] | None = None,
    ) -> dict[str, object]:
        """Calculate the kwargs to pass to `.ResolvedContext.execute_shell`."""
        return {"command": cmd, "parent_environ": env, "block": False}


# ruff: enable[ARG002]
