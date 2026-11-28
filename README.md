# App Launch Hook - Rez

[![CI](https://github.com/nerdvegas/rez-shotgun/workflows/CI/badge.svg?branch=master)](https://github.com/nerdvegas/rez-shotgun/actions?query=workflow%3ACI+branch%3Amaster)
[![Sphinx Documentation](https://github.com/nerdvegas/rez-shotgun/workflows/Sphinx%20Documentation/badge.svg)](https://github.com/nerdvegas/rez-shotgun/actions?query=workflow%3A%22Sphinx+Documentation%22+branch%3Amaster)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Docs: GitHub Pages](https://img.shields.io/badge/doc-reference-blue.svg)](https://nerdvegas.github.io/rez-shotgun)


This hook is executed to launch applications, potentially in a Rez context.

It is **NOT** official/supported by Autodesk, but by
[third-party contributors](/AUTHORS.md)

Please note that this requires Rez to be installed as a package, i.e.
able to `rez env rez`, which exposes the Rez Python API.

With a proper Rez installation, you can do this by running `rez-bind rez`.

Starting from [1.0.0], only 1 variant is available:

- [tk-config-default2] is the latest pipeline configuration style

  - Currently supported by Autodesk
  - Will be targeting this going forward for `rez_app_launch.py`

> As of writing, the 2 `rez_app_launch.py` was tested at [WWFX UK]
> using [rez 2.28.0]. Newer `rez` versions may be tested in the future.



## Installation

First, ensure your FlowPT project is setup using custom pipeline configurations

   See ["Advanced project setup" steps](https://youtu.be/7qZfy7KXXX0?t=1170)
   video or checkout [this official tutorial page](https://developer.shotgunsoftware.com/5d83a936/#accessing-the-default-configuration)

The Python hook and example `.yml` configuration files are setup in a way
that mimics the folder structure where you need to copy them into.

`<config>` will now refer to the full path to the folder which contain
`core`, `env`, `hooks`.

See [this point in this video](https://youtu.be/7qZfy7KXXX0?t=2434)


### tk-config-default2

1. Create `<config>/hooks/tk-multi-launchapp` folder if it does not exist.
1. Copy `tk-config-default2/hooks/tk-multi-launchapp/rez_app_launch.py`
   into that folder.


## Usage

After setting up the advanced pipeline configurations and copying in the
Python hook file, setting up applications to be launched from Rez are done by:

1. Defining applications to be launched
1. Exposing those applications to be launched in various *apps*

Then, you should be able to see and launch applications in rez context in:

- **Create** app: setup by [tk-desktop2]
- **Desktop** app: setup by [tk-desktop]
- Menus in the **Website**: setup by [tk-shotgun]
- **Shell**: setup by [tk-shell]

### tk-config-default2

If you are using [tk-config-default2 v1.2.11] and have the [patch]
program available, you can do these remaining steps by simply running
in the terminal (tested on Linux):

```bash
patch --strip=0 < tk-config-default2/example-configs.patch
```

It might work with other versions/permutations of pipeline configurations
but not guaranteed.

Otherwise, manually...

1. Create new `settings.tk-tk-multi-launchapp.*` application configurations
   inside `<config>/env/includes/settings/tk-multi-launchapp.yml`.

   Here is an **example** for Maya. This assumes you have a `maya` rez package
   built, installed and available i.e. `rez env maya`.

   ```yaml
   # rez Maya 2019
   settings.tk-multi-launchapp.maya:
     engine: tk-maya
     versions:  # Tip! These will be substituted as {version}
       - 2019.0
       - 2019.2
     extra:
       rez:
         packages:
         - "maya-{version}"  # i.e. maya-2019.0
         # # Optional, additional rez packages
         # - studio_maya_tools-1.2
         # - show_maya_tools-dev
         parent_variables:
         - PYTHONPATH
         - MAYA_MODULE_PATH
         - MAYA_SCRIPT_PATH
     menu_name: "Maya 2019"
     location: "@apps.tk-multi-launchapp.location"
     # --- IMPORTANT ---
     # Point to rez_app_launch.py hook location
     hook_app_launch: "{config}/tk-multi-launchapp/rez_app_launch.py"
     # What to run after entering "rez env maya" to launch Maya, e.g.
     linux_path: "maya"
     mac_path: "Maya.app"
     windows_path: "maya.exe"
   ```

1. Expose those `settings.tk-tk-multi-launchapp.*` application configurations
   for *apps* which launches applications

   i.e. inside `<config>/env/includes/settings/`:

   <details><summary>tk-desktop.yml</summary>

   ```yaml
   settings.tk-desktop.project:
     apps:
       tk-multi-pythonconsole:
         location: "@apps.tk-multi-pythonconsole.location"
       tk-multi-devutils:
         location: "@apps.tk-multi-devutils.location"
       tk-multi-launchapp: "@settings.tk-multi-launchapp"
       tk-multi-launchhiero: "@settings.tk-multi-launchapp.hiero"
       tk-multi-launchmari: "@settings.tk-multi-launchapp.mari"
       tk-multi-launchmaya: "@settings.tk-multi-launchapp.maya"  # Added this for rez Maya 2019!
   ```
   </details>

   <details><summary>tk-desktop2.yml</summary>

   ```yaml
   # project
   settings.tk-desktop2.all:
     apps:
       tk-multi-launchapp: "@settings.tk-multi-launchapp"
       tk-multi-launchhiero: "@settings.tk-multi-launchapp.hiero"
       tk-multi-launchmari: "@settings.tk-multi-launchapp.mari"
       tk-multi-launchmaya: "@settings.tk-multi-launchapp.maya"  # Added this for rez Maya 2019!
   ```
   </details>

   <details><summary>tk-shell.yml</summary>

   ```yaml
   # Same for other settings.tk-shell.*
   settings.tk-shell.asset:
     apps:
       tk-multi-launchapp: '@settings.tk-multi-launchapp'
       tk-multi-launchmaya: "@settings.tk-multi-launchapp.maya"  # Added this for rez Maya 2019!
       tk-multi-launchmari: '@settings.tk-multi-launchapp.mari'
   ```
   </details>

   <details><summary>tk-shotgun.yml</summary>

   ```yaml
   # Same for other settings.tk-shotgun.*
   settings.tk-shotgun.asset:
     apps:
       tk-multi-launchapp: "@settings.tk-multi-launchapp"
       tk-multi-launchmari: "@settings.tk-multi-launchapp.mari"
       tk-multi-launchmaya: "@settings.tk-multi-launchapp.maya"  # Added this for rez Maya 2019!
       tk-multi-launchmotionbuilder: "@settings.tk-multi-launchapp.motionbuilder"
   ```
   </details>


[patch]: https://www.gnu.org/software/diffutils/manual/html_mono/diff.html#Invoking%20patch
[rez 2.28.0]: https://github.com/nerdvegas/rez/releases/tag/2.28.0
[tk-desktop2]: https://github.com/shotgunsoftware/tk-desktop2
[tk-desktop]: https://github.com/shotgunsoftware/tk-desktop
[tk-shotgun]: https://github.com/shotgunsoftware/tk-shotgun
[tk-shell]: https://github.com/shotgunsoftware/tk-shell
[tk-config-default]: https://github.com/shotgunsoftware/tk-config-default
[tk-config-default v0.18.2]: https://github.com/shotgunsoftware/tk-config-default/releases/tag/v0.18.2
[tk-config-default2]: https://github.com/shotgunsoftware/tk-config-default2
[tk-config-default2 v1.2.11]: https://github.com/shotgunsoftware/tk-config-default2/releases/tag/v1.2.11
[WWFX UK]: https://github.com/wwfxuk
