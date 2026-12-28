# Blender MCP (`ahujasid/mcp-for-blender`)

- **Official Repo:** https://github.com/ahujasid/mcp-for-blender (formerly `blender-mcp`)
- **Local Repo Path:** `tools/blender-mcp/repo/` (gitignored)
- **Python Environment:** `environments/blender-mcp/`
- **Blender Desktop App:** `/Applications/Blender.app`
- **Setup inside Blender:**
  1. Open Blender -> `Edit` -> `Preferences` -> `Add-ons` -> install `tools/blender-mcp/repo/addon.py`.
  2. Enable **Interface: Blender MCP**.
  3. Open the 3D Viewport sidebar (`N`), go to the **BlenderMCP** tab, and click **Connect to Claude / Start MCP Server**.
- **MCP Server Config (Claude / Antigravity / Cursor):**
  ```json
  {
    "mcpServers": {
      "blender": {
        "command": "uvx",
        "args": ["mcp-for-blender"]
      }
    }
  }
  ```
  Or using this toolkit's isolated venv:
  ```bash
  environments/blender-mcp/bin/mcp-for-blender
  ```
