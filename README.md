# Project Assistant MCP

A small helper for your coding project. It does two jobs:

1. It keeps a **to-do list** for the project (add tasks, see tasks, finish tasks).
2. It **finds TODO, FIXME and HACK comments** that are hidden inside your code files.

It is an **MCP server**, so an AI assistant like Claude can use it. You can ask Claude in normal words,
for example: *"Add a high priority task: fix the login bug"* or *"Plan my day"*, and Claude will use this
server to do the real work.

---

## Contents

1. [What is MCP? (short and simple)](#1-what-is-mcp-short-and-simple)
2. [What this project gives you](#2-what-this-project-gives-you)
3. [How it works](#3-how-it-works)
4. [Before you start](#4-before-you-start)
5. [Install](#5-install)
6. [Run and test it](#6-run-and-test-it)
7. [Use it with Claude Code](#7-use-it-with-claude-code)
8. [Web chat](#8-web-chat)
9. [Tools in detail](#9-tools-in-detail)
10. [Resources in detail](#10-resources-in-detail)
11. [The prompt in detail](#11-the-prompt-in-detail)
12. [Where the data is saved](#12-where-the-data-is-saved)
13. [Safety rules](#13-safety-rules)
14. [Limits](#14-limits)
15. [Problems and fixes](#15-problems-and-fixes)
16. [Files in this project](#16-files-in-this-project)

---

## 1. What is MCP? (short and simple)

**MCP** means *Model Context Protocol*. It is a common way for an AI assistant to talk to other programs.

Think of it like a USB port. The AI does not know how your to-do list works. But if your program follows
MCP, the AI can plug in, ask "what can you do?", and then use it.

An MCP server can offer three kinds of things:

| Kind | Who uses it | Simple meaning | Example in this project |
|---|---|---|---|
| **Tool** | The AI | An action. It can do something or change something. | `add_task` |
| **Resource** | The app or the user | Information to read. It does not change anything. | `project://overview` |
| **Prompt** | The user | A ready-made message that the user can pick. | `plan_my_day` |

---

## 2. What this project gives you

| Name | Kind | What it does (one line) |
|---|---|---|
| `add_task` | Tool | Add a new task |
| `list_tasks` | Tool | Show tasks (open, done, or all) |
| `complete_task` | Tool | Mark a task as done |
| `scan_todos` | Tool | Find TODO / FIXME / HACK comments in the code |
| `task://{id}` | Resource | Full details of one task |
| `project://overview` | Resource | Project name, git branch, open tasks, file counts |
| `plan_my_day` | Prompt | Ask Claude to plan your working day from your open tasks |

---

## 3. How it works

```
 You  ──►  Claude  ──►  MCP client  ──►  This server (main.py)  ──►  .devtasks.json  (your tasks)
                                                │
                                                └──────────────────►  your project files  (to find TODOs)
```

- You talk to Claude in normal words.
- Claude decides which tool to use and calls it.
- The server reads or changes the data and sends a short text answer back.
- Claude reads the answer and tells you the result.

The server talks to the client through the terminal (standard input and output). This is called **stdio**.
You do not need to open any web port.

---

## 4. Before you start

You need:

- **Python 3.12 or newer**
- **uv** (a fast Python tool). Install guide: https://docs.astral.sh/uv/
- **Node.js** (only if you want to use the MCP Inspector, the web test page)
- **Claude Code** (only if you want to use the server with Claude)

Check that uv works:

```bash
uv --version
```

---

## 5. Install

```bash
git clone <your-repository-url>
cd project-assistant-mcp
uv sync
```

`uv sync` makes a `.venv` folder and installs everything that is listed in `pyproject.toml`.
The only package we need is `mcp[cli]` (version 2.4.0 or newer).

---

## 6. Run and test it

You have three easy ways to test.

### A. MCP Inspector (a web page to click and test)

```bash
uv run mcp dev main.py
```

It prints a link like `http://localhost:6274`. Open it in your browser. Then:

- **Tools** tab: pick a tool, fill the fields, click **Run Tool**.
- **Resources** tab: click `project://overview`. The *Resource Templates* part is for `task://{id}`.
- **Prompts** tab: click `plan_my_day`.

> **Important:** the Inspector does **not** reload your code. If you change `main.py`, press `Ctrl+C` and
> start it again.

### B. The test script `client.py`

```bash
uv run python client.py
```

This script starts the server by itself, then:

1. lists the tools,
2. adds two tasks, lists them, completes one,
3. scans for TODOs,
4. tries a **bad** call on purpose (an empty title) to show the error message,
5. lists the resources, reads `task://1`, `task://2`, `project://overview`, and tries `task://99` (not found),
6. runs the `plan_my_day` prompt.

It works in a **temporary folder**, so it never touches your real `.devtasks.json`.
You may see lines that start with `INFO ... failed`. That is the server's log for the bad calls on purpose. It is normal.

### C. Claude Code

See the next section.

---

## 7. Use it with Claude Code

Add the server (change the path to your own folder, and use the **full path**):

```bash
claude mcp add project-assistant -- uv run --directory /full/path/to/project-assistant-mcp mcp run /full/path/to/project-assistant-mcp/main.py
```

Check it:

```bash
claude mcp list
```

You should see `project-assistant` with a check mark. Then start `claude` and type `/mcp` to see the tools.

Things you can try:

- "Add a high priority task: fix the login bug."
- "Show my open tasks."
- "Mark task 1 as done."
- "Find all TODO comments in the project."
- "Show the project overview."
- Type `/` and choose the `plan_my_day` prompt.

To remove it:

```bash
claude mcp remove project-assistant
```

### Choose which project to work on

By default the server works on **its own folder** (the folder that has `main.py`).
To use it on another project, set `PROJECT_ROOT`:

```bash
claude mcp add project-assistant -e PROJECT_ROOT=/full/path/to/other/project -- uv run --directory /full/path/to/project-assistant-mcp mcp run /full/path/to/project-assistant-mcp/main.py
```

Then the tasks file is saved in that other project, and `scan_todos` scans that project.

### Try it on a demo project

You do not need another project. Make a small `demo-project` folder **inside this project**.
The server may scan any folder inside its own project, so no extra setup is needed.

Run this in the project folder (the one that has `main.py`):

```bash
mkdir -p demo-project/app demo-project/static
printf 'def login(user, password):\n    # TODO: add a check for empty passwords\n    return user == "admin"\n' > demo-project/app/login.py
printf 'def total(items, coupon=None):\n    # FIXME: wrong total when a coupon is applied\n    return sum(items)\n' > demo-project/app/cart.py
printf '// HACK: temporary fix, remove after the new API is ready\nfunction formatDate(d) { return d.toString(); }\n// TODO: write tests for formatDate\n' > demo-project/static/main.js
printf 'API_KEY=not-a-real-key  # TODO: never shown\n' > demo-project/.env
```

This makes 4 comments that can be found (2 TODO, 1 FIXME, 1 HACK) and a fake secret file that must be skipped.
`.env` is in `.gitignore`, so the fake key never goes into git.

Now ask Claude:

- "Find TODO comments in the demo-project folder." Claude calls `scan_todos` with `directory` set to `demo-project`.
  You see 4 results and nothing from `.env`.
- "Find TODO comments in the folder ../docs." The server refuses, because the folder is outside the project.
- "Add a high priority task: fix the wrong total when a coupon is applied." Claude calls `add_task`.
- Run the `plan_my_day` prompt. Its comment count covers the **whole** project, not only the demo folder.

To remove the demo project when you are done:

```bash
rm -rf demo-project
```

---

## 8. Web chat

A chat page in your browser. You type in normal words. Claude picks **one** tool, resource or prompt, the app uses it,
and the answer shows in the chat.

It needs the **bridge** (it uses your Claude Code login, no API key). Keep the bridge on your own computer only.

### Try it

1. **Terminal 1:** start the bridge and leave it running.

   ```bash
   ./bridge/start-bridge.sh
   ```

2. **Terminal 2:** start the chat.

   ```bash
   uv run python chat_app.py
   ```

3. Open http://127.0.0.1:8000 and type these messages, one by one:

   | You type | What happens |
   |---|---|
   | `add a high priority task: fix the login bug` | tool `add_task` |
   | `add a low priority task: write tests for formatDate` | tool `add_task` |
   | `show my open tasks` | tool `list_tasks` |
   | `find TODO comments in the project` | tool `scan_todos` |
   | `find TODO comments in the demo-project folder` | tool `scan_todos` on one folder (see section 7) |
   | `find TODO comments in the folder ../docs` | refused: outside the project |
   | `show the project overview` | resource `project://overview` |
   | `show details of task 1` | resource `task://1` |
   | `show details of task 99` | the error `Task 99 not found.` |
   | `plan my day` | prompt `plan_my_day`, then Claude writes a plan |
   | `what is the weather in Dhaka?` | nothing fits, Claude says why |

   The small grey line under each reply shows what was used.

4. Stop with `Ctrl+C`.

### Good to know

- The reply is the text from the server. Only the prompt goes through Claude a second time, to write the plan.
- The chat has no memory. Say `complete task 2`, not `complete it`.
- Tools that change data run **without asking**. The app listens on `127.0.0.1` only. Do not change this.
- The chat works on this project. Tasks you add are saved in its `.devtasks.json` (not in git). To use another project, set `PROJECT_ROOT` (see section 7).
- Settings: `CHAT_PORT` (default `8000`) and `BRIDGE_URL` (default `http://127.0.0.1:8791`).
- After you change the code, stop the chat and start it again.

### Command line version

`llm_client.py` does the same for one request, in the terminal. It asks `y/N` before a tool that changes data.

```bash
uv run python llm_client.py "show my open tasks"
```

---

## 9. Tools in detail

A tool is an action. If something is wrong, a tool returns a clear error message.

### `add_task`

Adds a new task. The new task starts as **open**.

| Input | Type | Rule |
|---|---|---|
| `title` | text | Required. 1 to 200 characters. Spaces at the start and the end are removed. |
| `priority` | text | Optional. `low`, `medium` or `high`. Default is `medium`. |

Example answer:

```
Added task #1 [high]: Fix the login bug
```

Possible errors:

- Empty title: `Task title cannot be empty.`
- Title longer than 200 characters: `Title is too long (300 characters). The limit is 200.`
- Wrong priority (for example `urgent`): the error shows the allowed values.

### `list_tasks`

Shows your tasks, one line for each task.

| Input | Type | Rule |
|---|---|---|
| `status` | text | Optional. `open`, `done` or `all`. Default is `open`. |

Example answer:

```
#1 [high] [open] Fix the login bug
#2 [low] [open] Buy milk
```

The line format is `#id [priority] [status] title`.
If there is nothing to show, you get a short message like `No open tasks yet.`

### `complete_task`

Marks a task as **done** and saves the time.

| Input | Type | Rule |
|---|---|---|
| `task_id` | number | Required. The id from `list_tasks`. |

Example answers:

```
Completed task #1: Fix the login bug
Task #1 is already done.
```

If the id does not exist you get an error: `Task 99 not found. Use list_tasks to see valid ids.`
If the task is already done, nothing is changed.

### `scan_todos`

Looks inside your project files and finds lines that contain the words `TODO`, `FIXME` or `HACK`
(written in capital letters).

| Input | Type | Rule |
|---|---|---|
| `directory` | text | Optional. A folder **inside** the project, like `src`. Default is the whole project. |

Example answer:

```
Found 3 TODO comments in 12 files.
src/app.py:14 [TODO] TODO: add input check
src/db.py:88 [FIXME] FIXME: this is slow
README.md:5 [HACK] HACK: temporary fix
```

Each line is `file:line [WORD] the text of the line`. The file path starts from the project folder.

What it **skips** (on purpose):

- folders `.git`, `node_modules`, `.venv`, `__pycache__`
- secret files: `.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, `*.p12`
- binary files, files bigger than 1 MB, and symbolic links

Show at most **50** results. If there are more, the first line says for example
`Showing 50 of 125 TODO comments (30 files scanned).`

Possible errors:

- A folder outside the project (like `../` or `/etc`): refused.
- A folder that does not exist, or a path that is a file: a clear message.

> Note: the scanner finds the word anywhere in a line, not only in comments. So a text file or a
> docstring that says "TODO" is also counted.

---

## 10. Resources in detail

A resource is information that you only **read**. Reading a resource never changes your data.

### `task://{id}`

Full details of one task. Replace `{id}` with the task number, for example `task://1`.

```
Task #1
Title: Fix the login bug
Priority: high
Status: done
Created at: 2026-12-20T10:15:00
Completed: 2026-12-20T16:40:00
```

The `Completed` line shows only when the task is done.

Errors: `task://99` gives `Task 99 not found.` and `task://abc` gives `Invalid task id 'abc'. Use a number, e.g. task://1`.

### `project://overview`

A short summary of the project:

```
Project: my-app
Git branch: main
Open tasks: 3
Files by extension:
  .py: 12
  .md: 3
  .json: 2
```

- **Project** is the name of the project folder.
- **Git branch** is read from the `.git` folder. If there is no git, it says `not a git repository`.
- **Open tasks** is the number of tasks with status open.
- **Files by extension** shows the 10 most common file types (skipping `.git`, `node_modules`, `.venv`, `__pycache__`).

---

## 11. The prompt in detail

### `plan_my_day`

A prompt is a ready-made message. When you choose `plan_my_day`, the server builds a message for Claude. It has:

- today's date,
- your **open tasks** (with priority and the day each was created),
- the number of `TODO`, `FIXME` and `HACK` comments found in the code,
- short instructions: rank the tasks, pick up to three to start with (never more than are open) with a short reason each, flag old tasks, keep the answer short.

The message also tells Claude: **use only the tasks in the list and never invent tasks.**

Special cases:

- **No open tasks:** the message says so and asks you what you want to work on.
- **Tasks file is broken:** the message shows the problem and asks Claude to explain how to fix it, not to guess.

---

## 12. Where the data is saved

Tasks are saved in a file called **`.devtasks.json`** in the project folder. It is plain JSON, so you can open it in any editor.

Example:

```json
[
  {
    "id": 1,
    "title": "Fix the login bug",
    "priority": "high",
    "status": "done",
    "created_at": "2026-12-20T10:15:00",
    "completed_at": "2026-12-20T16:40:00"
  }
]
```

| Field | Meaning |
|---|---|
| `id` | Task number. It always goes up. A number is never used twice. |
| `title` | What to do. |
| `priority` | `low`, `medium` or `high`. |
| `status` | `open` or `done`. |
| `created_at` | When the task was added. |
| `completed_at` | When it was finished (only for done tasks). |

Good to know:

- The file is **not** part of git. It is listed in `.gitignore`, so your personal tasks do not go into the repository.
- If the file does not exist, the server treats it as an empty list. It is created when you add the first task.
- If the file is **broken** (bad JSON), the server shows an error and **does not touch it**. It never overwrites your data.
- Saving is **safe**: the server writes a temporary file first, then swaps it in. If the computer stops in the middle, you do not get a half-written file.
- If many calls come at the same time, a lock makes them wait for each other, so no task is lost and no two tasks get the same id.

---

## 13. Safety rules

| Rule | Why |
|---|---|
| `scan_todos` refuses folders outside the project (`../`, `/etc`, and symbolic links that leave the project) | So Claude cannot read other places on your computer |
| Secret files (`.env`, keys) are never read | So passwords and keys do not leak |
| Big files, binary files and symbolic links are skipped | Safer and faster |
| The tasks file is never overwritten when it is broken | So you do not lose data |
| Tasks are saved with a temporary file and a swap | No half-written file after a crash |
| A lock protects the task file | No lost updates when calls overlap |
| The server uses `PROJECT_ROOT` or the folder of `main.py`, never the current folder | Claude can start the server from any folder, so the current folder is not reliable |

---

## 14. Limits

| What | Limit |
|---|---|
| Task title length | 1 to 200 characters |
| `scan_todos` results | 50 lines (the header shows the total) |
| One line of a TODO result | cut at 200 characters |
| File size for scanning | 1 MB |
| File types for scanning | text files only (binary files are skipped) |
| Overview file counts | top 10 extensions |
| Task storage | one JSON file. It is rewritten fully on each change. This is fast for normal use (about 20 ms for 10,000 tasks), but it is not made for huge lists. |

There is no tool to edit or delete a task yet. You can edit `.devtasks.json` by hand if you need to.

---

## 15. Problems and fixes

| Problem | What to do |
|---|---|
| `Tasks file is corrupt` | Open `.devtasks.json`, fix the JSON, or delete the file (you lose the tasks). An **empty** file is also treated as corrupt. |
| I changed `main.py` but the Inspector shows the old behavior | The Inspector does not reload. Stop it with `Ctrl+C` and start it again. |
| `claude mcp list` shows the server as failed | Use **full paths** in the command. Make sure the command ends with `mcp run .../main.py`. Do **not** use `python main.py`. |
| Claude shows only "Error executing tool ..." | The real message is in the server log. Run `uv run mcp dev main.py` and look at the terminal. |
| `scan_todos` finds nothing | Check the folder name. Remember that only the capital words `TODO`, `FIXME`, `HACK` are found. |
| Tasks appear in the wrong project | Check `PROJECT_ROOT`. If it is not set, the server uses the folder of `main.py`. |

---

## 16. Files in this project

| File | What it is |
|---|---|
| `main.py` | The server. All tools, resources and the prompt are here. |
| `client.py` | A test script that starts the server and uses every part of it. No Claude needed. |
| `llm_client.py` | Command line client. Claude picks a tool, resource or prompt from your sentence (needs the bridge). |
| `chat_app.py` | The web chat server (needs the bridge). |
| `static/index.html` | The chat page. |
| `assistant_core.py` | Code shared by `llm_client.py` and `chat_app.py`: ask Claude to pick, then use the pick. |
| `bridge/` | Dev bridge from the course. Lets the clients use your Claude Code login. See `bridge/README.md`. |
| `pyproject.toml` | Project name and the packages it needs. |
| `uv.lock` | The exact package versions (made by uv). |
| `.python-version` | The Python version (3.12). |
| `.gitignore` | Files that git must ignore (`.devtasks.json`, `.venv`, `.env`, and more). |
| `.devtasks.json` | Your tasks. Made automatically. Not in git. |
