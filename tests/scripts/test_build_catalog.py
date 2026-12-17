# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for the GitHub Pages plugin catalog generator."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

import build_catalog as bc


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _tree(
    root: Path,
    *,
    plugin: str = "ankyr",
    skill_description: str | None = "Does a thing. Use it often.",
    hooks: bool = False,
    requires: tuple[str, ...] = (),
) -> Path:
    """Write a one-plugin neutral marketplace tree under ``root``."""
    _write(
        root / "marketplace.yaml",
        f"name: ankyr\npluginRoot: plugins\npluginOrder:\n- {plugin}\n",
    )
    _write(
        root / "pyproject.toml",
        '[project]\nname = "demo"\nversion = "9.9.9"\n',
    )
    plugin_dir = root / "plugins" / plugin
    meta = (
        f"name: {plugin}\n"
        "displayName: Demo Plugin\n"
        "description: Demo plugin description.\n"
        "repository: https://github.com/example/repo/\n"
    )
    if requires:
        meta += "requires:\n" + "".join(f"- {name}\n" for name in requires)
    if hooks:
        _write(
            plugin_dir / "hooks" / "hooks.yaml",
            "version: 1\n"
            "hooks:\n"
            "  stop:\n"
            "  - command: bash ./hooks/run-python.sh gate.py\n",
        )
    _write(plugin_dir / "plugin.yaml", meta)
    front = (
        f"description: {skill_description}\n" if skill_description is not None else ""
    )
    _write(
        plugin_dir / "skills" / "demo-skill" / "SKILL.md",
        f"---\nname: demo-skill\n{front}---\n\nBody\n",
    )
    _write(
        plugin_dir / "rules" / "nested" / "demo-rule.mdc",
        "---\ndescription: Demo rule text\nalwaysApply: false\n---\n",
    )
    return root


def test_parse_frontmatter_reads_folded_block_scalar() -> None:
    text = (
        "---\nname: x\ndescription: >-\n  First line\n  second line.\nmodel: y\n---\n"
    )

    meta = bc.parse_frontmatter(text)

    assert meta == {
        "name": "x",
        "description": "First line second line.",
        "model": "y",
    }


def test_parse_frontmatter_unquotes_and_ignores_missing_block() -> None:
    assert bc.parse_frontmatter('---\nglobs: "**/*.tsx"\n---\n') == {
        "globs": "**/*.tsx"
    }
    assert bc.parse_frontmatter("no frontmatter") == {}


def test_first_sentence_keeps_version_numbers_and_stops_at_sentence() -> None:
    text = "Python 3.12+ syntax, typing.\n  Use when writing .py files."

    assert bc.first_sentence(text) == "Python 3.12+ syntax, typing."


def test_current_tree_puts_every_marketplace_plugin_on_a_shelf() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)

    assert catalog.plugins
    assert {plugin.shelf for plugin in catalog.plugins} <= set(bc.SHELF_ORDER)
    assert set(bc.SHELF_BY_PLUGIN) == {plugin.slug for plugin in catalog.plugins}


def test_current_tree_every_supply_has_a_description() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)

    for plugin in catalog.plugins:
        supplies = [*plugin.skills, *plugin.rules, *plugin.agents, *plugin.hooks]
        assert plugin.skills, plugin.slug
        assert all(item.name and item.description for item in supplies), plugin.slug


def _page(catalog: bc.Catalog) -> str:
    template = (bc.REPO_ROOT / "catalog" / "index.html").read_text(encoding="utf-8")
    return bc.fill_template(template, bc.render_fragments(catalog))


def test_current_tree_page_names_every_plugin_and_review_hooks() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)

    page = _page(catalog)

    for plugin in catalog.plugins:
        assert f">{plugin.display_name}</h2>" in page
        assert f'href="#{plugin.slug}"' in page
    review = next(p for p in catalog.plugins if p.slug == "ankyr-review")
    for event in ("subagentStart", "subagentStop", "afterFileEdit", "stop"):
        assert f"<code>{event}</code>" in page
    assert review.hooks


def test_page_has_one_h1_and_one_card_per_plugin() -> None:
    page = _page(bc.load_catalog(bc.REPO_ROOT))

    assert page.count("<h1>") == 1
    assert page.count('<a class="card"') == len(bc.load_catalog(bc.REPO_ROOT).plugins)
    assert '<span aria-current="page">Dev</span>' in page


