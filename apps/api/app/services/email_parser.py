import base64
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import getaddresses, parseaddr
from typing import Any

import bleach

ALLOWED_TAGS = set(bleach.sanitizer.ALLOWED_TAGS).union(
    {"p", "br", "div", "span", "table", "thead", "tbody", "tr", "td", "th", "img"}
)
ALLOWED_ATTRIBUTES = {"a": ["href", "title"], "img": ["src", "alt"], "*": ["class"]}
MIME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*$")


def safe_attachment_filename(value: str) -> str:
    cleaned = "".join(character for character in value if character >= " " and character not in {'"', "\\"})
    cleaned = cleaned.replace("/", "_").strip(" .")
    return cleaned[:255] or "attachment"


def safe_mime_type(value: str) -> str:
    normalized = value.strip().lower()[:255]
    return normalized if MIME_PATTERN.fullmatch(normalized) else "application/octet-stream"


@dataclass
class ParsedAttachment:
    provider_attachment_id: str
    filename: str
    mime_type: str
    size_bytes: int


@dataclass
class ParsedMessage:
    provider_message_id: str
    provider_thread_id: str
    internet_message_id: str | None
    in_reply_to: str | None
    references_header: str | None
    sender_name: str | None
    sender_email: str | None
    recipient_emails: list[str]
    cc_emails: list[str]
    subject: str
    text_body: str | None
    html_body: str | None
    received_at: datetime
    unread: bool
    snippet: str
    raw_headers: dict[str, str]
    attachments: list[ParsedAttachment] = field(default_factory=list)


def _decode(data: str | None) -> str:
    if not data:
        return ""
    try:
        return base64.urlsafe_b64decode(data + "===").decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def _walk_parts(part: dict[str, Any], texts: list[str], htmls: list[str], attachments: list[ParsedAttachment]) -> None:
    mime_type = part.get("mimeType", "")
    body = part.get("body", {})
    filename = part.get("filename", "")
    attachment_id = body.get("attachmentId")
    if filename and attachment_id:
        attachments.append(
            ParsedAttachment(
                provider_attachment_id=attachment_id,
                filename=safe_attachment_filename(filename),
                mime_type=safe_mime_type(mime_type),
                size_bytes=int(body.get("size", 0)),
            )
        )
    elif mime_type == "text/plain":
        value = _decode(body.get("data"))
        if value:
            texts.append(value)
    elif mime_type == "text/html":
        value = _decode(body.get("data"))
        if value:
            htmls.append(value)
    for child in part.get("parts", []):
        _walk_parts(child, texts, htmls, attachments)


def parse_gmail_message(message: dict[str, Any]) -> ParsedMessage:
    payload = message.get("payload") or {}
    headers = {
        item.get("name", "").lower(): item.get("value", "")
        for item in payload.get("headers", [])
        if item.get("name")
    }
    texts: list[str] = []
    htmls: list[str] = []
    attachments: list[ParsedAttachment] = []
    _walk_parts(payload, texts, htmls, attachments)
    sender_name, sender_email = parseaddr(headers.get("from", ""))
    recipients = [address for _, address in getaddresses([headers.get("to", "")]) if address]
    cc = [address for _, address in getaddresses([headers.get("cc", "")]) if address]
    timestamp = datetime.fromtimestamp(int(message.get("internalDate", "0")) / 1000, UTC)
    sanitized_html = bleach.clean(
        "\n".join(htmls),
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    ) if htmls else None
    return ParsedMessage(
        provider_message_id=message["id"],
        provider_thread_id=message.get("threadId", ""),
        internet_message_id=headers.get("message-id") or None,
        in_reply_to=headers.get("in-reply-to") or None,
        references_header=headers.get("references") or None,
        sender_name=sender_name or None,
        sender_email=sender_email or None,
        recipient_emails=recipients,
        cc_emails=cc,
        subject=headers.get("subject", ""),
        text_body="\n".join(texts) or None,
        html_body=sanitized_html,
        received_at=timestamp,
        unread="UNREAD" in message.get("labelIds", []),
        snippet=message.get("snippet", ""),
        raw_headers=headers,
        attachments=attachments,
    )
