# Author: Toshio Kuratomi <tkuratom@redhat.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or
# https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2020, Ansible Project
"""Output collection documentation."""

from __future__ import annotations

import asyncio
import os
import re
from collections.abc import Mapping
from pathlib import Path

import asyncio_pool  # type: ignore[import]
from antsibull_core import app_context
from antsibull_core.logging import get_module_logger
from antsibull_core.schemas.collection_meta import (
    CollectionsMetadata,
    RemovedCollectionMetadata,
)
from antsibull_docutils.utils import parse_document
from antsibull_fileutils.io import read_file
from docutils import nodes
from docutils.parsers.rst import Directive, directives, roles
from jinja2 import Template
from packaging.specifiers import SpecifierSet

from ..collection_links import CollectionLinks
from ..docs_parsing import AnsibleCollectionMetadata
from ..extra_docs import CollectionExtraDocsInfoT
from ..jinja2 import FilenameGenerator, OutputFormat
from ..jinja2.environment import doc_environment, get_template_filename
from ..utils.collection_name_transformer import CollectionNameTransformer
from . import BasicPluginInfo, CollectionInfoT, _get_collection_dir, _render_template
from .io import Output

mlog = get_module_logger(__name__)


def _parse_required_ansible(requires_ansible: str) -> list[str]:
    result = []
    for specifier in reversed(
        sorted(
            SpecifierSet(requires_ansible),
            key=lambda specifier: (specifier.operator, specifier.version),
        )
    ):
        if specifier.operator == ">=":
            result.append(f"{specifier.version} or newer")
        elif specifier.operator == ">":
            result.append(f"newer than {specifier.version}")
        elif specifier.operator == "<=":
            result.append(f"{specifier.version} or older")
        elif specifier.operator == "<":
            result.append(f"older than {specifier.version}")
        elif specifier.operator == "!=":
            result.append(f"version {specifier.version} is specifically not supported")
        elif specifier.operator == "==":
            result.append(f"version {specifier.version} is specifically supported")
        else:
            result.append(f"{specifier.operator} {specifier.version}")
    return result


async def write_collection_index(
    collection_name: str,
    plugin_maps: Mapping[str, Mapping[str, BasicPluginInfo]],
    template: Template,
    output: Output,
    collection_dir: str,
    collection_meta: AnsibleCollectionMetadata,
    extra_docs_data: CollectionExtraDocsInfoT,
    link_data: CollectionLinks,
    output_format: OutputFormat,
    filename_generator: FilenameGenerator,  # pylint: disable=unused-argument
    breadcrumbs: bool = True,
    for_official_docsite: bool = False,
    squash_hierarchy: bool = False,
    add_version: bool = True,
) -> None:
    """
    Write an index page for each collection.

    The per-collection index page links to plugins for each collection.

    :arg plugin_maps: Mapping of plugin_type to Mapping of plugin_name to short_description.
    :arg template: A template to render the collection index.
    :arg output: Output helper for writing output.
    :arg collection_meta: Metadata for the collection.
    :arg extra_docs_data: Extra docs data for the collection.
    :arg link_data: Links for the collection.
    :kwarg breadcrumbs: Default True.  Set to False if breadcrumbs for collections should be
        disabled.  This will disable breadcrumbs but save on memory usage.
    :kwarg for_official_docsite: Default False.  Set to True to use wording specific for the
        official docsite on docs.ansible.com.
    :kwarg squash_hierarchy: If set to ``True``, no directory hierarchy will be used.
        Undefined behavior if documentation for multiple collections are created.
    :kwarg add_version: If set to ``False``, will not insert antsibull-docs' version into
        the generated files.
    """
    flog = mlog.fields(func="write_collection_index")
    flog.debug("Enter")

    requires_ansible = []
    if collection_name != "ansible.builtin" and collection_meta.requires_ansible:
        try:
            requires_ansible = _parse_required_ansible(collection_meta.requires_ansible)
        except Exception as exc:  # pylint:disable=broad-except
            flog.fields(
                collection_name=collection_name,
                exception=exc,
            ).error(
                "Cannot parse required_ansible specifier set for {collection_name}",
                collection_name=collection_name,
            )
    index_file = os.path.join(collection_dir, f"index{output_format.output_extension}")
    index_contents = _render_template(
        template,
        index_file,
        collection_name=collection_name,
        plugin_maps=plugin_maps,
        collection_version=collection_meta.version,
        requires_ansible=requires_ansible,
        link_data=link_data,
        breadcrumbs=breadcrumbs,
        extra_docs_sections=extra_docs_data[0],
        collection_authors=link_data.authors,
        collection_description=link_data.description,
        collection_links=link_data.links,
        collection_communication=link_data.communication,
        for_official_docsite=for_official_docsite,
        squash_hierarchy=squash_hierarchy,
        has_changelog=collection_meta.docs_config.changelog.write_changelog,
        add_version=add_version,
        collection_deprecation_info=collection_meta.deprecation_info,
    )

    await output.write_file(index_file, index_contents)

    flog.debug("Leave")


