import asyncio
import os
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).parent.resolve()


async def call(session: ClientSession, name: str, args: dict) -> str:
    """Call one tool, print the result, and return its text."""
    result = await session.call_tool(name, args)
    text = result.content[0].text if result.content else ""
    status = "ERROR" if result.is_error else "ok"
    print(f"\n> {name}({args})\n  [{status}] {text}")
    return text


async def main() -> None:
    # Scratch folder, so the demo never touches your real .devtasks.json
    with tempfile.TemporaryDirectory() as scratch:
        params = StdioServerParameters(
            command="uv",
            args=["run", "--directory", str(HERE), "mcp", "run", str(HERE / "main.py")],
            env={**os.environ, "PROJECT_ROOT": scratch},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools = await session.list_tools()
                print("Tools on the server:")
                for tool in tools.tools:
                    first_line = (tool.description or "").strip().splitlines()[0]
                    print(f"  - {tool.name}: {first_line}")

                await call(
                    session,
                    "add_task",
                    {"title": "Write the report", "priority": "high"},
                )
                await call(
                    session, "add_task", {"title": "Buy milk", "priority": "low"}
                )
                await call(session, "list_tasks", {"status": "open"})
                await call(session, "complete_task", {"task_id": 1})
                await call(session, "list_tasks", {"status": "all"})
                await call(session, "scan_todos", {})
                # Deliberately bad call: the client must survive it
                await call(session, "add_task", {"title": "   ", "priority": "high"})


if __name__ == "__main__":
    asyncio.run(main())
