"""The REAL tools. Only the guard calls these; the agent never does."""
from .db import query_db
from .email import send_email
from .errors import ToolError
from .files import read_file
from .slack import post_slack

TOOLS = {"read_file": read_file, "send_email": send_email, "query_db": query_db,
         "post_slack": post_slack}
__all__ = ["TOOLS", "ToolError"]
