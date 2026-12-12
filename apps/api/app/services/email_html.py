"""Turns the plain-text emails into a clean HTML email. The plain text is still sent as the
fallback part, so every mail app can read it. Inline styles only: email clients ignore <style>."""

import html
import re

from app.core.config import get_settings

URL = re.compile(r"https?://[^\s<>()]+")
BRAND = "#0e7490"
TEXT = "#0f172a"
MUTED = "#64748b"
LINE = "#e2e8f0"


def _inline(text: str, bold: bool = True) -> str:
    """Escape, then turn links into anchors and 'Total: ...' style amounts into bold."""
    out, last = [], 0
    for m in URL.finditer(text):
        out.append(html.escape(text[last : m.start()]))
        url = m.group(0).rstrip(".,")
        out.append(f'<a href="{html.escape(url)}" style="color:{BRAND}">{html.escape(url)}</a>')
        last = m.start() + len(url)
    out.append(html.escape(text[last:]))
    s = "".join(out)
    return re.sub(r"(ETB [\d,]+(?:\.\d+)?)", r"<strong>\1</strong>", s) if bold else s


def _button(url: str, label: str) -> str:
    return (
        f'<a href="{html.escape(url)}" style="display:inline-block;margin-top:6px;'
        f"background:{BRAND};color:#ffffff;text-decoration:none;font-weight:600;"
        f'font-size:13px;padding:8px 14px;border-radius:6px">{html.escape(label)}</a>'
    )


def render(subject: str, body: str, sender: str) -> str:
    lines = body.splitlines()
    blocks: list[str] = []
    items: list[str] = []

    def flush():
        if items:
            blocks.append(
                '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
                f'style="border:1px solid {LINE};border-radius:8px;margin:4px 0 16px">'
                + "".join(items)
                + "</table>"
            )
            items.clear()

    for i, raw in enumerate(lines):
        line = raw.rstrip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        stripped = line.strip()
        review = re.match(r"^(Review|Approve|Open):\s*(https?://\S+)$", stripped)
        if review and items:  # a link that belongs to the list item above it
            items[-1] = items[-1].replace(
                "</td></tr>", f"<br>{_button(review.group(2), 'Review')}</td></tr>"
            )
            continue
        if stripped.startswith("· ") and items:  # a detail line under the list item above
            items[-1] = items[-1].replace(
                "</td></tr>",
                f'<div style="margin-top:4px;font-size:13px;color:{MUTED}">'
                f"{_inline(stripped[2:], bold=False)}</div></td></tr>",
            )
            continue
        if review:
            flush()
            blocks.append(f"<p>{_button(review.group(2), 'Review')}</p>")
            continue
        if stripped.startswith("- "):
            border = f"border-top:1px solid {LINE};" if items else ""
            items.append(
                f'<tr><td style="{border}padding:10px 14px;font-size:14px;color:{TEXT}">'
                f"{_inline(stripped[2:])}</td></tr>"
            )
            continue
        flush()
        if not stripped:
            continue
        if nxt.startswith("- ") and not stripped.endswith((".", "!", "?")):
            title = stripped.rstrip(":")
            blocks.append(
                f'<p style="margin:18px 0 6px;font-size:12px;font-weight:700;'
                f'letter-spacing:.04em;text-transform:uppercase;color:{MUTED}">'
                f"{_inline(title)}</p>"
            )
        elif stripped.startswith("Total:"):
            blocks.append(
                f'<p style="margin:12px 0;font-size:16px;color:{TEXT}">{_inline(stripped)}</p>'
            )
        else:
            blocks.append(
                f'<p style="margin:0 0 12px;font-size:14px;line-height:1.6;color:{TEXT}">'
                f"{_inline(stripped)}</p>"
            )
    flush()
    app_url = get_settings().public_web_url.rstrip("/")
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:24px 12px">
<tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:12px;border:1px solid {LINE}">
<tr><td style="padding:18px 24px;border-bottom:1px solid {LINE}">
<span style="display:inline-block;width:22px;height:22px;border-radius:6px;background:{BRAND};vertical-align:middle"></span>
<span style="margin-left:8px;font-size:14px;font-weight:600;color:{TEXT};vertical-align:middle">{html.escape(sender)}</span>
</td></tr>
<tr><td style="padding:22px 24px 8px">
<h1 style="margin:0 0 16px;font-size:18px;line-height:1.4;color:{TEXT}">{html.escape(subject)}</h1>
{"".join(blocks)}
</td></tr>
<tr><td style="padding:14px 24px 20px;border-top:1px solid {LINE};font-size:12px;color:{MUTED}">
Sent by the purchasing agent of {html.escape(sender)}. Replies go to the restaurant.
<a href="{html.escape(app_url)}" style="color:{BRAND}">Open the app</a>
</td></tr>
</table></td></tr></table></body></html>"""