def test_grid_cards_name_summarize_and_count() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    grid = bc.render_fragments(catalog)["grid"]

    for plugin in catalog.plugins:
        assert f'href="#{plugin.slug}"' in grid
        assert f">{plugin.display_name}</span>" in grid
        assert f'data-plugin="{plugin.slug}"' in grid
    assert f'data-shelf="{plugin.shelf.lower()}"' in grid
    review = next(p for p in catalog.plugins if p.slug == "ankyr-review")
    assert 'href="#ankyr-review"' in grid
    assert "1 rule · 2 agents · 6 hooks" in grid
    assert bc.first_sentence(review.description) in grid
    for plugin in catalog.plugins:
        assert f'<span class="tag tag-{plugin.shelf.lower()}">' in grid
        assert f'src="logos/dark/{plugin.slug}.svg"' in grid
        assert f'src="logos/light/{plugin.slug}.svg"' in grid


def test_grid_is_one_flat_list_in_shelf_order() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    grid = bc.render_fragments(catalog)["grid"]

    assert 'class="shelf' not in grid
    assert grid.count('<ul class="grid"') == 1
    shelves = re.findall(r'data-shelf="(\w+)"', grid)
    expected = [shelf.lower() for shelf in bc.SHELF_ORDER]
    assert shelves == sorted(shelves, key=expected.index)
    assert len(shelves) == len(catalog.plugins)


def test_details_carry_shelf_meta_and_group_counts() -> None:
    plugins = bc.render_fragments(bc.load_catalog(bc.REPO_ROOT))["plugins"]
    review = plugins.split('id="ankyr-review"', 1)[1].split(
        '<section class="detail"', 1
    )[0]

    assert (
        '<p class="detail-meta"><span class="tag tag-workflow">Workflow</span>'
        in review
    )
    assert '<span class="group-count">2</span>' in review
    assert '<span class="group-count">6</span>' in review


def test_grid_escapes_card_descriptions() -> None:
    plugin = bc.Plugin(
        slug="demo",
        display_name="Demo",
        description="Uses <script> & more. Second sentence.",
        shelf="Core",
        source_url="https://example.invalid/repo/tree/dev/plugins/demo",
        skills=(),
        rules=(),
        agents=(),
        hooks=(),
    )

    grid = bc._render_grid((plugin,))

    assert "Uses &lt;script&gt; &amp; more." in grid
    assert "<script" not in grid


def test_load_catalog_reads_fixture_tree(tmp_path: Path) -> None:
    root = _tree(tmp_path, hooks=True)

    catalog = bc.load_catalog(root)

    (plugin,) = catalog.plugins
    assert catalog.version == "9.9.9"
    assert plugin.display_name == "Demo Plugin"
    assert plugin.skills == (
        bc.Supply(
            "demo-skill",
            "Does a thing.",
            "https://github.com/example/repo/blob/dev/plugins/ankyr/skills/demo-skill/SKILL.md",
            skill_id="demo-skill",
        ),
    )
    assert plugin.rules == (bc.Supply("demo-rule", "Demo rule text"),)
    assert plugin.agents == ()
    assert plugin.hooks == (bc.Supply("stop", "gate"),)
    assert plugin.source_url == "https://github.com/example/repo/tree/dev/plugins/ankyr"


def test_empty_groups_are_omitted_from_page(tmp_path: Path) -> None:
    page = _page(bc.load_catalog(_tree(tmp_path)))

    assert 'data-kind="skills"' in page
    assert 'data-kind="rules"' in page
    assert 'data-kind="agents"' not in page
    assert 'data-kind="hooks"' not in page
    assert 'data-kind="scripts"' not in page


def test_page_escapes_descriptions(tmp_path: Path) -> None:
    root = _tree(tmp_path, skill_description="Uses <script> & more.")

    page = _page(bc.load_catalog(root))

    assert "Uses &lt;script&gt; &amp; more." in page
    assert 'class="supply-desc">Uses <script>' not in page


def test_missing_skill_description_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path, skill_description=None)

    with pytest.raises(bc.CatalogError, match="missing frontmatter description"):
        bc.load_catalog(root)


def test_plugin_without_shelf_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path, plugin="ankyr-unshelved")

    with pytest.raises(bc.CatalogError, match="no shelf"):
        bc.load_catalog(root)


def test_empty_marketplace_fails(tmp_path: Path) -> None:
    _write(tmp_path / "marketplace.yaml", "name: ankyr\npluginOrder: []\n")

    with pytest.raises(bc.CatalogError, match="no plugins listed"):
        bc.load_catalog(tmp_path)


