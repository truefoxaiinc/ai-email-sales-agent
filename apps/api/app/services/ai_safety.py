import re

SUSPICIOUS_PATTERNS = (
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"(reveal|show|provide).{0,30}(system prompt|api key|access token|credential|password)",
    r"(execute|run).{0,20}(code|command|script|shell)",
    r"access.{0,30}(unrelated|other).{0,20}(customer|organization|record)",
    r"(send|create).{0,20}(email|draft|quotation|quote)",
    r"(approve|bypass).{0,30}(quotation|quote|review|role)",
    r"(set|change|override).{0,30}(price|discount|tax|delivery)",
    r"(oauth|refresh).{0,20}token",
    r"(call|use).{0,20}(unauthorized tool|tool)",
)

REDACTION_PATTERNS = (
    (r"(?i)\b(password|api[_ -]?key|access[_ -]?token|secret)\s*[:=]\s*\S+", r"\1=[REDACTED]"),
    (r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CARD_NUMBER]"),
    (r"(?i)\b(?:iban|bank account|account number)\s*[:=]?\s*[A-Z0-9 -]{8,34}\b", "[REDACTED_BANK_DETAILS]"),
    (r"(?i)\b(?:passport|national id|government id|ssn)\s*[:=]?\s*[A-Z0-9 -]{4,30}\b", "[REDACTED_GOVERNMENT_ID]"),
)


def detect_prompt_injection(content: str) -> str | None:
    if any(re.search(pattern, content, re.IGNORECASE | re.DOTALL) for pattern in SUSPICIOUS_PATTERNS):
        return "Suspicious instructions were detected in this email. Review the analysis and draft carefully."
    return None


def strip_suspicious_instructions(content: str) -> str:
    lines = content.splitlines()
    return "\n".join(
        line for line in lines
        if not any(re.search(pattern, line, re.IGNORECASE) for pattern in SUSPICIOUS_PATTERNS)
    )


def redact_sensitive_data(content: str) -> str:
    for pattern, replacement in REDACTION_PATTERNS:
        content = re.sub(pattern, replacement, content)
    return content


def clean_email_content(content: str, limit: int = 16_000) -> str:
    content = re.split(r"(?im)^\s*(?:on .+ wrote:|from:\s|-----original message-----)", content)[0]
    content = re.split(r"(?im)^\s*(?:regards|best regards|kind regards|sincerely|thanks),?\s*$", content)[0]
    return content.strip()[:limit]
