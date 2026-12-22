import os
import json
import asyncio
import re
from pathlib import Path
from mcp.server import MCPServer
from datetime import datetime
from typing import Literal
from mcp.server.mcpserver.exceptions import (
    ResourceError,
    ResourceNotFoundError,
    ToolError,
)
from collections import Counter
from fnmatch import fnmatch

mcp = MCPServer("ProjectAssistant")
tasks_lock = asyncio.Lock()

SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__"}
SECRET_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "id_rsa*",
    "id_ed25519*",
    "*.p12",
)
MAX_FILE_BYTES = 1_000_000
MAX_RESULTS = 50
MAX_LINE_CHARS = 200
TODO_RE = re.compile(r"\b(TODO|FIXME|HACK)\b")


def is_secret_file(name: str) -> bool:
    """Return True for file names that may hold secrets (keys, .env files)."""
    return any(fnmatch(name, pattern) for pattern in SECRET_PATTERNS)


def is_binary(path: Path) -> bool:
    """Return True if the start of the file contains a null byte."""
    with path.open("rb") as f:
        return b"\x00" in f.read(1024)


def find_todos(start: Path, root: Path) -> tuple[list[tuple[str, int, str, str]], int]:
    """Find TODO/FIXME/HACK comments under start.

    Returns (hits, files_scanned). Each hit is (path relative to root, line number,
    keyword, line text). Skips SKIP_DIRS, secret files, symlinks, binary files
    and files over MAX_FILE_BYTES.
    """
    hits = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(start):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if is_secret_file(name):
                continue
            path = Path(dirpath) / name
            try:
                if path.is_symlink():
                    continue
                if path.stat().st_size > MAX_FILE_BYTES or is_binary(path):
                    continue
                with path.open(encoding="utf-8", errors="ignore") as f:
                    for line_no, line in enumerate(f, 1):
                        match = TODO_RE.search(line)
                        if match:
                            rel = path.relative_to(root).as_posix()
                            hits.append(
                                (
                                    rel,
                                    line_no,
                                    match.group(1),
                                    line.strip()[:MAX_LINE_CHARS],
                                )
                            )
                scanned += 1
            except OSError:
                continue
    hits.sort(key=lambda h: (h[0], h[1]))
    return hits, scanned


