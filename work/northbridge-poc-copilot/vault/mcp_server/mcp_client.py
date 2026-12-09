#!/usr/bin/env python3
"""Minimal stdio MCP client to try the server without an agent.

  python3 vault/mcp_server/mcp_client.py tools
  python3 vault/mcp_server/mcp_client.py call run_analysis '{"name":"balance_breaks"}'
  python3 vault/mcp_server/mcp_client.py call query '{"sql":"SELECT product, COUNT(*) n FROM accounts GROUP BY 1"}'
"""

import json
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parent / "server.py"


class Client:
    def __init__(self, env=None):
        self.p = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, env=env)
        self.n = 0
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "mcp_client", "version": "0"}})
        self.notify("notifications/initialized")

    def notify(self, method):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.p.stdin.flush()

    def rpc(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method,
                                       "params": params or {}}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def call(self, tool, args=None):
        r = self.rpc("tools/call", {"name": tool, "arguments": args or {}})["result"]
        text = r["content"][0]["text"]
        return r["isError"], (text if r["isError"] else json.loads(text))

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)


def main():
    c = Client()
    try:
        if sys.argv[1:2] == ["tools"]:
            for t in c.rpc("tools/list")["result"]["tools"]:
                print("- %s: %s" % (t["name"], t["description"]))
        elif sys.argv[1:2] == ["call"]:
            err, out = c.call(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {})
            print(("DENIED: " + out) if err else json.dumps(out, indent=1, ensure_ascii=False))
        else:
            sys.exit(__doc__)
    finally:
        c.close()


if __name__ == "__main__":
    main()
