import os
import shlex
import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

WORKSPACE = Path(os.environ.get("GITHUB_WORKSPACE", os.getcwd())).resolve()

# Quick Tunnels do not support Server-Sent Events (SSE). These settings make
# the Streamable HTTP server stateless and return ordinary JSON responses.
mcp = FastMCP(
    "Linux MCP",
    host="0.0.0.0",
    port=8000,
    json_response=True,
    stateless_http=True,
)


def safe_path(path: str) -> Path:
    target = (WORKSPACE / path).resolve()
    if target != WORKSPACE and WORKSPACE not in target.parents:
        raise ValueError("Access outside workspace is denied")
    return target


@mcp.tool()
def system_info() -> str:
    """Get basic Linux system information."""
    commands = [
        ["uname", "-a"],
        ["python", "--version"],
        ["df", "-h", str(WORKSPACE)],
        ["free", "-h"],
    ]
    output = []
    for cmd in commands:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
                shell=False,
            )
            output.append(
                "$ " + " ".join(cmd) + "\n" + result.stdout + result.stderr
            )
        except subprocess.TimeoutExpired:
            output.append("$ " + " ".join(cmd) + "\nCommand timed out\n")
    return "\n".join(output)


@mcp.tool()
def list_files(path: str = ".") -> str:
    """List files and folders inside the GitHub workspace."""
    target = safe_path(path)
    if not target.exists():
        return "Path does not exist"
    if target.is_file():
        return target.name
    return "\n".join(
        sorted(item.name + ("/" if item.is_dir() else "") for item in target.iterdir())
    )


@mcp.tool()
def read_file(path: str) -> str:
    """Read a text file inside the workspace, up to 1 MB."""
    target = safe_path(path)
    if not target.is_file():
        return "File not found"
    if target.stat().st_size > 1024 * 1024:
        return "File exceeds 1 MB limit"
    return target.read_text(encoding="utf-8", errors="replace")


@mcp.tool()
def run_diagnostic(command: str) -> str:
    """Run approved read-only Linux diagnostic commands."""
    try:
        args = shlex.split(command)
    except ValueError as exc:
        return f"Invalid command: {exc}"

    allowed = {
        ("pwd",),
        ("uname", "-a"),
        ("ls",),
        ("ls", "-la"),
        ("ls", "-l"),
        ("df", "-h"),
        ("df", "-h", "."),
        ("free", "-h"),
        ("nvidia-smi",),
        ("python", "--version"),
        ("pip", "--version"),
        ("pip", "list"),
        ("git", "status"),
        ("git", "diff"),
        ("git", "log", "-5"),
    }
    if tuple(args) not in allowed:
        return "Command not allowed"

    try:
        result = subprocess.run(
            args,
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            shell=False,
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
    print("Starting stateless JSON Linux MCP on port 8000", flush=True)
    mcp.run(transport="streamable-http")
