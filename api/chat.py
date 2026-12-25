"""Vercel Python Function entrypoint for /api/chat."""
from http.server import BaseHTTPRequestHandler
from llm import ChatHandler


class handler(BaseHTTPRequestHandler):
    timeout = ChatHandler.timeout
    rate_limit = ChatHandler.rate_limit
    process = staticmethod(ChatHandler.process)
    reply = ChatHandler.reply
    log_message = ChatHandler.log_message
    do_GET = ChatHandler.do_GET
    do_POST = ChatHandler.do_POST
    do_OPTIONS = ChatHandler.do_OPTIONS