def test_review_lists_each_hook_script_once() -> None:
    plugins = bc.render_fragments(bc.load_catalog(bc.REPO_ROOT))["plugins"]
    review = plugins.split('id="ankyr-review"', 1)[1].split(
        '<section class="detail"', 1
    )[0]
    scripts = review.split('data-kind="scripts"', 1)[1]

    assert scripts.count("review_loop_budget") == 1
    assert "subagentStart" in scripts
    assert scripts.count(">npm_dep_gate</code>") == 1
    assert "afterFileEdit, afterShellExecution, stop" in scripts


def test_shell_has_placeholders_search_and_dialog() -> None:
    template = (bc.REPO_ROOT / "catalog" / "index.html").read_text(encoding="utf-8")

    for name in bc.PLACEHOLDERS:
        assert template.count(f"<!-- catalog:{name} -->") == 1, name
    assert "<!-- catalog:index -->" not in template
    assert template.count("<h1>") == 1
    assert 'id="plugin-grid"' in template
    assert 'id="plugin-detail"' in template
    assert 'type="search"' in template
    form, dialog = template.split("<dialog", 1)
    assert 'name="use"' in form
    assert 'name="kind"' not in form
    assert 'name="kind"' in dialog
    for slot in (
        "panel-head",
        'id="panel-title"',
        'id="panel-source"',
        'aria-label="Close"',
    ):
        assert slot in dialog, slot
    assert 'src="logos/dark/ankyr.svg"' in template
    assert 'src="logos/light/ankyr.svg"' in template
    assert 'src="mark.svg"' not in template
    assert 'id="panel-logo"' in template
    assert 'id="add-marketplace"' in template
    assert 'id="install"' in template
    assert "Portable agent plugins." in template
    assert "<dialog" in template
    assert 'href="styles.css"' in template
    assert 'src="catalog.js"' in template


def test_fill_template_fails_on_missing_or_duplicate_placeholder() -> None:
    fragments = bc.render_fragments(bc.load_catalog(bc.REPO_ROOT))

    with pytest.raises(bc.CatalogError, match="expected exactly 1"):
        bc.fill_template(
            "<!-- catalog:version -->\n<!-- catalog:version -->", fragments
        )

    with pytest.raises(bc.CatalogError, match="expected exactly 1"):
        bc.fill_template("no placeholders", fragments)

    with pytest.raises(bc.CatalogError, match="no placeholder for fragment"):
        bc.fill_template(
            "<!-- catalog:version -->\n<!-- catalog:channels -->\n"
            "<!-- catalog:grid -->\n<!-- catalog:plugins -->\n"
            "<!-- catalog:marketplaces -->\n<!-- catalog:skillinstall -->",
            {**fragments, "bogus": "x"},
        )


def test_build_writes_index_and_copies_assets(tmp_path: Path) -> None:
    out = tmp_path / "site"

    bc.build(bc.REPO_ROOT, out)

    index = (out / "index.html").read_text(encoding="utf-8")
    assert index.startswith("<!doctype html>")
    assert "<!-- catalog:" not in index
    assert 'href="styles.css"' in index
    assert 'src="catalog.js"' in index
    for asset in bc.ASSET_FILES:
        expected = (bc.REPO_ROOT / "catalog" / asset).read_bytes()
        assert (out / asset).read_bytes() == expected, asset
    assert "prefers-color-scheme" in (out / "styles.css").read_text(encoding="utf-8")


def test_catalog_script_filters_shelves_and_window_groups() -> None:
    script = bc.REPO_ROOT / "tests" / "scripts" / "catalog_filters.test.mjs"
    completed = subprocess.run(
        ["node", script],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_source_ref_changes_source_url(tmp_path: Path) -> None:
    root = _tree(tmp_path)

    catalog = bc.load_catalog(root, "staging")

    (plugin,) = catalog.plugins
    assert plugin.source_url == (
        "https://github.com/example/repo/tree/staging/plugins/ankyr"
    )


def test_channels_fragment_links_with_depth_prefixes() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)

    production = bc.render_fragments(catalog, "production")["channels"]
    assert '<span aria-current="page">Production</span>' in production
    assert '<a href="staging/">Staging</a>' in production
    assert '<a href="dev/">Dev</a>' in production

    staging = bc.render_fragments(catalog, "staging")["channels"]
    assert '<span aria-current="page">Staging</span>' in staging
    assert '<a href="../">Production</a>' in staging
    assert '<a href="../dev/">Dev</a>' in staging
    assert 'href="./"' not in staging

    dev = bc.render_fragments(catalog, "dev")["channels"]
    assert '<span aria-current="page">Dev</span>' in dev
    assert '<a href="../staging/">Staging</a>' in dev


