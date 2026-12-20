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


async def show_resource(session: ClientSession, uri: str) -> None:
    """Read one resource and print it. A bad uri raises, so we catch it."""
    print(f"\n> read {uri}")
    try:
        result = await session.read_resource(uri)
        print(f"  {result.contents[0].text}")
    except Exception as e:
        print(f"  [ERROR] {e}")


async def demo_resources(session: ClientSession) -> None:
    resources = await session.list_resources()
    print("\nResources:")
    for resource in resources.resources:
        print(f"  - {resource.uri}")

    templates = await session.list_resource_templates()
    print("Resource templates:")
    for template in templates.resource_templates:
        print(f"  - {template.uri_template}")

    await show_resource(session, "task://1")
    await show_resource(session, "task://2")
    await show_resource(session, "project://overview")
    # Deliberately bad read: the client must survive it
    await show_resource(session, "task://99")


async def demo_prompts(session: ClientSession) -> None:
    prompts = await session.list_prompts()
    print("\nPrompts:")
    for prompt in prompts.prompts:
        print(f"  - {prompt.name}")

    result = await session.get_prompt("plan_my_day")
    print("\n> plan_my_day")
    for message in result.messages:
        print(f"  [{message.role}] {message.content.text}")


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
                await demo_resources(session)
                await demo_prompts(session)


if __name__ == "__main__":
    asyncio.run(main())
