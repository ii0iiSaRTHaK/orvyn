from http.server import BaseHTTPRequestHandler
from control_planner import ControlHandler
from llm import ChatHandler


class handler(BaseHTTPRequestHandler):
    timeout = ChatHandler.timeout
    rate_limit = ControlHandler.rate_limit
    process = staticmethod(ControlHandler.process)
    reply = ChatHandler.reply
    log_message = ChatHandler.log_message
    do_GET = ControlHandler.do_GET
    do_POST = ChatHandler.do_POST
    do_OPTIONS = ChatHandler.do_OPTIONS