@pytest.mark.parametrize(
    ("channel", "ref"), [("production", "main"), ("staging", "staging"), ("dev", "dev")]
)
def test_marketplaces_offer_four_collapsed_methods(channel: str, ref: str) -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    fragment = bc.render_fragments(catalog, channel)["marketplaces"]
    choices, *providers = fragment.split('<div class="install-methods"')
    assert len(providers) == 4
    for provider, (name, target) in zip(
        providers,
        (
            ("Cursor", "cursor"),
            ("Claude Code", "claude"),
            ("Codex", "codex"),
            ("OpenCode", "opencode"),
        ),
        strict=True,
    ):
        hidden = "" if target == "cursor" else " hidden"
        checked = " checked" if target == "cursor" else ""
        assert provider.startswith(f' id="install-{target}-methods"{hidden}>')
        assert f'aria-controls="install-{target}-methods"{checked}>' in choices
        assert f"<span>{name}</span>" in choices
        assert (
            provider.count('<details class="install-method" name="install-method">')
            == 3
        )
        assert not re.search(r"<details[^>]*\bopen\b", provider)
        for method in ("plugin", "prompt", "cli"):
            assert f'data-copy="install-{target}-{method}"' in provider
        assert f"Set up Ankyr for {name}" in provider
        assert f"/tree/{ref}." in provider
        assert f"git clone --depth 1 --branch {ref}" in provider
        assert (
            f"install skill ankyr-react --target {target} --scope project" in provider
        )


@pytest.mark.parametrize(
    ("channel", "ref"), [("production", "main"), ("staging", "staging")]
)
def test_native_marketplace_commands_select_the_release_channel(
    channel: str, ref: str
) -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    fragment = bc.render_fragments(catalog, channel)["marketplaces"]
    assert f"claude plugin marketplace add GuyErreich/AI_Agents#{ref}" in fragment
    assert f"codex plugin marketplace add GuyErreich/AI_Agents --ref {ref}" in fragment
    assert fragment.count("build --prune") == 1
    if channel == "staging":
        assert "$PWD/ankyr-staging/plugins/ankyr" in fragment
    assert (
        f"&quot;$PWD/ankyr-{ref}/dist/opencode/ankyr&quot; .opencode/plugins/ankyr"
        in fragment
    )


def test_dev_native_marketplace_commands_build_local_outputs() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    fragment = bc.render_fragments(catalog, "dev")["marketplaces"]
    assert fragment.count("./ankyr-dev/ankyr build --prune") == 4
    assert "claude plugin marketplace add &quot;$PWD/ankyr-dev&quot;" in fragment
    assert "codex plugin marketplace add &quot;$PWD/ankyr-dev&quot;" in fragment
    assert "$PWD/ankyr-dev/plugins/ankyr" in fragment
    assert "&quot;$PWD/ankyr-dev/dist/opencode/ankyr&quot;" in fragment


def test_build_uses_root_for_data_and_template_for_assets(
    tmp_path: Path,
) -> None:
    root = _tree(tmp_path)

    bc.build(root, tmp_path / "site", source_ref="staging", channel="staging")

    index = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert "/tree/staging/plugins/ankyr" in index
    assert '<span aria-current="page">Staging</span>' in index
    assert (tmp_path / "site" / "styles.css").is_file()
    assert (tmp_path / "site" / "catalog.js").is_file()
    assert (tmp_path / "site" / "logos" / "dark" / "ankyr.svg").is_file()
    assert (tmp_path / "site" / "logos" / "light" / "ankyr.svg").is_file()


def test_unknown_channel_is_rejected() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)

    with pytest.raises(bc.CatalogError, match="unknown channel"):
        bc.render_fragments(catalog, "preview")


