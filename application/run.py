#!/usr/bin/env python3
"""Start the Ops Agent chat UI on 127.0.0.1 and print the access URL."""

import argparse
import os
import sys

import uvicorn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="AWS Ops Agent chat UI (local)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--allow-remote", action="store_true",
                        help="Allow a non-loopback bind. The agent can read the whole account; "
                             "put real authentication in front first.")
    args = parser.parse_args()

    if args.host not in ("127.0.0.1", "localhost", "::1") and not args.allow_remote:
        sys.exit(f"Refusing to bind {args.host}: this UI is local-only. Use --allow-remote to override.")

    print(f"\nOps Agent chat:  http://localhost:{args.port}/\n")
    uvicorn.run(server.app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
