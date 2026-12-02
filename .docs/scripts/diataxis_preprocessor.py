#!/usr/bin/env -S uv run --script --no-project

# /// script
# requires-python = ">=3.12"
# ///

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

"""Copy per-library diataxis docs and changelogs into the Sphinx source tree.

Walks every package returned by ``.scripts/ls.py``, looks for a ``docs/``
directory, and copies tutorial, how-to, and explanation pages into the
corresponding Sphinx source directories. Also copies each package's
``CHANGELOG.md`` into ``reference/charmlibs/{pkg}/`` so the change logs
are discoverable from the docs site rather than only from the repo tree.
Generates ``_lib-*.md`` include files containing toctree entries for the
diataxis pages, which the index pages pull in via ``{include}``. The
changelogs are orphan pages, left out of the toctree, so for them it generates
``reference/_lib-changelogs-{namespace}.md`` include files containing bullet
lists of links, which the Changelogs page pulls in.

Run from ``just docs``; see ``docs.just`` for the invocation.

This is a standalone preprocessor script rather than a Sphinx extension. A
preprocessor step is simpler and more maintainable than an extension in
general, and it's a particularly good fit here: we want this work to run only
once (an extension would need extra machinery to enable/disable itself per
build, like the package reference docs do), and we need it to run very early
— before Sphinx has started building a docs tree of any kind. Copying the
source files and rewriting links is a one-time preparation of the source tree
that a final, straightforward Sphinx build then consumes. The companion
``diataxis_docs_fallback`` extension only writes empty ``_lib-*.md``
placeholders when this script hasn't written anything, so the ``{include}``
directives still resolve.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
from typing import Any

_DOCS_DIR = pathlib.Path(__file__).parent.parent.resolve()
_REPO_ROOT = _DOCS_DIR.parent
_REPO_MAIN_URL = 'https://github.com/canonical/charmlibs/blob/main'
_TOCTREE_HEADER = """\
```{toctree}
:maxdepth: 1

"""
_TOCTREE_FOOTER = '```\n'
# The change logs are linked to rather than listed in the toctree, so mark
# them as orphans to stop Sphinx warning that they aren't in any toctree.
_ORPHAN_FRONT_MATTER = '---\norphan: true\n---\n\n'


def _main() -> None:
    """Discover packages and copy their docs into the Sphinx source tree."""
    cmd = [
        _REPO_ROOT / '.scripts' / 'ls.py',
        'packages',
        '--exclude-examples',
        '--exclude-placeholders',
        '--exclude-testing',
        *('--output', 'path'),
        *('--output', 'docs'),
    ]
    packages: list[dict[str, Any]] = json.loads(subprocess.check_output(cmd, text=True))
    sphinx_map = _build_sphinx_map(packages)
    # Copy each package's docs and collect toctree entries for each category.
    all_entries: dict[str, list[str]] = {}
    for pkg in packages:
        lib_path = pathlib.PurePath(pkg['path'])
        docs: dict[str, list[str]] = pkg.get('docs', {})
        for category, doc_files in docs.items():
            sources = [_REPO_ROOT / lib_path / f for f in doc_files]
            entries = _copy_category(sources, lib_path, category, sphinx_map)
            all_entries.setdefault(category, []).extend(entries)
    # Write include files with changelog link lists, one per namespace.
    for namespace, lines in _copy_changelogs(packages, sphinx_map).items():
        path = _DOCS_DIR / 'reference' / f'_lib-changelogs-{namespace}.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(sorted(lines)) + '\n')
    # Write include files with toctree entries for each category.
    for category, entries in all_entries.items():
        if not entries:
            continue
        path = _include_path_for(category)
        content = _TOCTREE_HEADER + '\n'.join(sorted(entries)) + '\n' + _TOCTREE_FOOTER
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def _include_path_for(category: str) -> pathlib.Path:
    """Return where the ``_lib-{category}.md`` include file lives."""
    return _DOCS_DIR / category / f'_lib-{category}.md'


