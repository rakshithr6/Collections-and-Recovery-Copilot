# MCP Python SDK & `langchain-mcp-adapters`

> Reference for `mcp` (stdio transport) and `langchain-mcp-adapters`.

## 1. MCP Server (`mcp_server/server.py`)
Requirements: `>= 2 tools + 1 resource` over `stdio`.

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CollectionsMCPServer")

@mcp.tool()
def get_account_summary(account_id: str) -> dict:
    """Return masked account summary for a given account_id."""
    ...

@mcp.tool()
def get_payment_history(account_id: str) -> list[dict]:
    """Return recent masked payment history for a given account_id."""
    ...

@mcp.tool()
def check_contact_eligibility(account_id: str) -> dict:
    """Check contact frequency, quiet hours, and do-not-call status."""
    ...

@mcp.resource("policy://thresholds")
def get_policy_thresholds() -> str:
    """Return approval thresholds and contact frequency limits as JSON."""
    ...

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

---

## 2. Consuming via `langchain-mcp-adapters` (`src/tools/mcp_client.py`)
Note: `langchain-mcp-adapters` APIs have evolved across 0.x versions (some versions use `async with MultiServerMCPClient(...) as client:`, newer 0.1+ versions use `client = MultiServerMCPClient(...); tools = await client.get_tools()`). **Verify the installed signature after `pip install`!**

```python
import sys
from langchain_mcp_adapters.client import MultiServerMCPClient

SERVERS_CONFIG = {
    "collections": {
        "command": sys.executable,
        "args": ["-m", "mcp_server.server"],
        "transport": "stdio",
    }
}

# Pattern (verify against installed langchain-mcp-adapters version):
client = MultiServerMCPClient(SERVERS_CONFIG)
tools = await client.get_tools()
```

### Evidence Requirement (`logs/mcp_transcript.jsonl`)
Wrap each loaded MCP tool (or intercept `ainvoke`) so every call logs:
```json
{"timestamp": "...", "tool_name": "get_account_summary", "args": {"account_id": "ACC-0001"}, "response": {...masked...}, "status": "ok"}
```
Tool names must match `logs/tool_calls.jsonl` and `mcp_server/server.py`.
