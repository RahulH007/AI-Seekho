"""HTTP entry point for the local Stepwise prototype."""

import argparse
import json
from pathlib import Path
from wsgiref.simple_server import make_server

from app import tutor
from app.algebra import MAX_EQUATION_LENGTH
from app.transcription import MAX_IMAGE_BYTES, MAX_LINES, PhotoError, transcribe, validate_image


ROOT = Path(__file__).parent
FILES = {
    "/": ("templates/index.html", "text/html; charset=utf-8"),
    "/static/app.css": ("static/app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("static/app.js", "text/javascript; charset=utf-8"),
    "/static/style.css": ("static/style.css", "text/css; charset=utf-8"),
    "/static/workspace.js": ("static/workspace.js", "text/javascript; charset=utf-8"),
    "/static/balance.jpg": ("static/balance.jpg", "image/jpeg"),
    "/static/signs.jpg": ("static/signs.jpg", "image/jpeg"),
}
JSON_TYPE = "application/json; charset=utf-8"


def _body(environ, limit):
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError as error:
        raise ValueError("This request has an invalid length.") from error
    if length > limit:
        raise PhotoError("Choose an image no larger than 6 MB." if limit == MAX_IMAGE_BYTES
                         else "That request is too large.", "413 Content Too Large")
    data = environ["wsgi.input"].read(max(length, 0)) if length > 0 else b""
    if not data or len(data) != length:
        raise ValueError("This request is empty or incomplete.")
    return data


def _json_body(environ):
    if environ.get("CONTENT_TYPE", "").split(";")[0] != "application/json":
        raise ValueError("Send this request as JSON.")
    try:
        payload = json.loads(_body(environ, 16 * 1024))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise ValueError("This request contains invalid JSON.") from error
    if not isinstance(payload, dict):
        raise ValueError("This request must contain a JSON object.")
    return payload


def _line(text, *, optional=False):
    if not isinstance(text, str) or len(text) > MAX_EQUATION_LENGTH or (not optional and not text.strip()):
        raise ValueError(f"Enter a line of up to {MAX_EQUATION_LENGTH} characters.")
    return text.strip()


def _inspect(payload):
    steps = payload.get("steps")
    if not isinstance(steps, list) or len(steps) > MAX_LINES:
        raise ValueError(f"Enter up to {MAX_LINES} steps, one equation per line.")
    return tutor.inspect(_line(payload.get("question"), optional=True), [_line(line) for line in steps])


def _coach(payload):
    action = payload.get("action")
    level = payload.get("level")
    if action not in ("step", "hint", "practice") or type(level) is not int or level not in range(4):
        raise ValueError("Choose a valid tutoring action.")
    return tutor.coach(_line(payload.get("previous")), _line(payload.get("flagged", ""), optional=True),
                       action, _line(payload.get("entry", ""), optional=action == "hint"), level)


def _api(path, environ):
    if path == "/api/photo":
        mime_type = environ.get("CONTENT_TYPE", "").split(";")[0].lower()
        image = _body(environ, MAX_IMAGE_BYTES)
        validate_image(image, mime_type)
        return transcribe(image, mime_type)
    if path == "/api/inspect":
        return _inspect(_json_body(environ))
    return _coach(_json_body(environ))


def _respond(start_response, status, body, content_type):
    start_response(status, [
        ("Content-Type", content_type), ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
        ("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'"),
    ])
    return [body]


def application(environ, start_response):
    path = environ.get("PATH_INFO")
    method = environ.get("REQUEST_METHOD")
    if path in FILES and method == "GET":
        filename, content_type = FILES[path]
        return _respond(start_response, "200 OK", (ROOT / filename).read_bytes(), content_type)
    if path in ("/api/photo", "/api/inspect", "/api/coach") and method == "POST":
        try:
            result, status = _api(path, environ), "200 OK"
        except PhotoError as error:
            result, status = {"error": str(error)}, error.status
        except ValueError as error:
            result, status = {"error": str(error)}, "400 Bad Request"
    else:
        result, status = {"error": "Page not found."}, "404 Not Found"
    return _respond(start_response, status, json.dumps(result).encode(), JSON_TYPE)


def main():
    parser = argparse.ArgumentParser(description="Run the Stepwise maths tutor locally.")
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    with make_server("127.0.0.1", options.port, application) as server:
        print(f"Stepwise is running at http://127.0.0.1:{options.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
