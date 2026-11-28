from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from .bridge import Bridge
from .server import App, run_stdio


def main():
    parser = argparse.ArgumentParser(description="Roblox Audio MCP (stdio + local Studio plugin bridge)")
    parser.add_argument("--media-dir", type=Path, default=Path.cwd() / "media")
    parser.add_argument("--port", type=int, default=44755)
    parser.add_argument("--pairing-file", type=Path, default=Path.cwd() / ".ramcp" / "pairing-token.txt")
    args = parser.parse_args()
    bridge = Bridge(os.environ.get("RAMCP_TOKEN"))
    if len(bridge.token) < 24:
        parser.error("RAMCP_TOKEN must have at least 24 characters")
    server = bridge.start(args.port)
    args.pairing_file.parent.mkdir(parents=True, exist_ok=True)
    # The token is a local capability; never write it into protocol logs or source control.
    args.pairing_file.write_text(bridge.token, encoding="utf-8")
    try:
        args.pairing_file.chmod(0o600)
        print(f"Studio bridge on 127.0.0.1:{server.server_port}; pairing token file: {args.pairing_file.resolve()}", file=sys.stderr)
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8")
            sys.stdout.reconfigure(encoding="utf-8")
        run_stdio(App(bridge, args.media_dir), sys.stdin, sys.stdout)
    finally:
        server.shutdown()
        server.server_close()
        try:
            if args.pairing_file.read_text(encoding="utf-8") == bridge.token:
                args.pairing_file.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
