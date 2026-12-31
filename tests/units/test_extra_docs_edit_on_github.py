# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or
# https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026, Ansible Project

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from antsibull_core import app_context
from sphinx.application import Sphinx

from antsibull_docs.docs_parsing import AnsibleCollectionMetadata
from antsibull_docs.extra_docs import CollectionExtraDocsInfoT
from antsibull_docs.jinja2 import OutputFormat
from antsibull_docs.schemas.collection_links import (
    CollectionEditOnGitHub,
    CollectionLinks,
)
from antsibull_docs.write_docs import collections as write_collections
from antsibull_docs.write_docs.collections import (
    EDIT_ON_GITHUB_DESCRIPTION_QUERY,
    insert_github_url,
    output_extra_docs,
)
from antsibull_docs.write_docs.io import Output

SAMPLE_URL = "https://github.com/org/repo/edit/main/docs/docsite/rst/guide.rst"


@pytest.mark.parametrize(
    "content, expected",
    [
        # Plain document starting with title
        (
            "Title\n=====\n\nBody text.\n",
            f":github_url: {SAMPLE_URL}\n\nTitle\n=====\n\nBody text.\n",
        ),
        # No trailing newline (without field list)
        (
            "Title\n=====",
            f":github_url: {SAMPLE_URL}\n\nTitle\n=====",
        ),
        # No trailing newline (with field list)
        (
            ":orphan:",
            f":github_url: {SAMPLE_URL}\n:orphan:",
        ),
        # Leading comment and label target
        (
            "..\n  Copyright\n\n.. _my_label:\n\nTitle\n=====\n\nBody.\n",
            (
                f":github_url: {SAMPLE_URL}\n\n..\n  Copyright\n\n"
                ".. _my_label:\n\nTitle\n=====\n\nBody.\n"
            ),
        ),
        # Existing bibliographic field list at top
        (
            ":orphan:\n\nTitle\n=====\n\nBody.\n",
            f":github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n\nBody.\n",
        ),
        # Existing bibliographic field list after comment and label
        (
            "..\n  Copyright\n\n.. _my_label:\n\n:orphan:\n:tocdepth: 2\n\nTitle\n=====\n",
            (
                "..\n  Copyright\n\n.. _my_label:\n\n"
                f":github_url: {SAMPLE_URL}\n:orphan:\n:tocdepth: 2\n\nTitle\n=====\n"
            ),
        ),
        # Existing :github_url: must not be duplicated or overwritten
        (
            ":orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n",
            ":orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n",
        ),
        # Sphinx metadata keys are case-sensitive; :Github_Url: does not set github_url
        (
            ":Github_Url: https://custom.example/edit\n\nTitle\n=====\n",
            (
                f":github_url: {SAMPLE_URL}\n"
                ":Github_Url: https://custom.example/edit\n\nTitle\n=====\n"
            ),
        ),
        # Pre-bibliographic .. raw:: directive before field list
        (
            ".. raw:: html\n\n   <!-- comment -->\n\n:orphan:\n\nTitle\n=====\n",
            (
                ".. raw:: html\n\n   <!-- comment -->\n\n"
                f":github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n"
            ),
        ),
        # Pre-bibliographic .. raw:: directive before existing :github_url:
        (
            (
                ".. raw:: html\n\n   <!-- comment -->\n\n"
                ":orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n"
            ),
            (
                ".. raw:: html\n\n   <!-- comment -->\n\n"
                ":orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n"
            ),
        ),
        # Multi-line existing field body
        (
            ":description:\n  Line 1\n  Line 2\n:orphan:\n\nTitle\n=====\n",
            (
                f":github_url: {SAMPLE_URL}\n:description:\n"
                "  Line 1\n  Line 2\n:orphan:\n\nTitle\n=====\n"
            ),
        ),
        # Field list after title is body content in Sphinx, not file-wide metadata
        (
            "Title\n=====\n\n:orphan:\n\nBody.\n",
            f":github_url: {SAMPLE_URL}\n\nTitle\n=====\n\n:orphan:\n\nBody.\n",
        ),
        # Unknown/Sphinx directive before field list: prepend so Sphinx sees metadata
        (
            ".. highlight:: yaml\n\n:orphan:\n\nTitle\n=====\n",
            f":github_url: {SAMPLE_URL}\n\n.. highlight:: yaml\n\n:orphan:\n\nTitle\n=====\n",
        ),
        # Form-feed inside comment block before bibliographic field list
        (
            "..\n  line1\fline2\n\n:orphan:\n\nTitle\n=====\n",
            f"..\n  line1\fline2\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        # Form-feed on blank line before bibliographic field list
        (
            "\f\n:orphan:\n\nTitle\n=====\n",
            f"\f\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        # UTF-8 BOM preserved without existing field list
        (
            "\ufeffTitle\n=====\n",
            f"\ufeff:github_url: {SAMPLE_URL}\n\nTitle\n=====\n",
        ),
        # UTF-8 BOM preserved with existing field list
        (
            "\ufeff:orphan:\n\nTitle\n=====\n",
            f"\ufeff:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        # UTF-8 BOM with existing :github_url:
        (
            "\ufeff:github_url: https://custom.example/edit\n\nTitle\n=====\n",
            "\ufeff:github_url: https://custom.example/edit\n\nTitle\n=====\n",
        ),
        # UTF-8 BOM with empty content
        (
            "\ufeff",
            f"\ufeff:github_url: {SAMPLE_URL}\n",
        ),
        # CRLF line endings preserved (without field list)
        (
            "Title\r\n=====\r\n\r\nBody.\r\n",
            f":github_url: {SAMPLE_URL}\r\n\r\nTitle\r\n=====\r\n\r\nBody.\r\n",
        ),
        # CRLF line endings preserved (with field list)
        (
            ":orphan:\r\n\r\nTitle\r\n=====\r\n",
            f":github_url: {SAMPLE_URL}\r\n:orphan:\r\n\r\nTitle\r\n=====\r\n",
        ),
        # CR-only line endings preserved
        (
            ":orphan:\r\rTitle\r=====\r",
            f":github_url: {SAMPLE_URL}\r:orphan:\r\rTitle\r=====\r",
        ),
        # Mixed LF/CRLF uses first line ending
        (
            "Title\n=====\r\nBody.\r\n",
            f":github_url: {SAMPLE_URL}\n\nTitle\n=====\r\nBody.\r\n",
        ),
        # Mixed CR/LF uses first line ending
        (
            "Title\r=====\nBody.\n",
            f":github_url: {SAMPLE_URL}\r\rTitle\r=====\nBody.\n",
        ),
        # Empty content
        (
            "",
            f":github_url: {SAMPLE_URL}\n",
        ),
        # Whitespace-only content
        (
            "   \n",
            f":github_url: {SAMPLE_URL}\n\n   \n",
        ),
        # Sphinx overrides .. class:: with py:class (non-PreBibliographic), so prepend
        (
            ".. class:: special\n\n:orphan:\n\nTitle\n=====\n",
            f":github_url: {SAMPLE_URL}\n\n.. class:: special\n\n:orphan:\n\nTitle\n=====\n",
        ),
        # .. rst-class:: remains PreBibliographic in Sphinx, so insert into leading field list
        (
            ".. rst-class:: special\n\n:orphan:\n\nTitle\n=====\n",
            f".. rst-class:: special\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        # Indented first lines (space, tab, formfeed, vertical tab) use empty comment terminator
        (
            " :github_url: https://custom.example/edit\n\nTitle\n=====\n",
            (
                f":github_url: {SAMPLE_URL}\n\n..\n\n"
                " :github_url: https://custom.example/edit\n\nTitle\n=====\n"
            ),
        ),
        (
            "\f:orphan:\n\nTitle\n=====\n",
            f":github_url: {SAMPLE_URL}\n\n..\n\n\f:orphan:\n\nTitle\n=====\n",
        ),
        (
            "\v:orphan:\n\nTitle\n=====\n",
            f":github_url: {SAMPLE_URL}\n\n..\n\n\v:orphan:\n\nTitle\n=====\n",
        ),
        (
            "\n\tindented\n\nTitle\n=====\n",
            f":github_url: {SAMPLE_URL}\n\n..\n\n\n\tindented\n\nTitle\n=====\n",
        ),
        # Unicode/ASCII line separators matching docutils string2lines()
        (
            "\x85\n:description:\n  Line 1\n  Line 2\n\nTitle\n=====\n",
            f"\x85\n:github_url: {SAMPLE_URL}\n:description:\n  Line 1\n  Line 2\n\nTitle\n=====\n",
        ),
        (
            "\u2028\n:orphan:\n\nTitle\n=====\n",
            f"\u2028\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        (
            "\u2029\n:orphan:\n\nTitle\n=====\n",
            f"\u2029\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        (
            "\x1c\n:orphan:\n\nTitle\n=====\n",
            f"\x1c\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        # Empty .. raw::, .. rst-class::, and .. class:: emit system_message (PreBibliographic)
        # in Sphinx, so insert into the following leading field list
        (
            ".. raw:: html\n\n:orphan:\n\nTitle\n=====\n",
            f".. raw:: html\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        (
            ".. raw:: html\n\n:orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n",
            ".. raw:: html\n\n:orphan:\n:github_url: https://custom.example/edit\n\nTitle\n=====\n",
        ),
        (
            ".. rst-class::\n\n:orphan:\n\nTitle\n=====\n",
            f".. rst-class::\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
        (
            ".. class::\n\n:orphan:\n\nTitle\n=====\n",
            f".. class::\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\nTitle\n=====\n",
        ),
    ],
)
def test_insert_github_url(content: str, expected: str) -> None:
    assert insert_github_url(content, SAMPLE_URL) == expected


def test_insert_github_url_parse_error_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_value_error(*_args: object, **_kwargs: object) -> None:
        raise ValueError("parse failed")

    monkeypatch.setattr(write_collections, "parse_document", _raise_value_error)
    content = "Title\n=====\n\nBody.\n"
    assert (
        insert_github_url(content, SAMPLE_URL)
        == f":github_url: {SAMPLE_URL}\n\n{content}"
    )


def test_insert_github_url_sphinx_metadata(tmp_path: Path) -> None:
    src = tmp_path / "src"
    out = tmp_path / "out"
    doctree = tmp_path / "doctree"
    src.mkdir()

    (src / "conf.py").write_text(
        "project = 'test'\nmaster_doc = 'index'\n", encoding="utf-8"
    )

    docs = {
        "plain": "Title\n=====\n\nBody.\n",
        "comment_label": "..\n  SPDX\n\n.. _lbl:\n\nTitle\n=====\n\nBody.\n",
        "with_orphan": "..\n  SPDX\n\n:orphan:\n:tocdepth: 2\n\nTitle\n=====\n\nBody.\n",
        "existing_url": (
            ":orphan:\n:github_url: https://existing.example/edit\n\n"
            "Title\n=====\n\nBody.\n"
        ),
        "field_after_title": "Title\n=====\n\n:orphan:\n\nBody.\n",
        "highlight_before_field": ".. highlight:: yaml\n\n:orphan:\n\nTitle\n=====\n\nBody.\n",
        "formfeed_before_field": "\f\n:orphan:\n\nTitle\n=====\n\nBody.\n",
        "comment_formfeed": "..\n  line1\fline2\n\n:orphan:\n\nTitle\n=====\n\nBody.\n",
        "raw_before_orphan": (
            ".. raw:: html\n\n   <!-- comment -->\n\n:orphan:\n\nTitle\n=====\n\nBody.\n"
        ),
        "mixed_case_url": (
            ":Github_Url: https://custom.example/edit\n\nTitle\n=====\n\nBody.\n"
        ),
        "class_before_orphan": ".. class:: special\n\n:orphan:\n\nTitle\n=====\n",
        "rst_class_before_orphan": ".. rst-class:: special\n\n:orphan:\n\nTitle\n=====\n",
        "indented_space": " :github_url: https://custom.example/edit\n\nTitle\n=====\n",
        "indented_formfeed": "\f:orphan:\n\nTitle\n=====\n",
        "indented_vtab": "\v:orphan:\n\nTitle\n=====\n",
        "nel_before_field": "\x85\n:description:\n  Line 1\n  Line 2\n\nTitle\n=====\n",
        "ls_before_field": "\u2028\n:orphan:\n\nTitle\n=====\n",
        "raw_empty_before_orphan": ".. raw:: html\n\n:orphan:\n\nTitle\n=====\n",
        "raw_empty_existing_url": (
            ".. raw:: html\n\n:orphan:\n:github_url: https://custom.example/edit\n\n"
            "Title\n=====\n"
        ),
        "rst_class_no_arg": ".. rst-class::\n\n:orphan:\n\nTitle\n=====\n",
        "class_no_arg": ".. class::\n\n:orphan:\n\nTitle\n=====\n",
    }
    (src / "index.rst").write_text(
        (
            "Index\n=====\n\n.. toctree::\n\n"
            "   plain\n   comment_label\n   field_after_title\n"
            "   highlight_before_field\n   mixed_case_url\n"
            "   class_before_orphan\n   indented_space\n"
            "   indented_formfeed\n   indented_vtab\n   nel_before_field\n"
        ),
        encoding="utf-8",
    )
    for name, raw in docs.items():
        (src / f"{name}.rst").write_text(
            insert_github_url(raw, SAMPLE_URL), encoding="utf-8"
        )

    app = Sphinx(
        str(src), str(src), str(out), str(doctree), "html", status=None, warning=None
    )
    app.build()

    assert app.env.metadata["plain"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["comment_label"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["with_orphan"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["with_orphan"]["orphan"] == ""
    assert app.env.metadata["with_orphan"]["tocdepth"] == 2
    assert (
        app.env.metadata["existing_url"]["github_url"]
        == "https://existing.example/edit"
    )
    assert app.env.metadata["field_after_title"]["github_url"] == SAMPLE_URL
    assert "orphan" not in app.env.metadata["field_after_title"]
    assert app.env.metadata["highlight_before_field"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["formfeed_before_field"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["formfeed_before_field"]
    assert app.env.metadata["comment_formfeed"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["comment_formfeed"]
    assert app.env.metadata["raw_before_orphan"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["raw_before_orphan"]
    assert app.env.metadata["mixed_case_url"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["class_before_orphan"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["rst_class_before_orphan"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["rst_class_before_orphan"]
    assert app.env.metadata["indented_space"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["indented_formfeed"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["indented_vtab"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["nel_before_field"]["github_url"] == SAMPLE_URL
    assert app.env.metadata["nel_before_field"]["description"] == "Line 1\nLine 2"
    assert app.env.metadata["ls_before_field"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["ls_before_field"]
    assert app.env.metadata["raw_empty_before_orphan"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["raw_empty_before_orphan"]
    assert (
        app.env.metadata["raw_empty_existing_url"]["github_url"]
        == "https://custom.example/edit"
    )
    assert "orphan" in app.env.metadata["raw_empty_existing_url"]
    assert app.env.metadata["rst_class_no_arg"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["rst_class_no_arg"]
    assert app.env.metadata["class_no_arg"]["github_url"] == SAMPLE_URL
    assert "orphan" in app.env.metadata["class_no_arg"]

    # Verify insert_github_url stays isolated after Sphinx has registered global directives
    late_toctree = (
        "..\n  Copyright\n\n:orphan:\n\nTitle\n=====\n\n.. toctree::\n\n   plain\n"
    )
    assert insert_github_url(late_toctree, SAMPLE_URL) == (
        f"..\n  Copyright\n\n:github_url: {SAMPLE_URL}\n:orphan:\n\n"
        "Title\n=====\n\n.. toctree::\n\n   plain\n"
    )
    existing_late_hl = (
        "..\n  Copyright\n\n:orphan:\n:github_url: https://custom.example/edit\n\n"
        "Title\n=====\n\n.. highlight:: yaml\n"
    )
    assert insert_github_url(existing_late_hl, SAMPLE_URL) == existing_late_hl


def test_output_extra_docs_edit_on_github(tmp_path: Path) -> None:
    col_dir = tmp_path / "ns" / "col"
    rst_dir = col_dir / "docs" / "docsite" / "rst" / "guides"
    rst_dir.mkdir(parents=True)
    source_file = rst_dir / "my_guide.rst"
    original_content = (
        ".. _ansible_collections.ns.col.docsite.my_guide:\n\nMy Guide\n========\n"
    )
    source_file.write_text(original_content, encoding="utf-8")

    extra_docs_data: dict[str, CollectionExtraDocsInfoT] = {
        "ns.col": (
            [],
            [(str(source_file), os.path.join("docsite", "guides", "my_guide.rst"))],
        )
    }
    collection_metadata = {
        "ns.col": AnsibleCollectionMetadata.empty(path=str(col_dir)),
    }
    link_data = {
        "ns.col": CollectionLinks(
            edit_on_github=CollectionEditOnGitHub(
                repository="org/repo",
                branch="main",
                path_prefix="sub/dir",
            )
        )
    }

    token = app_context.lib_ctx.set(app_context.LibContext())
    try:
        # 1. ansible-docsite with edit_on_github and path_prefix -> injects :github_url:
        out_docsite = tmp_path / "out_docsite"
        out_docsite.mkdir()
        asyncio.run(
            output_extra_docs(
                Output(out_docsite),
                extra_docs_data,
                collection_metadata=collection_metadata,
                link_data=link_data,
                output_format=OutputFormat.ANSIBLE_DOCSITE,
            )
        )
        written = (
            out_docsite
            / "collections"
            / "ns"
            / "col"
            / "docsite"
            / "guides"
            / "my_guide.rst"
        ).read_text(encoding="utf-8")
        expected_url = (
            "https://github.com/org/repo/edit/main/sub/dir/docs/docsite/rst/guides/my_guide.rst"
            + EDIT_ON_GITHUB_DESCRIPTION_QUERY
        )
        assert written == f":github_url: {expected_url}\n\n{original_content}"

        # 2. squash_hierarchy=True with empty path_prefix -> injects :github_url: at squashed path
        out_squashed = tmp_path / "out_squashed"
        out_squashed.mkdir()
        link_data_no_prefix = {
            "ns.col": CollectionLinks(
                edit_on_github=CollectionEditOnGitHub(
                    repository="org/repo",
                    branch="main",
                    path_prefix="",
                )
            )
        }
        asyncio.run(
            output_extra_docs(
                Output(out_squashed),
                extra_docs_data,
                squash_hierarchy=True,
                collection_metadata=collection_metadata,
                link_data=link_data_no_prefix,
                output_format=OutputFormat.ANSIBLE_DOCSITE,
            )
        )
        written_squashed = (
            out_squashed / "docsite" / "guides" / "my_guide.rst"
        ).read_text(encoding="utf-8")
        expected_url_no_prefix = (
            "https://github.com/org/repo/edit/main/docs/docsite/rst/guides/my_guide.rst"
            + EDIT_ON_GITHUB_DESCRIPTION_QUERY
        )
        assert (
            written_squashed
            == f":github_url: {expected_url_no_prefix}\n\n{original_content}"
        )

        # 3. simplified-rst -> unchanged copy
        out_simplified = tmp_path / "out_simplified"
        out_simplified.mkdir()
        asyncio.run(
            output_extra_docs(
                Output(out_simplified),
                extra_docs_data,
                collection_metadata=collection_metadata,
                link_data=link_data,
                output_format=OutputFormat.SIMPLIFIED_RST,
            )
        )
        written_simplified = (
            out_simplified
            / "collections"
            / "ns"
            / "col"
            / "docsite"
            / "guides"
            / "my_guide.rst"
        ).read_text(encoding="utf-8")
        assert written_simplified == original_content

        # 4. No edit_on_github configured -> unchanged copy
        out_no_eog = tmp_path / "out_no_eog"
        out_no_eog.mkdir()
        asyncio.run(
            output_extra_docs(
                Output(out_no_eog),
                extra_docs_data,
                collection_metadata=collection_metadata,
                link_data={"ns.col": CollectionLinks()},
                output_format=OutputFormat.ANSIBLE_DOCSITE,
            )
        )
        written_no_eog = (
            out_no_eog
            / "collections"
            / "ns"
            / "col"
            / "docsite"
            / "guides"
            / "my_guide.rst"
        ).read_text(encoding="utf-8")
        assert written_no_eog == original_content

        # 5. Backwards-compatible call without link_data/collection_metadata -> unchanged copy
        out_compat = tmp_path / "out_compat"
        out_compat.mkdir()
        asyncio.run(output_extra_docs(Output(out_compat), extra_docs_data))
        written_compat = (
            out_compat
            / "collections"
            / "ns"
            / "col"
            / "docsite"
            / "guides"
            / "my_guide.rst"
        ).read_text(encoding="utf-8")
        assert written_compat == original_content

        # 6. Missing collection entry in link_data or collection_metadata -> unchanged copy
        out_missing = tmp_path / "out_missing"
        out_missing.mkdir()
        asyncio.run(
            output_extra_docs(
                Output(out_missing),
                extra_docs_data,
                collection_metadata={},
                link_data=link_data,
                output_format=OutputFormat.ANSIBLE_DOCSITE,
            )
        )
        written_missing = (
            out_missing
            / "collections"
            / "ns"
            / "col"
            / "docsite"
            / "guides"
            / "my_guide.rst"
        ).read_text(encoding="utf-8")
        assert written_missing == original_content

        # 7. External source_path outside collection_meta.path -> unchanged copy (no ../)
        external_file = tmp_path / "outside.rst"
        external_file.write_text(original_content, encoding="utf-8")
        out_external = tmp_path / "out_external"
        out_external.mkdir()
        asyncio.run(
            output_extra_docs(
                Output(out_external),
                {
                    "ns.col": (
                        [],
                        [(str(external_file), os.path.join("docsite", "outside.rst"))],
                    )
                },
                collection_metadata=collection_metadata,
                link_data=link_data,
                output_format=OutputFormat.ANSIBLE_DOCSITE,
            )
        )
        written_external = (
            out_external / "collections" / "ns" / "col" / "docsite" / "outside.rst"
        ).read_text(encoding="utf-8")
        assert written_external == original_content
    finally:
        app_context.lib_ctx.reset(token)
