"""Recipient-aware notification preview, with no transport side effects."""
import re

WECHAT_ACTION = "script.wechat_notify"
PREFIX = {"critical": "🚨", "warning": "⚠️", "success": "✅", "normal": ""}


def plain_lines(value):
    """Equivalent visible line breaks to the WeChat script."""
    return re.sub(r"\r\n|\r|\n|\u2028", "\n",
                  re.sub(r"\s*<br\s*/?>\s*", "\n", str(value or "").strip(), flags=re.I))


def preview_text(brief, recipient):
    body = brief["message"]
    title = str(brief.get("title") or "").strip()
    channel = recipient.get("channel")
    if channel == "entity":
        return (title + "\n\n" if recipient.get("include_title", True) and title else "") + body
    if channel not in ("script", "action"):
        return body
    extra = recipient.get("notification_data", {})
    message_field = recipient.get("message_field", "message")
    title_field = recipient.get("title_field", "title")
    if recipient.get("notification_action") == WECHAT_ACTION and message_field == "message":
        if title_field != "title":
            title = str(extra.get("title") or "").strip()
        prefix = PREFIX.get(extra.get("level") or "normal", "")
        heading = prefix + "【" + title + "】" if title else prefix
        tip = plain_lines(extra.get("advice"))
        return (heading + "\n\n" if heading else "") + plain_lines(body) + ("\n\n" + tip if tip else "")
    # Generic transports have no universal rendering contract.
    return (title + "\n\n" if title_field and title else "") + body
