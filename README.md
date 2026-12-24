<div align="center">

# Excalidraw MCP Server
<!-- mcp-name: io.github.Dharshan2208/excalimcp -->

**Headless Model Context Protocol (MCP) server for creating, inspecting, repairing, and exporting native Excalidraw Schema v2 diagrams.**

[![License: MIT](https://img.shields.io/github/license/Dharshan2208/excalimcp?style=for-the-badge)](https://github.com/Dharshan2208/excalimcp/blob/main/LICENSE)
[![PyPI Version](https://img.shields.io/pypi/v/excalimcp?style=for-the-badge)](https://pypi.org/project/excalimcp/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![CI Status](https://img.shields.io/github/actions/workflow/status/Dharshan2208/excalimcp/ci.yml?style=for-the-badge)](https://github.com/Dharshan2208/excalimcp/actions)
[![GitHub Stars](https://img.shields.io/github/stars/Dharshan2208/excalimcp?style=for-the-badge)](https://github.com/Dharshan2208/excalimcp/stargazers)
[![Dharshan2208/excalimcp MCP server](https://glama.ai/mcp/servers/Dharshan2208/excalimcp/badges/score.svg)](https://glama.ai/mcp/servers/Dharshan2208/excalimcp)

</div>

---

**Excalidraw MCP** (`excalimcp`) operates on in-memory scene graphs in pure Python with FreeType font metrics and orthogonal routing solvers—no browser runtime or Node.js dependency required. It speaks MCP over `stdio` (default) or `streamable-http`, serializes valid Excalidraw Schema v2 `.excalidraw` JSON, and bundles **5 agent skills** for architecture and flowchart workflows.

![Excalidraw MCP System Architecture](https://raw.githubusercontent.com/Dharshan2208/excalimcp/main/docs/architecture.png)
*Generated with Excalidraw MCP. Editable source: [docs/architecture.excalidraw](https://raw.githubusercontent.com/Dharshan2208/excalimcp/main/docs/architecture.excalidraw).*

---

## Key Features

- **Headless Scene Engine**: Pure Python in-memory scene graph with transactional mutations and undo history.
- **Native Schema v2**: Outputs editable `.excalidraw` JSON compatible with [excalidraw.com](https://excalidraw.com) and Obsidian Excalidraw (`.excalidraw.md`).
- **Routing & Typography**: Obstacle-aware Manhattan routing, parallel edge lanes, cardinal docking, and FreeType/Pillow label sizing.
- **Automated Layout Repair (`auto_fix_layout`)**: 5-phase repair for text clipping, overlaps, frame escapes, connector routing, and spacing with rollback on regression.
- **Atomic Batch Authoring (`batch_mutate`)**: Up to 500 operations in one call with `client_id` / `client:<id>` references.
- **Rendering & Sharing**: Headless PNG/SVG exports (`export_diagram`), inline vision previews (`preview`), and 128-bit AES-GCM encrypted `excalidraw.com` share URLs.
- **Optional Full Profile (`EXCALIDRAW_TOOLSET=full`)**: Adds Mermaid/architecture/Sugiyama diagram generation, lock/group/duplicate controls, viewport framing, and a live browser WebSocket canvas.
- **Bundled Agent Skills**: Packages **5 agent skills** with reference guides and `skills/scripts/validate_scene.py`, exposed via MCP resources/prompts and installable locally.

---

## Quick Start & Installation

| Method | Command | Notes |
|---|---|---|
| **`uvx`** *(recommended)* | `uvx excalimcp` | Zero-install execution via [`uv`](https://docs.astral.sh/uv/). |
| **`pip`** | `pip install excalimcp && python -m excalidraw_mcp` | Standard Python 3.12+ install (`excalimcp` / `excalidraw-mcp` scripts). |
| **Docker** | `docker run -i --rm excalimcp` | Containerized `stdio` run using the repo [Dockerfile](https://github.com/Dharshan2208/excalimcp/blob/main/Dockerfile). |
| **Source** | `uv sync --locked && uv run excalimcp` | Local checkout for development. |

---

## Client Configuration

### Claude Desktop & Cursor

Add to `claude_desktop_config.json` or `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "excalidraw": {
      "command": "uvx",
      "args": ["excalimcp"]
    }
  }
}
```

### Claude Code CLI

```bash
claude mcp add excalidraw uvx excalimcp
# Or enable the full 18-tool profile:
claude mcp add excalidraw -e EXCALIDRAW_TOOLSET=full uvx excalimcp
```

### Zed (`~/.config/zed/settings.json`)

```json
{
  "context_servers": {
    "excalidraw": {
      "command": {
        "path": "uvx",
        "args": ["excalimcp"]
      }
    }
  }
}
```

For OpenCode, Windsurf, Codex CLI, and Antigravity/Gemini CLI snippets, run `excalimcp print-config <client>` or see [docs/operations.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/operations.md#extended-client-configurations).

### Remote / Streamable HTTP

```bash
# Local loopback daemon (default: 127.0.0.1:8000/mcp)
excalimcp --transport streamable-http --port 8000

# Container / remote daemon (requires auth & allowed origins in shared networks)
docker build -t excalimcp .
docker run --rm -p 8000:8000 \
  -e EXCALIDRAW_HTTP_TOKEN="change-me" \
  -e EXCALIDRAW_ALLOW_REMOTE=1 \
  excalimcp --transport streamable-http --host 0.0.0.0 --port 8000
```

Streamable HTTP isolates scenes per `Mcp-Session-Id` and exposes `GET /health` for container probes.

---

## Toolset Profiles

Select the exposed tool profile with `EXCALIDRAW_TOOLSET`:

| Profile | Tools | Included Capabilities |
|---|---:|---|
| **`core`** *(default)* | **14** | Primitives, element updates, deletion/undo/clear, atomic batches, inspection, layout repair, inline previews, persistence/sharing, and PNG/SVG disk export. |
| **`full`** | **18** | Everything in `core`, plus diagram generators (`generate_diagram`), lock/group/duplicate (`manage_element_state`), viewport framing (`set_viewport`), and live browser sync (`live_server`). |

See [docs/tools.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/tools.md) for the complete reference of all tools, safety annotations, parameter schemas, MCP resources, and task prompts.

---

## Usage Examples

### Atomic Build, Auto-Repair & Export

```python
batch_mutate(operations=[
    {"action": "add_frame", "client_id": "tier", "name": "Application Tier", "x": 80, "y": 80, "w": 640, "h": 240},
    {"action": "add_rectangle", "client_id": "gw", "x": 120, "y": 140, "w": 180, "h": 90, "label": "API Gateway", "frame_id": "tier", "backgroundColor": "#e7f5ff"},
    {"action": "add_rectangle", "client_id": "auth", "x": 460, "y": 140, "w": 180, "h": 90, "label": "Auth Service", "frame_id": "tier", "backgroundColor": "#fff3bf"},
    {"action": "connect", "source_id": "gw", "target_id": "auth", "label": "verify_token()", "elbowed": True},
    {"action": "auto_fix_layout"},
])
preview(max_dimension=1568, format="png")
scene_storage(action="save", name="architecture", overwrite=True)
export_diagram(name="architecture", format="png", overwrite=True)
export_diagram(name="architecture", format="svg", overwrite=True)
scene_storage(action="share_url")  # 128-bit AES-GCM encrypted excalidraw.com link
```

More workflows (step-by-step primitives, flowcharts, Mermaid, Sugiyama graphs): [docs/tools.md#6-end-to-end-workflows](https://github.com/Dharshan2208/excalimcp/blob/main/docs/tools.md#6-end-to-end-workflows).

---

## Agent Skills & CLI

Install the **5 agent skills** or inspect your local environment:

```bash
# Install bundled skills into your coding agent
npx skills add Dharshan2208/excalimcp
excalimcp install-skills --claude | --cursor | --windsurf | --codex | --opencode | --agents | --agy | --target <path>

# Diagnostics, client config snippets & interactive protocol debugging
excalimcp doctor [--json]
excalimcp print-config claude-desktop | claude | cursor | zed | windsurf | opencode | codex | antigravity [--full]
npx @modelcontextprotocol/inspector uvx excalimcp
```

See [docs/skills.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/skills.md) for skill details, MCP skill URIs, and the `validate_scene.py` validator.

---

## Configuration & Security

- **Configuration**: Control profile, transport, storage confinement, and limits with `EXCALIDRAW_TOOLSET`, `EXCALIDRAW_TRANSPORT`, `EXCALIDRAW_HOST`/`PORT`/`HTTP_PATH`, `EXCALIDRAW_SCENE_DIR`, `EXCALIDRAW_EXPORT_DIR`, and `EXCALIDRAW_MAX_ELEMENTS`. Full list: [docs/operations.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/operations.md).
- **Filesystem Confinement**: `scene_storage` writes atomically (`0700` dir / `0600` file, symlink rejection) under `EXCALIDRAW_SCENE_DIR`; `export_diagram` writes only to `EXCALIDRAW_EXPORT_DIR`, `EXCALIDRAW_SCENE_DIR`, cwd, or the system temp directory.
- **Network & Sharing Guards**: Streamable HTTP enables `HostOriginGuardMiddleware`, supports `EXCALIDRAW_HTTP_TOKEN`, and isolates scenes per `Mcp-Session-Id`. `live_server` binds loopback-only unless `EXCALIDRAW_ALLOW_REMOTE=1` and supports `EXCALIDRAW_LIVE_TOKEN`. `share_url` encrypts payloads client-side with 128-bit AES-GCM (key in `#json=` fragment only). Details: [docs/security.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/security.md).

---

## Documentation

| Guide | Contents |
|---|---|
| [docs/ARCHITECTURE.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/ARCHITECTURE.md) | Subsystems, 5-phase `auto_fix_layout` pipeline, routing, and font metrics. |
| [docs/tools.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/tools.md) | Full tool schemas, annotations, resources, prompts, and end-to-end workflows. |
| [docs/operations.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/operations.md) | All environment variables, storage semantics, extended client configs, and troubleshooting. |
| [docs/security.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/security.md) | Write confinement, Streamable HTTP & live-server guards, and AES-GCM sharing. |
| [docs/skills.md](https://github.com/Dharshan2208/excalimcp/blob/main/docs/skills.md) | 5 bundled agent skills, MCP URI templates, validator script, and installer flags. |
| [CHANGELOG.md](https://github.com/Dharshan2208/excalimcp/blob/main/CHANGELOG.md) | Release history and migration notes. |
| [CONTRIBUTING.md](https://github.com/Dharshan2208/excalimcp/blob/main/CONTRIBUTING.md) | Contributor setup and PR guidelines. |
| [SECURITY.md](https://github.com/Dharshan2208/excalimcp/blob/main/SECURITY.md) | Vulnerability reporting policy. |

---

## Development

```bash
git clone https://github.com/Dharshan2208/excalimcp.git && cd excalimcp
uv sync --locked
uv run --locked pytest tests/
uvx ruff check excalidraw_mcp tests
uv run --with mypy mypy excalidraw_mcp
```

Licensed under the [MIT License](https://github.com/Dharshan2208/excalimcp/blob/main/LICENSE).
