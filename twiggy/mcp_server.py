"""Register the same typed operations for MCP, the web agent and REST."""

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import commerce as c

mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    stateless_http=True,
    json_response=True,
    instructions="Respect the profile. Show previews; wait for explicit user consent before each place_order.",
)
for operation in c.TOOLS:
    read = operation in (c.view_cart, c.search_restaurants, c.get_menu, c.track_order)
    mcp.add_tool(
        operation,
        annotations=ToolAnnotations(
            readOnlyHint=read,
            destructiveHint=not read,
            idempotentHint=read,
            openWorldHint=False,
        ),
    )
remote = mcp.streamable_http_app()


async def invoke(tool, **params):
    try:
        _, structured = await mcp.call_tool(tool, params)
        return structured
    except ToolError as exc:
        raise ValueError(str(exc).split(": ", 1)[-1]) from exc