def test_bad_channel_flag_exits(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        bc.main(["--out", str(tmp_path / "site"), "--channel", "preview"])


def test_main_returns_one_and_prints_reason_on_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(bc, "REPO_ROOT", tmp_path)

    code = bc.main(["--out", str(tmp_path / "site")])

    assert code == 1
    assert "marketplace.yaml" in capsys.readouterr().err


def test_setup_reflects_artifacts_in_the_selected_channel(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    plugin = root / "plugins/ankyr"
    cursor_manifest = plugin / ".cursor-plugin/plugin.json"
    cursor_manifest.parent.mkdir(exist_ok=True)
    cursor_manifest.write_text("{}", encoding="utf-8")

    catalog = bc.load_catalog(root, "staging")
    details = bc.render_fragments(catalog)["plugins"]
    assert '<details class="plugin-setup">' in details
    assert '<details class="plugin-setup" open>' not in details
    assert '<summary class="setup-toggle"><span>Install this plugin</span>' in details
    assert "/blob/staging/README.md#install-in-cursor" in details
    assert 'class="setup-method" href="' in details
    assert '<span class="setup-method-name">Cursor</span>' in details
    assert '<span class="setup-method-arrow" aria-hidden="true">›</span>' in details
    assert "/blob/staging/plugins/ankyr/skills/demo-skill/SKILL.md" in details
    assert "#install-in-opencode" not in details

    package = root / "dist/opencode/ankyr/package.json"
    package.parent.mkdir(parents=True)
    package.write_text("{}", encoding="utf-8")

    details = bc.render_fragments(bc.load_catalog(root, "staging"))["plugins"]
    assert "/blob/staging/README.md#install-in-opencode" in details
    assert '<span class="setup-method-name">OpenCode</span>' in details
    assert "dist/opencode/ankyr" in details


def test_setup_shows_required_plugins_before_the_disclosure(tmp_path: Path) -> None:
    def details_for(root: Path, requires: tuple[str, ...]) -> str:
        _tree(root)
        _tree(root, plugin="ankyr-review", requires=requires)
        _write(
            root / "marketplace.yaml",
            "name: ankyr\npluginRoot: plugins\npluginOrder:\n- ankyr\n- ankyr-review\n",
        )
        manifest = root / "plugins/ankyr-review/.cursor-plugin/plugin.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text("{}", encoding="utf-8")
        return bc.render_fragments(bc.load_catalog(root))["plugins"]

    single = details_for(tmp_path / "single", ("ankyr",))
    assert (
        '<p class="setup-requires"><strong>Depends on <a href="#ankyr">ankyr</a>.</strong> '
        "Install it first.</p>" in single
    )
    assert single.index("setup-requires") < single.index(
        '<details class="plugin-setup">'
    )

    multiple = details_for(tmp_path / "multiple", ("ankyr", "ankyr-web"))
    assert (
        'Depends on <a href="#ankyr">ankyr</a>, ankyr-web.</strong> Install them first.'
        in multiple
    )

    none = details_for(tmp_path / "none", ())
    assert "setup-requires" not in none


def test_skill_install_offers_channel_specific_instructions_and_prompt() -> None:
    catalog = bc.load_catalog(bc.REPO_ROOT)
    for channel, ref in (
        ("production", "main"),
        ("staging", "staging"),
        ("dev", "dev"),
    ):
        fragments = bc.render_fragments(catalog, channel)
        options = fragments["skillinstall"]
        assert f"git clone --depth 1 --branch {ref}" in options
        assert "install skill {argument} --target {target} --scope project" in options
        assert f"/tree/{ref}." in options
        assert "Install only the {skill} skill for {agent}" in options
        assert 'data-copy="install-skill-command"' in options
        assert 'data-copy="install-skill-prompt"' in options
        assert (
            'data-install-skill="ankyr-ci-pr-review-loop" '
            'data-skill-argument="ankyr-ci-pr-review-loop" data-opencode-unavailable="true"'
            in fragments["plugins"]
        )


def test_plugin_install_uses_native_setup_for_selected_plugin_and_dependencies() -> (
    None
):
    catalog = bc.load_catalog(bc.REPO_ROOT)
    plugin = next(
        plugin for plugin in catalog.plugins if plugin.slug == "ankyr-designer"
    )
    plugin = bc.replace(
        plugin,
        setup=tuple(
            (name, f"https://example.invalid/{name}", "Setup")
            for name in ("Cursor", "Claude Code", "Codex", "OpenCode")
        ),
    )

    dev = bc._render_plugin_install(plugin, "dev")
    assert dev.count('name="plugin-install-provider"') == 4
    assert 'data-copy="install-plugin-ankyr-designer-codex-instructions"' in dev
    assert 'data-copy="install-plugin-ankyr-designer-opencode-prompt"' in dev
    assert "codex plugin add ankyr@ankyr\ncodex plugin add ankyr-web@ankyr\n" in dev
    assert "codex plugin add ankyr-designer@ankyr" in dev
    assert "Install the full ankyr-designer plugin for OpenCode" in dev
    assert "Install these required plugins first: ankyr, ankyr-web." in dev
    assert "Run ./ankyr build --prune" in dev

    production = bc._render_plugin_install(plugin, "production")
    assert "codex plugin marketplace add GuyErreich/AI_Agents --ref main" in production
    assert "/plugin marketplace add GuyErreich/AI_Agents#main" in production
    assert "Run ./ankyr build --prune" not in production
    assert bc._render_plugin_install(bc.replace(plugin, setup=()), "dev") == ""
