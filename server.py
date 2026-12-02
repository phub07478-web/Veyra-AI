#!/usr/bin/env python3
"""Local web server and same-origin proxy for an OpenAI-compatible Qwen endpoint."""

import argparse
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/health":
            parts = urlsplit(self.server.upstream)
            health_url = urlunsplit((parts.scheme, parts.netloc, "/health", "", ""))
            try:
                with urlopen(health_url, timeout=4) as response:
                    self._json(200, {"ok": 200 <= response.status < 300})
            except Exception as exc:
                self._json(200, {"ok": False, "error": str(exc)})
            return

        if self.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/chat":
            self._json(404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4_000_000:
                self._json(413, {"error": "Invalid or oversized request"})
                return

            incoming = json.loads(self.rfile.read(length))
            messages = incoming.get("messages")
            if not isinstance(messages, list) or not messages:
                self._json(400, {"error": "A non-empty messages array is required"})
                return

            clean_messages = []
            for item in messages:
                if not isinstance(item, dict):
                    continue
                role = item.get("role")
                content = item.get("content")
                if role in ("system", "user", "assistant") and isinstance(content, str):
                    clean_messages.append({"role": role, "content": content})

            if not clean_messages:
                self._json(400, {"error": "No valid messages were supplied"})
                return

            payload = {
                "model": self.server.model,
                "messages": clean_messages,
                "temperature": max(0.0, min(2.0, float(incoming.get("temperature", 0.7)))),
                "max_tokens": max(1, min(32768, int(incoming.get("max_tokens", 2048)))),
                "stream": False,
            }

            headers = {"Content-Type": "application/json"}
            if self.server.api_key:
                headers["Authorization"] = "Bearer " + self.server.api_key

            request = Request(
                self.server.upstream,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )

            with urlopen(request, timeout=300) as response:
                body = response.read()
                self.send_response(response.status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self._json(exc.code, {"error": detail or str(exc)})
        except URLError as exc:
            self._json(502, {"error": "Cannot reach the Qwen server: " + str(exc.reason)})
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            self._json(400, {"error": "Invalid request: " + str(exc)})
        except Exception as exc:
            self._json(500, {"error": type(exc).__name__ + ": " + str(exc)})


def main():
    parser = argparse.ArgumentParser(description="Run Veyra AI chat.")
    parser.add_argument("--host", default=os.environ.get("WEB_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("WEB_PORT", "8090")))
    parser.add_argument(
        "--upstream",
        default=os.environ.get(
            "QWEN_CHAT_URL",
            "http://127.0.0.1:8010/v1/chat/completions"
        )
    )
    parser.add_argument(
        "--model",
        default=os.environ.get(
            "QWEN_MODEL_ID",
            "huihui-qwen3.6-35b-a3b-q4_k"
        )
    )
    parser.add_argument("--api-key", default=os.environ.get("QWEN_API_KEY", ""))
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.upstream = args.upstream
    server.model = args.model
    server.api_key = args.api_key

    print(f"Veyra AI: http://{args.host}:{args.port}")
    print(f"Qwen endpoint: {args.upstream}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Veyra AI.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
