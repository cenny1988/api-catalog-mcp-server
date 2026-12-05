"""Smoke test end-to-end: avvia il server via stdio e chiama i tool come farebbe un agent."""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "apigw_catalog_mcp.server"])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = await s.list_tools()
        print("TOOLS:", [t.name for t in tools.tools])
        calls = [
            ("list_domains", {}),
            ("search_apis", {"query": "spaces create"}),
            ("get_api_authorization", {"domain": "spaces", "method": "POST", "path": "/spaces"}),
            ("get_api_details", {"domain": "spaces", "method": "get", "path": "/spaces/{id}"}),
            ("find_apis_by_role", {"role": "hr-manager"}),
            ("list_roles", {}),
            ("governance_report", {}),
        ]
        for name, args in calls:
            res = await s.call_tool(name, args)
            text = res.content[0].text if res.content else ""
            print(f"\n=== {name} {args} error={res.isError}")
            out = res.structuredContent if res.structuredContent else text
            print(json.dumps(out, indent=1, ensure_ascii=False)[:1500])


asyncio.run(main())
