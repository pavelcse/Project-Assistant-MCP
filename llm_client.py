"""LLM client: lets Claude choose and use a tool, resource or prompt of the Project Assistant server.

Usage:
    ./bridge/start-bridge.sh                     # in another terminal, keep it running
    uv run python llm_client.py "add a high priority task: fix the login bug"
    uv run python llm_client.py --yes "complete task 1"    # skip the confirmation question
"""

import argparse
import asyncio
import json

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from assistant_core import ClientError, load_menu, pick, server_params, use_pick

READ_ONLY_TOOLS = {"list_tasks", "scan_todos"}  # other tools change data, so we ask first


def confirmed(name: str, arguments: dict) -> bool:
    answer = input(f"Run {name}({json.dumps(arguments)})? [y/N] ")
    return answer.strip().lower() in ("y", "yes")


async def run(request: str, auto_yes: bool) -> None:
    async with stdio_client(server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            menu = await load_menu(session)

            print("Asking Claude through the bridge...")
            answer = await pick(menu, request)
            print(f"Claude says: {answer['reason']}")
            if answer["kind"] == "none":
                print("Nothing was used.")
                return

            name, arguments = answer["name"], answer["arguments"]
            if answer["kind"] == "tool" and name not in READ_ONLY_TOOLS and not auto_yes:
                if not await asyncio.to_thread(confirmed, name, arguments):
                    print("Cancelled. Nothing was changed.")
                    return

            text, used = await use_pick(session, answer)
            print(f"\n> {used}\n{text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Let Claude pick and use a Project Assistant tool, resource or prompt.")
    parser.add_argument("request", help='what you want, in plain words, e.g. "show my open tasks"')
    parser.add_argument("--yes", action="store_true", help="do not ask before tools that change data")
    args = parser.parse_args()
    try:
        asyncio.run(run(args.request, args.yes))
    except* ClientError as group:  # errors raised inside the MCP session arrive wrapped in a group
        error = group
        while isinstance(error, BaseExceptionGroup):  # groups can be nested, so go down to the real error
            error = error.exceptions[0]
        raise SystemExit(f"Error: {error}") from None


if __name__ == "__main__":
    main()