async def write_collection_tombstone(
    collection_name: str,
    template: Template,
    output: Output,
    collection_dir: str,
    collection_metadata: RemovedCollectionMetadata,
    output_format: OutputFormat,
    filename_generator: FilenameGenerator,  # pylint: disable=unused-argument
    breadcrumbs: bool = True,
    for_official_docsite: bool = False,
    squash_hierarchy: bool = False,
    add_version: bool = True,
) -> None:
    """
    Write a tombstone page for a collection.

    :arg template: A template to render the collection tombstone.
    :arg output: Output helper for writing output.
    :arg collection_metadata: Removal metadata for the collection.
    :kwarg breadcrumbs: Default True.  Set to False if breadcrumbs for collections should be
        disabled.  This will disable breadcrumbs but save on memory usage.
    :kwarg for_official_docsite: Default False.  Set to True to use wording specific for the
        official docsite on docs.ansible.com.
    :kwarg squash_hierarchy: If set to ``True``, no directory hierarchy will be used.
        Undefined behavior if documentation for multiple collections are created.
    :kwarg add_version: If set to ``False``, will not insert antsibull-docs' version into
        the generated files.
    """
    flog = mlog.fields(func="write_collection_tombstone")
    flog.debug("Enter")

    index_file = os.path.join(collection_dir, f"index{output_format.output_extension}")
    index_contents = _render_template(
        template,
        index_file,
        collection_name=collection_name,
        collection_removal_version=collection_metadata.removal.version,
        breadcrumbs=breadcrumbs,
        for_official_docsite=for_official_docsite,
        squash_hierarchy=squash_hierarchy,
        add_version=add_version,
    )

    await output.write_file(index_file, index_contents)

    flog.debug("Leave")


