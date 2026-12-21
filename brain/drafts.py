"""One-shot local writing. The model supplies prose only, never paths or commands."""
import asyncio
import json
import re

import app_access
from config import config
from .folder_intent import folder_name
from .local_llm import generate_local
from .nlu import excludes_execution

DRAFT = re.compile(
    r"^(?:write|draft|generate|compose|prepare|create) (.{1,1500}?)"
    r",? (?:and then|and|then) save (?:it |this |the result )?as (.+)$", re.I)
DESTINATION = re.compile(
    r'(?:"([^"]+)"|([\w][\w .-]{0,100}?))(?: (?:in|on) (?:my |the )?(Desktop|Documents|Downloads))?[.!?]?', re.I)


async def prepare(match, executor):
    """Return a message and an optional plan. No external provider fallback."""
    prompt, target = match.groups()
    dest = DESTINATION.fullmatch(target)
    name = folder_name(dest[1] or dest[2]) if dest else None
    if (not dest or not name or excludes_execution(match[0])
            or re.search(r"\b(?:then|and|in|on|unless|if|except|but)\b", name, re.I)
            or ("." in name and not name.lower().endswith((".md", ".txt")))):
        return "Choose a simple new .txt or .md filename in Desktop, Documents or Downloads.", None
    if not name.lower().endswith((".md", ".txt")):
        name += ".txt"
    path = (dest[3] or "Documents").title() + "/" + name
    if not app_access.allowed("files"):
        return app_access.denial("files"), None
    if not config.LOCAL_LLM_ENABLED or not app_access.allowed("local_ai"):
        return "Enable Local Ollama and install the local model to draft a document. No file was written.", None
    if not executor:
        return "File tools are unavailable. No file was written.", None
    valid, destination, error = await asyncio.to_thread(executor.file._resolve_and_validate_path, path)
    if not valid:
        return error or "Choose another destination.", None
    if destination.exists():
        return "That name is already in use. Choose a different name to keep the original.", None
    try:
        result = await generate_local("Write " + prompt + ". Produce the actual, complete requested content. "
                                      "Do not repeat the request or merely give it a title. Be concise. "
                                      "Use [placeholders] for missing event details. Never invent a name, place, "
                                      "date, meeting time or contact information.", {
            "system_instruction": "Write the requested standalone document in the user's language. "
            "Return only the finished prose in the document field. Never include analysis, tool calls, "
            "actions, invented live information, or claims to have sent or saved anything.",
            "response_mime_type": "application/json",
            "response_schema": {"type": "object", "properties": {"document": {"type": "string"}},
                                "required": ["document"]},
        })
        content = json.loads(result.text)["document"]
        if (not isinstance(content, str) or not content.strip() or len(content) > 16000 or "\x00" in content
                or content.strip().casefold().rstrip(".!?") == prompt.casefold().rstrip(".!?")):
            raise ValueError
    except Exception:
        return "Local AI couldn't produce the draft. Check Ollama or try a shorter request. No file was written.", None
    return "Prepared a local draft.", {"understood": True, "action": "file_create",
                                        "parameters": {"path": path, "content": content.strip()}}
