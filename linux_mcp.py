
import os
import shlex
import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

WORKSPACE = Path(
    os.environ.get("GITHUB_WORKSPACE", os.getcwd())
).resolve()

mcp = FastMCP(
    "Linux MCP",
    host="0.0.0.0",
    port=8000,
)

def safe_path(path: str) -> Path:
    target = (WORKSPACE / path).resolve()

    if target != WORKSPACE and WORKSPACE not in target.parents:
        raise ValueError("Access outside GitHub Workspace is denied")

    return target


@mcp.tool()
def system_info() -> str:
    """Get basic Linux runner information."""
    commands = [
        ["uname", "-a"],
        ["python", "--version"],
        ["df", "-h", WORKSPACE.as_posix()],
    ]

    results = []

    for cmd in commands:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15
        )
        results.append(
            "$ " + " ".join(cmd) + "\n" +
            p.stdout + p.stderr
        )

    return "\n".join(results)


@mcp.tool()
def list_files(path: str = ".") -> str:
    """List files inside GitHub Workspace."""
    target = safe_path(path)

    if not target.exists():
        return "Path does not exist"

    if target.is_file():
        return target.name

    return "\n".join(
        sorted(
            item.name + ("/" if item.is_dir() else "")
            for item in target.iterdir()
        )
    )


@mcp.tool()
def read_file(path: str) -> str:
    """Read a UTF-8 text file inside GitHub Workspace."""
    target = safe_path(path)

    if not target.is_file():
        return "File not found"

    if target.stat().st_size > 1024 * 1024:
        return "File exceeds the 1 MB reading limit"

    try:
        return target.read_text(
            encoding="utf-8",
            errors="replace"
        )
    except Exception as exc:
        return f"Read error: {exc}"


@mcp.tool()
def run_diagnostic(command: str) -> str:
    """Run a limited, read-only Linux diagnostic command."""

    try:
        args = shlex.split(command)
    except ValueError as exc:
        return f"Invalid command: {exc}"

    if not args:
        return "Empty command"

    allowed = {
        "pwd": {()},
        "uname": {("-a",)},
        "ls": {(), ("-la",), ("-l",), ("-lah",)},
        "df": {("-h",), ("-h", ".")},
        "free": {("-h",)},
        "nvidia-smi": {()},
        "python": {("--version",)},
        "pip": {("--version",), ("list",)},
        "git": {("status",), ("diff",), ("log", "-5")},
    }

    executable = args[0]
    arguments = tuple(args[1:])

    if executable not in allowed:
        return "Command is not allowed"

    if arguments not in allowed[executable]:
        return "Arguments are not allowed"

    try:
        result = subprocess.run(
            args,
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=20,
            shell=False
        )

        return (
            f"Exit code: {result.returncode}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    except subprocess.TimeoutExpired:
        return "Command timed out"

    except Exception as exc:
        return f"Execution error: {exc}"


if __name__ == "__main__":
    print("Starting Linux MCP on 0.0.0.0:8000", flush=True)
    mcp.run(transport="streamable-http")