async def output_collection_indexes(
    collection_to_plugin_info: CollectionInfoT,
    output: Output,
    collection_metadata: Mapping[str, AnsibleCollectionMetadata],
    extra_docs_data: Mapping[str, CollectionExtraDocsInfoT],
    link_data: Mapping[str, CollectionLinks],
    collection_url: CollectionNameTransformer,
    collection_install: CollectionNameTransformer,
    output_format: OutputFormat,
    filename_generator: FilenameGenerator,
    squash_hierarchy: bool = False,
    breadcrumbs: bool = True,
    for_official_docsite: bool = False,
    referable_envvars: set[str] | None = None,
    add_version: bool = True,
) -> None:
    """
    Generate collection-level index pages for the collections.

    :arg collection_to_plugin_info: Mapping of collection_name to Mapping of plugin_type to
        Mapping of plugin_name to short_description.
    :arg output: Output helper for writing output.
    :arg collection_metadata: Dictionary mapping collection names to collection metadata objects.
    :arg extra_docs_data: Dictionary mapping collection names to CollectionExtraDocsInfoT.
    :arg link_data: Dictionary mapping collection names to CollectionLinks.
    :kwarg squash_hierarchy: If set to ``True``, no directory hierarchy will be used.
        Undefined behavior if documentation for multiple collections are created.
    :kwarg breadcrumbs: Default True.  Set to False if breadcrumbs for collections should be
        disabled.  This will disable breadcrumbs but save on memory usage.
    :kwarg for_official_docsite: Default False.  Set to True to use wording specific for the
        official docsite on docs.ansible.com.
    :kwarg referable_envvars: Optional set of environment variables that can be referenced.
    :kwarg output_format: The output format to use.
    :kwarg add_version: If set to ``False``, will not insert antsibull-docs' version into
        the generated files.
    """
    flog = mlog.fields(func="output_collection_indexes")
    flog.debug("Enter")

    if collection_metadata is None:
        collection_metadata = {}

    env = doc_environment(
        collection_url=collection_url,
        collection_install=collection_install,
        referable_envvars=referable_envvars,
        output_format=output_format,
        filename_generator=filename_generator,
    )
    # Get the templates
    collection_plugins_tmpl = env.get_template(
        get_template_filename("plugins_by_collection", output_format)
    )

    writers = []
    lib_ctx = app_context.lib_ctx.get()

    async with asyncio_pool.AioPool(size=lib_ctx.thread_max) as pool:
        for collection_name, plugin_maps in collection_to_plugin_info.items():
            namespace, collection = collection_name.split(".", 1)
            collection_dir = _get_collection_dir(
                output,
                namespace,
                collection,
                squash_hierarchy=squash_hierarchy,
                create_if_not_exists=True,
            )
            writers.append(
                await pool.spawn(
                    write_collection_index(
                        collection_name,
                        plugin_maps,
                        collection_plugins_tmpl,
                        output,
                        collection_dir,
                        collection_metadata[collection_name],
                        extra_docs_data[collection_name],
                        link_data[collection_name],
                        output_format,
                        filename_generator,
                        breadcrumbs=breadcrumbs,
                        for_official_docsite=for_official_docsite,
                        squash_hierarchy=squash_hierarchy,
                        add_version=add_version,
                    )
                )
            )

        await asyncio.gather(*writers)

    flog.debug("Leave")


async def output_collection_tombstones(
    collections_metadata: CollectionsMetadata | None,
    output: Output,
    collection_url: CollectionNameTransformer,
    collection_install: CollectionNameTransformer,
    output_format: OutputFormat,
    filename_generator: FilenameGenerator,
    squash_hierarchy: bool = False,
    breadcrumbs: bool = True,
    for_official_docsite: bool = False,
    add_version: bool = True,
) -> None:
    """
    Generate collection-level index pages for the collections.

    :arg collections_metadata: Metadata on collections.
    :arg output: Output helper for writing output.
    :kwarg squash_hierarchy: If set to ``True``, no directory hierarchy will be used.
        Undefined behavior if documentation for multiple collections are created.
    :kwarg breadcrumbs: Default True.  Set to False if breadcrumbs for collections should be
        disabled.  This will disable breadcrumbs but save on memory usage.
    :kwarg for_official_docsite: Default False.  Set to True to use wording specific for the
        official docsite on docs.ansible.com.
    :kwarg output_format: The output format to use.
    :kwarg add_version: If set to ``False``, will not insert antsibull-docs' version into
        the generated files.
    """
    flog = mlog.fields(func="output_collection_tombstones")
    flog.debug("Enter")

    if collections_metadata is None:
        return

    env = doc_environment(
        collection_url=collection_url,
        collection_install=collection_install,
        referable_envvars=None,
        output_format=output_format,
        filename_generator=filename_generator,
    )
    # Get the templates
    collection_tombstone_tmpl = env.get_template(
        get_template_filename("collection-tombstone", output_format)
    )

    writers = []
    lib_ctx = app_context.lib_ctx.get()

    async with asyncio_pool.AioPool(size=lib_ctx.thread_max) as pool:
        for (
            collection_name,
            collection_meta,
        ) in collections_metadata.removed_collections.items():
            namespace, collection = collection_name.split(".", 1)
            collection_dir = _get_collection_dir(
                output,
                namespace,
                collection,
                squash_hierarchy=squash_hierarchy,
                create_if_not_exists=True,
            )
            writers.append(
                await pool.spawn(
                    write_collection_tombstone(
                        collection_name,
                        collection_tombstone_tmpl,
                        output,
                        collection_dir,
                        collection_meta,
                        output_format,
                        filename_generator,
                        breadcrumbs=breadcrumbs,
                        for_official_docsite=for_official_docsite,
                        squash_hierarchy=squash_hierarchy,
                        add_version=add_version,
                    )
                )
            )

        await asyncio.gather(*writers)

    flog.debug("Leave")


