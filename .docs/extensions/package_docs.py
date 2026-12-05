# Copyright 2025 Canonical Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Handle saving and restoration of package reference docs.

Packages are not guaranteed to have compatible dependencies, so we generate their reference docs
in separate invocations of ``sphinx-build``. If the ``package`` config option is set, we inject
an ``audodoc`` ``automodule`` directive for that package at source-read time, and then save the
resulting doctree and index information for that package. If the ``package`` config option is not
set, we restore any saved information when doctrees are resolved.

The placeholder rst files these builds read are written up front by the companion
``scripts/package_docs_preprocessor.py``, and the automodule directive is only added in-memory
during ``source-read`` for the current package. This is what makes it safe to run per-package
sphinx-build invocations concurrently: they share the same source tree but never mutate each
other's rst files.
"""

from __future__ import annotations

import pathlib
import pickle  # noqa: S403
import re
import typing

if typing.TYPE_CHECKING:
    import docutils.nodes
    import sphinx.application
    import sphinx.util.typing


# Every page under this docname prefix is a placeholder for one package's reference docs.
PACKAGE_DOCS_PREFIX = 'reference/charmlibs/'

AUTOMODULE_TEMPLATE = """

.. automodule:: {package}
""".rstrip()


def setup(app: sphinx.application.Sphinx) -> sphinx.util.typing.ExtensionMetadata:
    """Entrypoint for Sphinx extensions, connects generation code to Sphinx event."""
    app.connect('source-read', _append_automodule_on_source_read)
    app.connect('doctree-read', _load_on_doctree_read)
    app.connect('doctree-resolved', _save_on_doctree_resolved)
    app.add_config_value('package', default=None, rebuild='')
    return {
        'version': '1.0.0',
        # Sphinx discards its cached environment when this changes. Bump it when what this
        # extension records in the environment changes, so that pages read before the change
        # aren't left stale.
        'env_version': 1,
        'parallel_read_safe': False,
        'parallel_write_safe': False,
    }


def _append_automodule_on_source_read(
    app: sphinx.application.Sphinx, docname: str, source: list[str]
) -> None:
    """Inject the automodule directive for the current per-package build.

    Runs during Sphinx's ``source-read`` event, after the placeholder rst file has been loaded
    and before it's parsed. In-memory mutation only — the on-disk file stays a placeholder, so
    concurrent per-package builds don't step on each other.
    """
    package = app.config.package
    if package is None:
        return
    subdir, _, p = package.rpartition('/')
    canonical_path = ['charmlibs']
    if subdir:
        canonical_path.append(_normalize(subdir))
    canonical_path.append(_normalize(p))
    if docname != '/'.join(('reference', *canonical_path)):
        return
    import_name = canonical_path[-1].replace('-', '_')
    source[0] = source[0] + AUTOMODULE_TEMPLATE.format(package=import_name)


def _load_on_doctree_read(
    app: sphinx.application.Sphinx, doctree: docutils.nodes.document
) -> None:
    """Load pickle file named after docname if it exists, and replace doctree contents in-place."""
    if app.config.package is not None:  # only load when not building docs for a specific package
        return
    source = pathlib.Path('.save', f'{app.env.docname}.pickle')
    if app.env.docname.startswith(PACKAGE_DOCS_PREFIX):
        # The page's content comes from the pickle, not from the placeholder rst file, which
        # never changes. Without this, an incremental build never re-reads the page, and keeps
        # serving the reference docs from the first time the package was built. A pickle that
        # doesn't exist yet is noted too: Sphinx re-reads a page whose dependency is missing,
        # so the page picks up its package's docs once they have been built.
        app.env.note_dependency(str(source))
    if not source.exists():
        return
    saved, objects, modules, toc, toc_num_entries = pickle.loads(source.read_bytes())  # noqa: S301
    # restore saved doctree
    doctree.clear()
    for node in saved.children:
        doctree.append(node)
    # restore domain inventory for cross-refs
    app.env.domains['py'].data['objects'].update(objects)
    app.env.domains['py'].data['modules'].update(modules)
    # restore TOC so the RHS table of contents is populated
    docname = app.env.docname
    app.env.tocs[docname] = toc
    app.env.toc_num_entries[docname] = toc_num_entries


def _save_on_doctree_resolved(
    app: sphinx.application.Sphinx, doctree: docutils.nodes.document, docname: str
) -> None:
    """Dump doctree to pickle file named after docname."""
    package = app.config.package
    # only save when building docs for a specific package
    # only save package reference docs
    if package is None or docname != f'{PACKAGE_DOCS_PREFIX}{_normalize(package)}':
        return
    objects = app.env.domains['py'].data['objects']
    modules = app.env.domains['py'].data['modules']
    toc = app.env.tocs[docname]
    toc_num_entries = app.env.toc_num_entries[docname]
    target = pathlib.Path('.save', f'{docname}.pickle')
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_bytes(pickle.dumps((doctree, objects, modules, toc, toc_num_entries)))


def _normalize(name: str) -> str:
    """Normalize distribution package name according to PyPI rules.

    https://packaging.python.org/en/latest/specifications/name-normalization/#name-normalization
    """
    return re.sub(r'[-_.]+', '-', name).lower()
