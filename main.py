import os
import json
import asyncio
from pathlib import Path
from mcp.server import MCPServer
from datetime import datetime
from typing import Literal
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer('ProjectAssistant')
tasks_lock = asyncio.Lock()

def get_project_root() -> Path:
    """Return the project folder the server works on.

    Uses the PROJECT_ROOT environment variable if it is set, otherwise the
    folder that contains this file. Never uses the current working directory,
    because Claude may launch the server from another folder.
    """
    env_root = os.environ.get("PROJECT_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent

def get_tasks_file() -> Path:
    """Return the path to the tasks file (.devtasks.json in the project root).

    Only builds the path. It does not create or open the file.
    """
    return get_project_root() / ".devtasks.json"

def load_tasks() -> list[dict]:
    """Read all tasks from the tasks file.

    Returns an empty list if the file does not exist.
    Raises ValueError if the file is corrupt, is not a list, or cannot be read.
    Never modifies or overwrites the file.
    """
    path = get_tasks_file()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(
            f"Tasks file is corrupt: {path}. Fix the JSON or delete the file."
        ) from e
    except OSError as e:
        raise ValueError(f"Cannot read tasks file: {path} ({e.strerror}).") from e
    if not isinstance(data, list):
        raise ValueError(
            f"Tasks file must contain a list: {path}. Fix the file or delete it."
        )
    return data

def save_tasks(tasks: list[dict]) -> None:
    """Write all tasks to the tasks file atomically.

    Writes a temp file in the same folder, then swaps it into place with
    os.replace, so a crash never leaves a half-written tasks file.
    Raises OSError if the file cannot be written.
    """
    path = get_tasks_file()
    temp_path = path.with_suffix(".tmp")
    try:
        temp_path.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
        os.replace(temp_path, path)
    except OSError as e:
        raise OSError(f"Cannot write tasks file: {path} ({e.strerror}).") from e
    finally:
        temp_path.unlink(missing_ok=True)

def next_id(tasks: list[dict]) -> int:
    """Return the next free task id (highest existing id + 1, or 1 if there are none).

    Ids are never reused, even if a task in the middle is removed.
    """
    return max((t["id"] for t in tasks), default=0) + 1

@mcp.tool()
async def add_task(
    title: str, priority: Literal["low", "medium", "high"] = "medium"
) -> str:
    """Add a new task to the project's task list.

    Args:
        title: What needs to be done. Leading and trailing spaces are removed.
            Must be 1 to 200 characters long.
        priority: One of "low", "medium" or "high". Defaults to "medium".

    Returns a confirmation with the new task id. Use list_tasks to see all tasks.
    """
    title = title.strip()
    if not title:
        raise ToolError("Task title cannot be empty.")
    if len(title) > 200:
        raise ToolError(
            f"Title is too long ({len(title)} characters). The limit is 200."
            )
    
    try:
        async with tasks_lock:
            tasks = load_tasks()
            task = {
                "id": next_id(tasks),
                "title": title,
                "priority": priority,
                "status": "open",
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            tasks.append(task)
            save_tasks(tasks)
    except (ValueError, OSError) as e:
        raise ToolError(str(e)) from e

    return f"Added task #{task['id']} [{priority}]: {title}"

@mcp.tool()
async def list_tasks(status: Literal["open", "done", "all"] = "open") -> str:
    """List the tasks in the project's task list.

    Args:
        status: Which tasks to show. One of "open", "done" or "all".
            Defaults to "open".

    Returns one line per task, for example: #2 [high] [open] Fix login bug
    (id, priority, status, title). If there are no matching tasks, returns a
    short message saying so.
    """
    try:
        async with tasks_lock:
            tasks = load_tasks()
    except ValueError as e:
        raise ToolError(str(e)) from e

    if status != "all":
        tasks = [t for t in tasks if t["status"] == status]

    if not tasks:
        return "No tasks yet." if status == "all" else f"No {status} tasks yet."

    return "\n".join(
        f"#{t['id']} [{t['priority']}] [{t['status']}] {t['title']}" for t in tasks
    )

@mcp.tool()
async def complete_task(task_id: int) -> str:
    """Mark a task as done.

    Args:
        task_id: The id of the task, as shown by list_tasks (for example 3).

    Returns a confirmation. If the task is already done, says so and changes
    nothing. If the id does not exist, returns an error; use list_tasks to see
    valid ids.
    """
    try:
        async with tasks_lock:
            tasks = load_tasks()
            task = next((t for t in tasks if t["id"] == task_id), None)

            if task is None:
                raise ToolError(
                    f"Task {task_id} not found. Use list_tasks to see valid ids."
                )
            if task["status"] == "done":
                return f"Task #{task_id} is already done."
            
            task["status"] = "done"
            task["completed_at"] = datetime.now().isoformat(timespec="seconds")
            save_tasks(tasks)
    except (ValueError, OSError) as e:
        raise ToolError(str(e)) from e
    
    return f"Completed task #{task_id}: {task['title']}"