EDIT_ON_GITHUB_DESCRIPTION_QUERY = (
    "?description=%23%23%23%23%23%20SUMMARY%0A%3C!---%20Your%20description%20here%20--%3E"
    "%0A%0A%0A%23%23%23%23%23%20ISSUE%20TYPE%0A-%20Docs%20Pull%20Request"
    "%0A%0A%2Blabel:%20docsite_pr"
)


_NEWLINE_RE = re.compile(r"\r\n|\n|\r")
# Match docutils.statemachine.string2lines(..., convert_whitespace=True):
# str.splitlines() separators excluding \v and \f (which docutils converts to spaces).
_DOCUTILS_LINE_BREAK_CHARS = "\r\n\x1c\x1d\x1e\x85\u2028\u2029"
_SPLIT_LINES_RE = re.compile(
    r"[^\r\n\x1c-\x1e\x85\u2028\u2029]*(?:\r\n|[\r\n\x1c-\x1e\x85\u2028\u2029])"
    r"|[^\r\n\x1c-\x1e\x85\u2028\u2029]+"
)


class _PreBibliographicRawDirective(Directive):
    """Lightweight placeholder for ``.. raw::`` so docutils emits a PreBibliographic node."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = True
    option_spec = {  # type: ignore[assignment]
        "file": directives.path,
        "url": directives.uri,
        "encoding": directives.encoding,
        "class": directives.class_option,
        "name": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        return [nodes.raw("", "")]


class _NonBibliographicDirective(Directive):
    """Placeholder for directives Sphinx maps to non-PreBibliographic nodes (e.g. ``class``)."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = True

    def run(self) -> list[nodes.Node]:
        return [nodes.container()]


def _parse_rst_isolated(content: str) -> nodes.document:
    # pylint: disable=protected-access
    saved_directives = directives._directives.copy()
    saved_roles = roles._roles.copy()
    try:
        directives._directives.clear()
        roles._roles.clear()
        directives._directives["raw"] = _PreBibliographicRawDirective
        # Sphinx overrides docutils's ``.. class::`` with ``py:class`` (non-PreBibliographic),
        # while keeping docutils's class directive under ``.. rst-class::``.
        directives._directives["class"] = _NonBibliographicDirective
        return parse_document(content, parser_name="restructuredtext")
    finally:
        directives._directives.clear()
        directives._directives.update(saved_directives)
        roles._roles.clear()
        roles._roles.update(saved_roles)


def _detect_newline(content: str) -> str:
    match = _NEWLINE_RE.search(content)
    return match.group(0) if match else "\n"


def _starts_with_indented_line(content: str) -> bool:
    for line in _SPLIT_LINES_RE.findall(content):
        stripped = line.rstrip(_DOCUTILS_LINE_BREAK_CHARS)
        if stripped.strip(" \t\f\v"):
            return stripped[0] in " \t\f\v"
    return False


def _prepend_github_url(bom: str, field_line: str, newline: str, content: str) -> str:
    if _starts_with_indented_line(content):
        return f"{bom}{field_line}{newline}..{newline}{newline}{content}"
    return f"{bom}{field_line}{newline}{content}"


def _find_leading_field_list(document: nodes.document) -> nodes.field_list | None:
    for child in document.children:
        if isinstance(child, nodes.system_message):
            if any(
                "Unknown directive type" in part.astext() for part in child.children
            ):
                return None
            continue
        if isinstance(child, nodes.PreBibliographic):
            continue
        return child if isinstance(child, nodes.field_list) else None
    return None


def _has_github_url_field(field_list: nodes.field_list) -> bool:
    return any(
        isinstance(field, nodes.field)
        and len(field) >= 1
        and field[0].astext().strip() == "github_url"
        for field in field_list.children
    )


