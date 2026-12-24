"""Exercise the deployed transport using the official MCP client."""

import asyncio
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def check(base):
    async with httpx.AsyncClient(base_url=base, timeout=30) as http:
        assert (await http.post("/mcp")).status_code == 401
        token = (
            await http.post(
                "/api/eval/token", json={"diet": "veg", "allergens": ["peanut"]}
            )
        ).json()["token"]
        http.headers["Authorization"] = "Bearer " + token
        async with streamable_http_client(base + "/mcp", http_client=http) as (
            read,
            write,
            _,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert len(tools) == 8 and all(
                    t.inputSchema and t.outputSchema for t in tools
                )

                async def run(name, error=False, **inputs):
                    result = await session.call_tool(name, inputs)
                    assert result.isError == error, result.content[0].text
                    return result.structuredContent

                assert (await run("search_restaurants", query="dosa"))["matches"]
                rainy = (await run("search_restaurants", meal_style="rainy"))["matches"]
                assert rainy and all(
                    item["veg_type"] == "veg" and "peanut" not in item["allergens"]
                    for item in rainy
                )
                assert (await run("get_menu", restaurant_id="R001"))["dishes"]
                for did in ["D0002", "D0010", "D0301"]:
                    await run("add_to_cart", True, dish_id=did)
                await run("add_to_cart", dish_id="D0001")
                assert (await run("view_cart"))["total"] == 343
                await run("place_order", True, confirmation_id="wrong")
                preview = await run("preview_order")
                order = await run(
                    "place_order", confirmation_id=preview["confirmation_id"]
                )
                assert (await run("track_order", order_id=order["order_id"]))[
                    "status"
                ] == "PLACED"
                assert (await run("cancel_order", order_id=order["order_id"]))[
                    "status"
                ] == "CANCELLED"
                print("All eight MCP tools, schemas, auth and rejection cases passed.")


if __name__ == "__main__":
    asyncio.run(
        check(sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8090")
    )