def read_git_branch(root: Path) -> str:
    """Return the current git branch of the project, read from .git/HEAD."""
    try:
        head = (root / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return "not a git repository"
    if head.startswith("ref: refs/heads/"):
        return head.removeprefix("ref: refs/heads/")
    return f"detached at {head[:7]}"


def count_files_by_extension(root: Path) -> Counter:
    """Count project files by extension, skipping folders in SKIP_DIRS."""
    counts = Counter()
    for _dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            counts[Path(name).suffix.lower() or "(none)"] += 1
    return counts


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


def format_task_line(t: dict) -> str:
    """Format one task as a single line: #2 [high] [open] Fix login bug."""
    return f"#{t['id']} [{t['priority']}] [{t['status']}] {t['title']}"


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
    except (ValueError, OSError) as e:
        raise ToolError(str(e)) from e

    if status != "all":
        tasks = [t for t in tasks if t["status"] == status]

    if not tasks:
        return "No tasks yet." if status == "all" else f"No {status} tasks yet."

    return "\n".join(format_task_line(t) for t in tasks)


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


@mcp.tool()
async def scan_todos(directory: str | None = None) -> str:
    """Find TODO, FIXME and HACK comments in the project's files.

    Args:
        directory: Optional folder to scan, relative to the project root
            (for example "src"). Defaults to the whole project. Folders outside
            the project are refused.

    Skips .git, node_modules, .venv, __pycache__, binary files, files over 1 MB
    and files that may contain secrets (.env, keys). Returns one line per
    comment: path:line [KEYWORD] text, with paths relative to the project root.
    Shows at most 50 results and says how many were found in total.
    """
    root = get_project_root().resolve()
    start = (root / directory).resolve() if directory else root

    if not start.is_relative_to(root):
        raise ToolError(
            f"Directory '{directory}' is outside the project folder. "
            "Use a path inside the project, for example 'src'."
        )
    if not start.exists():
        raise ToolError(f"Directory '{directory}' does not exist in the project.")
    if not start.is_dir():
        raise ToolError(f"'{directory}' is a file, not a folder.")

    hits, scanned = await asyncio.to_thread(find_todos, start, root)

    if not hits:
        return f"No TODO comments found ({scanned} files scanned)."

    shown = hits[:MAX_RESULTS]
    header = f"Found {len(hits)} TODO comments in {scanned} files."
    if len(hits) > len(shown):
        header = f"Showing {len(shown)} of {len(hits)} TODO comments ({scanned} files scanned)."
    lines = [f"{path}:{line_no} [{kw}] {text}" for path, line_no, kw, text in shown]
    return header + "\n" + "\n".join(lines)


@mcp.resource(
    "task://{id}",
    mime_type="text/plain",
    description="Full details of one task, addressed by its numeric id, e.g. task://1",
)
async def task_detail(id: str) -> str:
    """Return the full details of a task as a string.

    Args:
        id: The numeric id of the task, as shown by list_tasks (for example 3).
    """

    try:
        task_id = int(id)
    except ValueError:
        raise ResourceError(
            f"Invalid task id '{id}'. Use a number, e.g. task://1"
        ) from None

    try:
        async with tasks_lock:
            tasks = load_tasks()
    except (ValueError, OSError) as e:
        raise ResourceError(str(e)) from e

    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None:
        raise ResourceNotFoundError(f"Task {task_id} not found.")

    lines = [
        f"Task #{task['id']}",
        f"Title: {task['title']}",
        f"Priority: {task['priority']}",
        f"Status: {task['status']}",
        f"Created at: {task['created_at']}",
    ]
    if task.get("completed_at"):
        lines.append(f"Completed: {task['completed_at']}")
    return "\n".join(lines)


@mcp.resource(
    "project://overview",
    mime_type="text/plain",
    description="Project name, git branch, open task count and file counts by extension",
)
async def project_overview() -> str:
    """Return a short overview of the project."""
    root = get_project_root()
    counts = await asyncio.to_thread(count_files_by_extension, root)

    try:
        async with tasks_lock:
            tasks = load_tasks()
        open_tasks = str(sum(1 for t in tasks if t.get("status") == "open"))
    except (ValueError, OSError):
        open_tasks = "unavailable (tasks file is corrupt or unreadable)"

    lines = [
        f"Project: {root.name}",
        f"Git branch: {read_git_branch(root)}",
        f"Open tasks: {open_tasks}",
        "Files by extension:",
    ]
    if counts:
        lines.extend(f"  {ext}: {n}" for ext, n in counts.most_common(10))
    else:
        lines.append("  (no files)")
    return "\n".join(lines)


@mcp.prompt(description="Plan my working day from the open tasks in this project")
async def plan_my_day() -> str:
    """Build a prompt asking Claude to rank the open tasks and pick up to three to start with."""
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        async with tasks_lock:
            tasks = load_tasks()
    except (ValueError, OSError) as e:
        return (
            f"Today is {today}. I want to plan my working day on this project, "
            f"but my task list could not be read:\n{e}\n\n"
            "Do not invent any tasks. Tell me what is wrong and how to fix it."
        )

    open_tasks = [t for t in tasks if t["status"] == "open"]

    root = get_project_root()
    hits, scanned = await asyncio.to_thread(find_todos, root, root)
    kinds = Counter(kw for _path, _line_no, kw, _text in hits)
    todo_summary = (
        f"Code comments ({scanned} files scanned): "
        f"{kinds['TODO']} TODO, {kinds['FIXME']} FIXME, {kinds['HACK']} HACK"
    )

    if not open_tasks:
        return (
            f"Today is {today}. I want to plan my working day on this project, "
            "but I have no open tasks.\n\n"
            f"{todo_summary}\n\n"
            "Do not invent any tasks. Ask me what I want to work on today."
        )

    task_lines = "\n".join(
        f"{format_task_line(t)} (created {t['created_at'][:10]})" for t in open_tasks
    )
    first = min(3, len(open_tasks))  # never ask for more tasks than are open
    first_text = "the first task" if first == 1 else f"the first {first} tasks"
    return (
        f"Today is {today}. Help me plan my working day on this project.\n\n"
        f"My open tasks ({len(open_tasks)}):\n{task_lines}\n\n"
        f"{todo_summary}\n\n"
        "Instructions:\n"
        "- Rank the tasks by priority and age.\n"
        f"- Suggest {first_text} to start with, with one short reason each.\n"
        "- Flag any task that looks stale (created long ago and still open).\n"
        "- Use only the tasks listed above. The comment counts are context only; "
        "they are not tasks. Never invent tasks.\n"
        "- Keep the answer short: a ranked list, then one sentence of advice."
    )