def _copy_category(
    sources: list[pathlib.Path],
    lib_path: pathlib.PurePath,
    category: str,
    sphinx_map: dict[pathlib.PurePath, str],
) -> list[str]:
    """Copy a library's docs for one category and return toctree entries."""
    if not sources:
        return []
    out_dir = _DOCS_DIR / category / 'charmlibs' / lib_path
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[str] = []
    for source in sources:
        content = source.read_text()
        title = _extract_h1(content, source)
        content = _prefix_h1(content, lib_path.name, source.suffix)
        content = _rewrite_links(content, source, sphinx_map)
        (out_dir / source.name).write_text(content)
        entries.append(f'{lib_path.name}: {title} <charmlibs/{lib_path}/{source.stem}>')
    return entries


def _copy_changelogs(
    packages: list[dict[str, Any]], sphinx_map: dict[pathlib.PurePath, str]
) -> dict[str, list[str]]:
    """Copy each package's ``CHANGELOG.md`` into the reference tree.

    Each package's change log ends up at
    ``reference/charmlibs/{pkg}/changelog.md``, with a synthetic
    ``# {pkg}: Changelog`` H1 prepended so the page has a single,
    library-scoped top-level heading. The existing per-version H1s
    (``# 1.2.3 - 4 May 2026``) are demoted to H2 so they appear as
    subsections. Relative links (e.g. to package sources) are rewritten
    with :func:`_rewrite_links` so they resolve on the published site.
    Each page is marked as an orphan, because the change logs are linked to
    rather than listed in the toctree. Packages without a ``CHANGELOG.md``
    are skipped.

    Returns bullet-list lines linking to each change log, keyed by
    namespace: ``charmlibs`` for general libraries and ``interfaces`` for
    interface libraries.
    """
    lines: dict[str, list[str]] = {}
    for pkg in packages:
        lib_path = pathlib.PurePath(pkg['path'])
        source = _REPO_ROOT / lib_path / 'CHANGELOG.md'
        if not source.is_file():
            continue
        raw = source.read_text()
        # Three conventions are in use. Most packages go straight to a
        # per-version H1 (`# 1.2.3 - 4 May 2026`), the interfaces packages open
        # with a prose `# Changelog` and use H2 for versions, and nginx_k8s
        # opens with `# Unreleased`. Drop a leading `# Changelog` rather than
        # demoting it, so the page doesn't end up with a redundant `Changelog`
        # section directly under its own title -- but match that heading by
        # name: "an H1 that doesn't start with a digit" also deletes
        # `# Unreleased`, orphaning its entries under the page title, and would
        # delete a released `# v1.2.3` too.
        body = re.sub(r'\A\s*#\s+Changelog\s*\n+', '', raw, flags=re.IGNORECASE)
        # Demote any remaining H1s (per-version headings) to H2 so the injected
        # library heading is the sole H1 for the page.
        demoted = re.sub(r'^# ', '## ', body, flags=re.MULTILINE)
        content = f'{_ORPHAN_FRONT_MATTER}# {lib_path.name}: Changelog\n\n{demoted}'
        content = _rewrite_links(content, source, sphinx_map)
        out_dir = _DOCS_DIR / 'reference' / 'charmlibs' / lib_path
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / 'changelog.md').write_text(content)
        namespace = 'interfaces' if lib_path.parts[0] == 'interfaces' else 'charmlibs'
        # Label with the import name (as the API reference does), not the
        # directory name, so `tls-certificates` reads as `tls_certificates`.
        label = lib_path.name.replace('-', '_')
        lines.setdefault(namespace, []).append(
            f'- {{doc}}`{label} </reference/charmlibs/{lib_path}/changelog>`'
        )
    return lines


def _extract_h1(content: str, source: pathlib.Path) -> str:
    """Extract the first H1 heading text from content."""
    if source.suffix == '.md':
        match = re.search(r'^# (.+)$', content, re.MULTILINE)
    else:
        match = re.search(r'^(.+)\n(?:=+|-+)$', content, re.MULTILINE)
    if not match:
        raise ValueError(f'no title found in {source}')
    return match.group(1).strip()


