"""Flask entrypoint for hosting Orvyn's existing HTTP handlers on Vercel."""

from email.message import Message
from io import BytesIO
from pathlib import Path

from flask import Flask, Response, request, send_from_directory

from control_planner import ControlHandler
from llm import ChatHandler, MAX_BODY
from speech import SpeechHandler

app = Flask(__name__, static_folder=None)
ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public" if (ROOT / "public").is_dir() else ROOT / "hosted" / "public"


class ResponseCapture:
    def send_response(self, status, message=None):
        self.response_status = status

    def send_header(self, name, value):
        self.response_headers.append((name, value))

    def end_headers(self):
        pass


class ChatBridge(ResponseCapture, ChatHandler):
    pass


class ControlBridge(ResponseCapture, ControlHandler):
    pass


class SpeechBridge(ResponseCapture, SpeechHandler):
    pass


def dispatch(handler_type):
    """Adapt a Flask request to the same handlers used by the local server."""
    handler = handler_type.__new__(handler_type)
    handler.headers = Message()
    for name, value in request.headers:
        handler.headers[name] = value
    handler.client_address = (request.remote_addr or "unknown", 0)
    length = request.content_length or 0
    handler.rfile = BytesIO(request.stream.read(min(length, MAX_BODY + 1)) if length else b"")
    handler.wfile = BytesIO()
    handler.response_status = 500
    handler.response_headers = []
    method = getattr(handler, "do_" + request.method, None)
    if method is None:
        return Response(status=405)
    method()
    return Response(handler.wfile.getvalue(), status=handler.response_status, headers=handler.response_headers)


@app.route("/api/chat", methods=["GET", "POST", "OPTIONS"], provide_automatic_options=False)
def chat_route():
    return dispatch(ChatBridge)


@app.route("/api/control", methods=["GET", "POST", "OPTIONS"], provide_automatic_options=False)
def control_route():
    return dispatch(ControlBridge)


@app.route("/api/speech", methods=["GET", "POST", "OPTIONS"], provide_automatic_options=False)
def speech_route():
    return dispatch(SpeechBridge)


@app.route("/")
def home():
    return send_from_directory(PUBLIC, "index.html")


@app.route("/<path:filename>")
def asset(filename):
    return send_from_directory(PUBLIC, filename)
