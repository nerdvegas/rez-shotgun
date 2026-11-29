# Copyright 2026 rez-shotgun/AUTHORS
"""Configuration file for the Sphinx documentation builder.

This file only contains a selection of the most common options. For a full
list see the documentation:
https://www.sphinx-doc.org/en/master/usage/configuration.html
"""

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
import pathlib
import re

import rez

__abs_file__ = pathlib.Path(__file__).resolve()
__repo_docs__ = __abs_file__.parent
__repo_root__ = __repo_docs__.parent


def __get_authors() -> list[str]:
    # It's not big so ok to load into memory
    contents = (__repo_root__ / "AUTHORS.md").read_text()
    regex = re.compile(r"^\s*-\s+\[([^\]]+)", flags=re.MULTILINE)

    # extracts "Author Name" from lines starting with the likes of "- [Author Name]"
    return [found[1] for found in regex.finditer(contents)]


def __get_latest_version() -> str:
    # It's not big so ok to load into memory
    contents = (__repo_root__ / "CHANGELOG.md").read_text()
    regex = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", flags=re.MULTILINE)

    # extracts SemVer version numbers found
    iter_versions = (found[1] for found in regex.finditer(contents))
    return next(iter_versions, "unknown")


def __ensured_existing_statics(*folder_names: str) -> list[str]:
    results = []
    for entry in folder_names:
        (__repo_docs__ / entry).mkdir(parents=True, exist_ok=True)
        results.append(str(entry))
    return results


# -- Project information -----------------------------------------------------

author = ", ".join(__get_authors())
del __get_authors

project = "rez-shotgun"
project_copyright = f"2019-%Y, {author}"
needs_sphinx = "8.1"  # Minimum for %Y copyright substitution


# The full version, including alpha/beta/rc tags
version = release = __get_latest_version()
del __get_latest_version


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinx.ext.githubpages",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    # See pyproject.toml:project.optional-dependencies:docs
    "autoapi.extension",
    "m2r2",
]


# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "autoapi/index.rst"]


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = "furo"

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = __ensured_existing_statics("_static")
del __ensured_existing_statics


# A dictionary of values to pass into the template engine's context for
# all pages. Single values can also be put in this dictionary using the
# -A command-line option of sphinx-build.
html_context = {
    "display_github": True,
    "github_user": "nerdvegas",
    "github_repo": "rez-shotgun",
    "github_version": "master",
    "conf_py_path": "docs/",
}
html_theme_options = {
    "source_edit_link": "https://github.com/{github_user}/{github_repo}/edit/master/{conf_py_path}{{filename}}".format(
        **html_context,
    ),
    "source_repository": "https://github.com/{github_user}/{github_repo}/".format(
        **html_context,
    ),
    "source_branch": str(version),
    "source_directory": html_context["conf_py_path"],
}

# The URL which points to the root of the HTML documentation.
# It is used to indicate the location of document like canonical_url.
html_baseurl = "https://{github_user}.github.io/{github_repo}".format(**html_context)


# -- autoapi.extension --------------------------------------------------------
autoapi_type = "python"
autoapi_dirs = [
    str(__repo_root__ / _folder)
    for _folder in ("tk-config-default", "tk-config-default2")
]

# Helps separate out tk-config-default and tk-config-default2
autoapi_python_use_implicit_namespaces = True


# -- sphinx.ext.intersphinx ---------------------------------------------------

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "tk-core": ("http://developer.shotgunsoftware.com/tk-core", None),
    "rez": (f"https://rez.readthedocs.io/en/{rez.__version__}/", None),
}