def _prefix_h1(content: str, lib_name: str, ext: str) -> str:
    """Prepend the library name to the first H1 heading."""
    if ext == '.md':
        return re.sub(r'^(# )', rf'\1{lib_name}: ', content, count=1, flags=re.MULTILINE)

    def _replace(m: re.Match[str]) -> str:
        title = f'{lib_name}: {m.group(1)}'
        return f'{title}\n{m.group(2)[0] * len(title)}'

    return re.sub(r'^(.+)\n(=+|-+)$', _replace, content, count=1, flags=re.MULTILINE)


def _build_sphinx_map(packages: list[dict[str, Any]]) -> dict[pathlib.PurePath, str]:
    """Build a mapping from repo-relative file paths to Sphinx doc paths.

    Covers:
    - ``.docs/`` pages (how-to, explanation, tutorials, reference, etc.)
    - Per-library diataxis docs (tutorial, how-to/*, explanation/*)
    - Interface version READMEs (``interfaces/{name}/interface/v{N}/README.md``)
    """
    docs_rel = _DOCS_DIR.relative_to(_REPO_ROOT)
    m: dict[pathlib.PurePath, str] = {}

    # Static .docs/ pages — walk all .md/.rst files (excluding build artifacts).
    skip_dirs = {'_build', '_dev', '.save', 'scripts', 'tests', 'extensions'}
    for path in _DOCS_DIR.rglob('*'):
        if path.suffix not in ('.md', '.rst'):
            continue
        rel = path.relative_to(_DOCS_DIR)
        if rel.parts[0] in skip_dirs or rel.name.startswith('_'):
            continue
        m[docs_rel / rel] = f'/{rel.with_suffix("")}'

    # Per-library diataxis docs + interface version READMEs.
    for pkg in packages:
        lib_path = pathlib.PurePath(pkg['path'])
        docs: dict[str, list[str]] = pkg.get('docs', {})
        for category, doc_files in docs.items():
            for doc_rel in doc_files:
                stem = pathlib.PurePath(doc_rel).stem
                m[lib_path / doc_rel] = f'/{category}/charmlibs/{lib_path}/{stem}'
        # Interface version READMEs (interfaces/{name}/interface/v{N}/README.md).
        if lib_path.parent.name == 'interfaces':
            interface_dir = _REPO_ROOT / lib_path / 'interface'
            for readme in interface_dir.glob('v[0-9]*/README.md'):
                m[readme.relative_to(_REPO_ROOT)] = (
                    f'/reference/interfaces/{lib_path.name}/{readme.parent.name}'
                )
        # Per-package change log — rewrite links from anywhere in the tree
        # to the docs-site copy.
        changelog = _REPO_ROOT / lib_path / 'CHANGELOG.md'
        if changelog.is_file():
            m[changelog.relative_to(_REPO_ROOT)] = f'/reference/charmlibs/{lib_path}/changelog'

    return m


def _rewrite_links(
    content: str, source_file: pathlib.Path, sphinx_map: dict[pathlib.PurePath, str]
) -> str:
    """Rewrite markdown links: Sphinx paths for known docs, GitHub URLs otherwise."""

    def _replace(m: re.Match[str]) -> str:
        text = m.group(1)
        raw_target = m.group(2)
        # Split off any anchor fragment.
        path_part, sep, raw_fragment = raw_target.partition('#')
        fragment = sep + raw_fragment  # either '' or '#something'
        # Resolve relative to the source file's directory.
        resolved = (source_file.parent / path_part).resolve()
        repo_rel = resolved.relative_to(_REPO_ROOT)  # ValueError if link goes above repo root
        # Look up in the Sphinx map, falling back to GitHub URL.
        url = sphinx_map.get(repo_rel, f'{_REPO_MAIN_URL}/{repo_rel}')
        return f'[{text}]({url}{fragment})'

    relative_link = (
        r'\[(.+?)\]'  # [link text] -- capture group 1
        r'\('  # (
        r'(?!https?://)'  # not an absolute URL
        r'([^)]+)'  # relative target -- capture group 2
        r'\)'  # )
    )
    return re.sub(relative_link, _replace, content)


if __name__ == '__main__':
    _main()
