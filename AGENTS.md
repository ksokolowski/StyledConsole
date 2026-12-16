# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository. This is the single source of truth — the repo intentionally keeps no tool-specific instruction files (no `CLAUDE.md`, no `.github/copilot-instructions.md`). Ecosystem overview: `../AGENTS.md`.

## What This Is

StyledConsole is a Python terminal-styling library (Python ≥3.10, Apache-2.0) that wraps **Rich** as a rendering backend. It offers three interfaces to the same rendering pipeline: an imperative Python API (`Console`), a declarative JSON/YAML/dict layer, and Jinja2 templates. Dependency management is **uv only** (no pip); build backend is hatchling; source lives in `src/styledconsole/`. The visual gallery lives in the sibling `StyledConsole-Examples` repo (editable path dependency — library changes are live there without reinstalling).

## Commands

Use Make targets rather than raw tools (CONTRIBUTING's "One Command" rule):

```bash
make setup          # uv sync --all-extras
make test           # unit tests only (tests/unit)
make coverage       # unit tests + coverage report
make qa             # lint + format-check + coverage (full gate)
make qa-quick       # lint + test
make lint-fix       # ruff check --fix
make format         # ruff format
make type-check     # mypy src/styledconsole
make hooks          # pre-commit on staged files (run before committing)
make demo           # run examples/quick_start.py
make examples-auto  # run all examples non-interactively
make readme         # regenerate README.md + docs/GALLERY.md — badges are computed
                    # dynamically (version, test count, coverage); don't hand-edit
                    # generated sections
```

Single test (coverage is NOT in pytest `addopts` — it lives in the `make coverage` target and CI):

```bash
uv run pytest tests/unit/test_console.py -k test_name
```

Snapshot tests use pytest-snapshot; refresh with `uv run pytest ... --snapshot-update`.

## Architecture

Two API generations coexist and converge on Rich:

- **Imperative path (v0.9 facade):** `console.py` `Console` is a facade delegating to managers — `core/terminal_manager.py` (capability detection), `core/rendering_engine.py` (draws frames/banners/text via Rich Panel/Text), `core/export_manager.py` (HTML/text/image export, needs `Console(record=True)`).
- **Object pipeline (v0.10):** immutable model objects (`model/objects.py`: `Frame`, `Text`, `Table`, `Layout`, `Group`, …) are produced by fluent builders (`builders/`) or the declarative layer (`declarative/`: shorthand normalization → `create_object()`; templates; optional Jinja2), then rendered by `rendering/` (`TerminalRenderer`, `HTMLRenderer` — type-dispatch in `rendering/base.py`), with `RenderContext` carrying width/color/emoji/theme. `Console.render_object/render_dict/render_template/render_file` bridge the two worlds. `schemas/styledconsole.schema.json` validates declarative configs.

Cross-cutting pieces:

- **`policy.py`** — frozen `RenderPolicy` (unicode/color/emoji/render_target); `from_env()` honors `NO_COLOR`, `FORCE_COLOR`, `TERM=dumb`, CI detection. Rendering must stay policy-aware.
- **Render-target ContextVar** — `utils/text.py` holds a `ContextVar` ("terminal"/"image"/"html") that `visual_width()` reads, because emoji cell widths differ per target. Every public `Console` draw method wraps itself in `_render_target_scope()` (set/reset per call, not per instance). Touch width logic with care.
- **`effects/`** — `EffectSpec` (frozen, serializable) resolved at render time into composable strategies (position × color × target) by `effects/resolver.py`; named presets live in the `EFFECTS` registry.
- **`core/theme.py`** — `Theme`/`THEMES` registry (built on generic `core/registry.py`); new themes go here.
- **`utils/rich_compat.py`** — `patched_cell_len()` context manager: Rich's `cell_len()` returns 1 for VS16 emoji (☁️, ✅) that modern terminals render at width 2, so it temporarily patches `cell_len` in every Rich module that caches it, using `visual_width()`. No-op on non-modern terminals. Intended to be upstreamable to Rich.
- **Emoji/icons** — `icons.py` (`IconProvider`, ASCII fallback) is the preferred facade for terminal symbols; emoji-safe width lives in `utils/text.py`.
- **`data/`** — color/palette data stays human-readable JSON/dicts \<100 KB (readability over optimization; a compression experiment was deliberately reverted).
- Optional extras are lazily imported with friendly errors: Pillow (`export/` images), PyYAML, Jinja2.

## Hard Rules

- **Rich is infrastructure, not interface**: never access `console._rich_console`, never import Rich `Panel`/`Text`/`Group` in examples or user-facing code — use the `Console` API.
- Never pass tuples to `border_color` (raises TypeError). Use `effect=EffectSpec.gradient(...)` — the `border_gradient_start`/`end` and `start_color`/`end_color` args are deprecated on `frame()`/`banner()` (still work until removal; `frame_group()` still uses `border_gradient_start`/`end` as its current API).
- Never pipe command output through `head`/`tail`/`grep` when running tests/examples (hides errors), and never edit files via `sed`/`awk`/`perl -i` (has corrupted files in this repo).
- **No AI attribution anywhere**: no `Co-Authored-By: <AI-tool>` trailers, no "Generated with …" footers in commits, code, or PRs. Never add license/ownership statements or LICENSE files — ⚠️ such additions can affect the project's legal status (Apache-2.0 is already configured in `pyproject.toml`).
- **Conventional Commits** strictly enforced (`feat:`/`fix:`/`docs:`/`refactor:`/`test:`/`chore:` with optional scope) — versioning and changelog automation depend on it.
- **uv only**: use `uv sync`, `uv run`, `uv pip` — never bare `pip install`.

## Conventions & Quality Gates

- Ruff line length 100; pre-commit includes a radon complexity gate (`scripts/complexity_check.py` blocks CC worse than C or MI < 40).
- Package ships `py.typed`; keep public APIs typed. `__all__` stays alphabetically sorted (RUF022).
- New visual features need a demo script under `examples/` and a docs update; architecture docs live in `docs/DEVELOPER_GUIDE.md`.
- Deprecations use module-level `__getattr__` aliases (e.g., `rendering.Renderer` → `ObjectRenderer`, removal targeted v0.12).
- Run pre-commit (`make hooks`) before suggesting a commit; the full test suite must pass (`make test`).
- Current scale: 1500+ unit tests, ~80% coverage (`make coverage` for exact numbers; README badges are generated by `make readme`).

## Workflows

### Adding a feature

1. Write tests first in `tests/unit/`
1. Implement in the appropriate module
1. Add a demo script under `examples/` (and/or the Examples gallery) + docs update
1. Verify: `make qa`

### Fixing a bug

1. Write a failing test
1. Fix the bug
1. Verify: `uv run pytest tests/unit/test_<module>.py -v`, then the full `make test`

## Gotchas

- **Emoji width**: always `visual_width()` (`utils/text.py`), never `len()`; widths differ per render target (ContextVar).
- **Symbols**: use the `icons` facade for terminal symbols (ASCII fallback in CI/dumb terminals); the `EMOJI` registry provides raw emoji constants when needed.
- **Environment**: `RenderPolicy.from_env()` honors `NO_COLOR`, `FORCE_COLOR`, `TERM=dumb`, and CI vars — rendering must stay policy-aware.
- **Colors**: CSS4 names (`"dodgerblue"`) or hex (`"#1E90FF"`); never tuples.
- **Border styles**: `solid`, `rounded`, `double`, `heavy`, `thick`, `ascii`, `minimal`, `dashed`.
- **Folder name**: it's `docs/`, not `doc/`.
