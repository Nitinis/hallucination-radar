"""Fixed tool error messages. They never hold the key or any submitted text."""
from mcp.server.mcpserver.exceptions import ToolError

NO_KEY = "HALRADAR_API_KEY is not set."
DOWN = "Radar backend unreachable. No result."
UNAUTH = "API key rejected. Check HALRADAR_API_KEY."
NOT_ALLOWED = "Not allowed."
NOT_FOUND = "Report not found, or not visible to you."
CONFLICT = "Conflict. Try again."
TOO_LARGE = "Request too large."
BUSY = "Backend busy. Try again."
BACKEND = "Backend error."
NO_PREVIEW = "Preview not found or expired. Run preview_report again."
HASH = "payload_hash does not match the preview."
NEED_YES = "Submit needs the user's explicit yes (user_confirmed=true)."
DECLINED = "The user did not confirm. Nothing was sent."
NO_ELICIT = ("This client cannot ask the user to confirm, and HALRADAR_REQUIRE_ELICITATION=1. "
             "Nothing was sent.")
REDACT = "The claim could not be redacted safely. Nothing was sent."
BAD_REGISTRY = "ecosystem and library name are not valid for a registry lookup."
BAD_CLAIM = "claim must be 1 to 1024 bytes."
SUBMIT_UNSURE = ("No answer from the backend. The report may or may not have been stored. "
                 "Check search_reports before sending again.")
PUBLIC_NEEDS_ASK = ("Public reports need the client to ask the user (elicitation), and this client cannot. "
                    "Use visibility private, or a client that supports it. Nothing was sent.")


def too_big(field: str, cap: int) -> str:
    return f"{field} must be at most {cap} bytes (not characters)."


def fail(message: str) -> ToolError:
    return ToolError(message)