def insert_github_url(content: str, github_url: str) -> str:
    """
    Insert a ``:github_url:`` bibliographic field into an RST document if it
    does not already define one.
    """
    bom = ""
    if content.startswith("\ufeff"):
        bom = "\ufeff"
        content = content[1:]

    newline = _detect_newline(content)
    field_line = f":github_url: {github_url}{newline}"

    if not content:
        return f"{bom}{field_line}"

    try:
        document = _parse_rst_isolated(content)
    except ValueError:
        return _prepend_github_url(bom, field_line, newline, content)

    candidate = _find_leading_field_list(document)
    if candidate is not None:
        if _has_github_url_field(candidate):
            return f"{bom}{content}"
        first_line = candidate[0].line if len(candidate) > 0 else candidate.line
        lines = _SPLIT_LINES_RE.findall(content)
        if first_line is not None and 1 <= first_line <= len(lines):
            lines.insert(first_line - 1, field_line)
            return f"{bom}{''.join(lines)}"

    return _prepend_github_url(bom, field_line, newline, content)


async def _write_extra_doc_with_github_url(
    output: Output,
    source_path: str,
    dest_path: str,
    github_url: str,
) -> None:
    content = await read_file(source_path, encoding="utf-8")
    updated_content = insert_github_url(content, github_url)
    await output.write_file(dest_path, updated_content)


async def output_extra_docs(
    output: Output,
    extra_docs_data: Mapping[str, CollectionExtraDocsInfoT],
    squash_hierarchy: bool = False,
    *,
    collection_metadata: Mapping[str, AnsibleCollectionMetadata] | None = None,
    link_data: Mapping[str, CollectionLinks] | None = None,
    output_format: OutputFormat = OutputFormat.ANSIBLE_DOCSITE,
) -> None:
    """
    Write extra docs pages for the collections.

    :arg output: Output helper for writing output.
    :arg extra_docs_data: Dictionary mapping collection names to CollectionExtraDocsInfoT.
    :arg squash_hierarchy: If set to ``True``, no directory hierarchy will be used.
                           Undefined behavior if documentation for multiple collections are
                           created.
    :kwarg collection_metadata: Dictionary mapping collection names to collection metadata.
    :kwarg link_data: Dictionary mapping collection names to collection links data.
    :kwarg output_format: The output format to use.
    """
    flog = mlog.fields(func="output_extra_docs")
    flog.debug("Enter")

    writers = []
    lib_ctx = app_context.lib_ctx.get()

    async with asyncio_pool.AioPool(size=lib_ctx.thread_max) as pool:
        for collection_name, (dummy, documents) in extra_docs_data.items():
            namespace, collection = collection_name.split(".", 1)
            collection_dir = _get_collection_dir(
                output,
                namespace,
                collection,
                squash_hierarchy=squash_hierarchy,
                create_if_not_exists=True,
            )
            eog = None
            collection_meta = None
            if (
                output_format == OutputFormat.ANSIBLE_DOCSITE
                and link_data is not None
                and collection_metadata is not None
            ):
                collection_links = link_data.get(collection_name)
                collection_meta = collection_metadata.get(collection_name)
                if collection_links is not None and collection_meta is not None:
                    eog = collection_links.edit_on_github

            for source_path, rel_path in documents:
                dest_path = os.path.join(collection_dir, rel_path)
                output.ensure_directory(os.path.dirname(dest_path))
                gh_rel_path = None
                if eog is not None and collection_meta is not None:
                    try:
                        rel = os.path.relpath(source_path, collection_meta.path)
                    except ValueError:
                        rel = None
                    if (
                        rel is not None
                        and rel != ".."
                        and not rel.startswith(f"..{os.sep}")
                    ):
                        gh_rel_path = Path(rel).as_posix()

                if eog is not None and gh_rel_path is not None:
                    edit_on_github_url = (
                        f"https://github.com/{eog.repository}/"
                        f"edit/{eog.branch}/{eog.path_prefix}{gh_rel_path}"
                        f"{EDIT_ON_GITHUB_DESCRIPTION_QUERY}"
                    )
                    writers.append(
                        await pool.spawn(
                            _write_extra_doc_with_github_url(
                                output, source_path, dest_path, edit_on_github_url
                            )
                        )
                    )
                else:
                    writers.append(
                        await pool.spawn(output.copy_file(source_path, dest_path))
                    )

        await asyncio.gather(*writers)

    flog.debug("Leave")
