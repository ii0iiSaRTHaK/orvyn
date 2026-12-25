"""Vercel entrypoint for Sarvam voice output."""
from http.server import BaseHTTPRequestHandler
from llm import ChatHandler
from speech import SpeechHandler


class handler(BaseHTTPRequestHandler):
    timeout = ChatHandler.timeout
    rate_limit = SpeechHandler.rate_limit
    process = staticmethod(SpeechHandler.process)
    reply = ChatHandler.reply
    log_message = ChatHandler.log_message
    do_GET = SpeechHandler.do_GET
    do_POST = ChatHandler.do_POST
    do_OPTIONS = ChatHandler.do_OPTIONS
