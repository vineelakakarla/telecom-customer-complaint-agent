"""Small stdio MCP client used by the LangGraph investigation node."""
import asyncio, json, os, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER=Path(__file__).resolve().parents[2]/'mcp_server.py'
async def _call(name,arguments):
    params=StdioServerParameters(command=sys.executable,args=[str(SERVER)],env=os.environ.copy())
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            result=await session.call_tool(name,arguments)
            text=''.join(getattr(part,'text','') for part in result.content)
            return json.loads(text) if text else None

def call_mcp_tool(name:str,**arguments):
    """Call one local MCP tool; callers may catch errors and use a local fallback."""
    return asyncio.run(_call(name,arguments))
