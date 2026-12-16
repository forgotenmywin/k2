
name: Linux Ultimate MCP Debug Runner

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  debug:
    runs-on: ubuntu-latest
    timeout-minutes: 360

    steps:
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Dependencies
        run: |
          python -m venv .venv
          source .venv/bin/activate
          pip install fastmcp psutil

      - name: Create Linux MCP Server
        run: |
          cat > server.py <<'PY'
          import os
          import sys
          import shlex
          import signal
          import platform
          import subprocess
          from pathlib import Path

          import psutil
          from fastmcp import FastMCP

          mcp = FastMCP("Linux-Ultimate-MCP")

          def execute(command, timeout=60):
              try:
                  r = subprocess.run(
                      ["bash", "-lc", command],
                      capture_output=True,
                      text=True,
                      timeout=min(max(timeout, 1), 120),
                      stdin=subprocess.DEVNULL
                  )
                  return (
                      f"EXIT: {r.returncode}\n"
                      f"STDOUT:\n{r.stdout}\n"
                      f"STDERR:\n{r.stderr}"
                  )[:50000]
              except Exception as e:
                  return str(e)

          @mcp.tool
          def terminal(command: str, timeout: int = 60) -> str:
              """Execute Linux shell commands."""
              return execute(command, timeout)

          @mcp.tool
          def system_info() -> dict:
              """Get Linux system information."""
              return {
                  "platform": platform.platform(),
                  "kernel": platform.release(),
                  "architecture": platform.machine(),
                  "cpu": platform.processor(),
                  "cores": psutil.cpu_count(),
                  "ram": psutil.virtual_memory()._asdict(),
                  "disk": psutil.disk_usage("/")._asdict(),
                  "boot_time": psutil.boot_time()
              }

          @mcp.tool
          def list_processes(limit: int = 100) -> list:
              """List running processes."""
              result = []
              for p in psutil.process_iter(
                  ["pid", "name", "username", "memory_percent"]
              ):
                  try:
                      result.append(p.info)
                  except (psutil.NoSuchProcess, psutil.AccessDenied):
                      pass
              return result[:max(1, min(limit, 200))]

          @mcp.tool
          def process_control(pid: int, action: str) -> str:
              """Terminate, kill, suspend or resume a process."""
              if action not in ("terminate", "kill", "suspend", "resume"):
                  return "Invalid action"
              try:
                  p = psutil.Process(pid)
                  getattr(p, action)()
                  return f"{action} executed on PID {pid}"
              except Exception as e:
                  return str(e)

          @mcp.tool
          def list_files(path: str = "~") -> list:
              """List directory contents."""
              try:
                  return [
                      {
                          "name": p.name,
                          "path": str(p),
                          "directory": p.is_dir(),
                          "size": p.stat().st_size
                      }
                      for p in Path(path).expanduser().iterdir()
                  ][:1000]
              except Exception as e:
                  return [str(e)]

          @mcp.tool
          def read_file(path: str) -> str:
              """Read a text file."""
              try:
                  return Path(path).expanduser().read_text(
                      errors="replace"
                  )[:50000]
              except Exception as e:
                  return str(e)

          @mcp.tool
          def write_file(path: str, content: str) -> str:
              """Write a text file."""
              try:
                  p = Path(path).expanduser()
                  p.parent.mkdir(parents=True, exist_ok=True)
                  p.write_text(content)
                  return f"Saved {p}"
              except Exception as e:
                  return str(e)

          @mcp.tool
          def find_files(directory: str, pattern: str) -> list:
              """Search for files recursively."""
              try:
                  return [
                      str(p) for i, p in enumerate(
                          Path(directory).expanduser().rglob(pattern)
                      ) if i < 500
                  ]
              except Exception as e:
                  return [str(e)]

          @mcp.tool
          def network_info() -> dict:
              """Inspect network interfaces and connections."""
              return {
                  "interfaces": {
                      k: [
                          {"address": a.address, "family": str(a.family)}
                          for a in v
                      ]
                      for k, v in psutil.net_if_addrs().items()
                  },
                  "connections": [
                      {
                          "local": str(c.laddr),
                          "remote": str(c.raddr),
                          "status": c.status,
                          "pid": c.pid
                      }
                      for c in psutil.net_connections(kind="inet")[:100]
                  ]
              }

          @mcp.tool
          def gpu_info() -> str:
              """Inspect GPU devices and drivers."""
              return "\n\n".join([
                  execute("nvidia-smi"),
                  execute("lspci | grep -Ei 'vga|3d|display'"),
                  execute("vulkaninfo --summary")
              ])

          @mcp.tool
          def storage_info() -> str:
              """Inspect disks, partitions and mounted storage."""
              return execute("lsblk -f && df -h")

          @mcp.tool
          def services_info() -> str:
              """List systemd services."""
              return execute("systemctl list-units --type=service --no-pager")

          @mcp.tool
          def python_execute(code: str) -> str:
              """Execute Python code."""
              return execute(
                  f"python -c {shlex.quote(code)}"
              )

          @mcp.tool
          def environment_info() -> dict:
              """Read environment variables excluding likely secrets."""
              blocked = (
                  "TOKEN", "PASSWORD", "SECRET",
                  "KEY", "CREDENTIAL", "COOKIE"
              )
              return {
                  k: v for k, v in os.environ.items()
                  if not any(x in k.upper() for x in blocked)
              }

          if __name__ == "__main__":
              mcp.run(transport="stdio")
          PY

          python -m py_compile server.py
          echo "Linux MCP created successfully"

      - name: Start Debug Terminal
        uses: forgotenmywin/action-debug@main

      - name: Start MCP
        run: |
          source .venv/bin/activate
          python server.py &
          echo $! > /tmp/linux-mcp.pid
          sleep 3
          kill -0 "$(cat /tmp/linux-mcp.pid)"
          echo "MCP process started"

      - name: System Diagnostics
        run: |
          echo "===== SYSTEM ====="
          uname -a
          echo "===== CPU ====="
          lscpu
          echo "===== MEMORY ====="
          free -h
          echo "===== STORAGE ====="
          df -h
          echo "===== GPU ====="
          lspci | grep -Ei 'vga|3d|display' || true

      - name: Keep Runner Alive
        run: |
          while true; do
            sleep 60
          done
