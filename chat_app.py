"""Web chat for the Project Assistant. Claude picks one tool, resource or prompt, we use it, the reply is its text.

Run:  ./bridge/start-bridge.sh   (another terminal, keep it running)
      uv run python chat_app.py      then open http://127.0.0.1:8000
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from mcp import ClientSession
from mcp.client.stdio import stdio_client
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from assistant_core import ClientError, load_menu, pick, server_params, use_pick

HERE = Path(__file__).parent.resolve()
HOST = "127.0.0.1"  # never 0.0.0.0: this app can change your tasks and has no login
PORT = int(os.environ.get("CHAT_PORT", "8000"))


@asynccontextmanager
async def lifespan(app: Starlette):
    """Start the MCP server once when the web app starts, and keep the session open until it stops."""
    async with stdio_client(server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            app.state.session = session
            app.state.menu = await load_menu(session)
            yield


async def index(request: Request) -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


async def chat(request: Request) -> JSONResponse:
    try:
        data = await request.json()
    except ValueError:
        return JSONResponse({"error": "Request body must be JSON."}, status_code=400)
    message = str(data.get("message", "")).strip() if isinstance(data, dict) else ""
    if not message:
        return JSONResponse({"error": "Message cannot be empty."}, status_code=400)

    state = request.app.state
    try:
        answer = await pick(state.menu, message)  # 1. Claude picks, through the bridge
        if answer["kind"] == "none":  # nothing fits: show Claude's explanation
            return JSONResponse({"reply": answer["reason"], "used": None})
        text, used = await use_pick(state.session, answer)  # 2. use it on the MCP server
    except ClientError as e:
        return JSONResponse({"error": str(e)}, status_code=502)
    return JSONResponse({"reply": text or "(empty result)", "used": used})


app = Starlette(
    routes=[Route("/", index), Route("/chat", chat, methods=["POST"])],
    lifespan=lifespan,
)

if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
