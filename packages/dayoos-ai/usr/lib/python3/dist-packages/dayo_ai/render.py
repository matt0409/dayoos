"""Safe markdown rendering for Dayo AI bubbles (Phase 17).

Model output is UNTRUSTED: everything is HTML-escaped first and
only a small markdown subset is re-introduced (headings, lists,
bold/italic, inline code, fenced code blocks with light syntax
highlighting). Links render as inert spans carrying data-url —
the GUI confirms with the user before anything is opened, so
prompt-injected links can never auto-open or execute.
"""

import html
import re

_KEYWORDS = {
    "python": ("def class return if elif else for while import from as "
               "with try except finally raise lambda pass break "
               "continue and or not in is None True False print len "
               "range self async await yield"),
    "bash": ("if then fi else elif for while do done case esac "
             "function echo cd ls cat grep sed awk exit export local "
             "return shift set"),
    "json": (),
}
_KW_RE = {
    lang: re.compile(r"\b(" + "|".join(re.escape(k) for k in words) +
                     r")\b") if words else None
    for lang, words in _KEYWORDS.items()
}
_TOKEN_RE = re.compile(
    r"(?P<com>#[^\n]*|//[^\n]*)"
    r"|(?P<str>\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
    r"|(?P<num>\b\d+(?:\.\d+)?\b)"
    r"|(?P<word>[A-Za-z_][A-Za-z0-9_]*)")


def _highlight(code, lang):
    """Escape + lightly highlight one code block."""
    lang = (lang or "").lower()
    kw_re = _KW_RE.get(lang) or _KW_RE.get("python")
    out = []
    pos = 0
    for match in _TOKEN_RE.finditer(code):
        if match.start() > pos:
            out.append(html.escape(code[pos:match.start()]))
        kind = match.lastgroup
        text = match.group()
        escaped = html.escape(text)
        if kind == "com":
            out.append(f'<span class="tok-com">{escaped}</span>')
        elif kind == "str":
            out.append(f'<span class="tok-str">{escaped}</span>')
        elif kind == "num":
            out.append(f'<span class="tok-num">{escaped}</span>')
        elif kind == "word" and kw_re and kw_re.fullmatch(text):
            out.append(f'<span class="tok-kw">{escaped}</span>')
        else:
            out.append(escaped)
        pos = match.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)


_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_SAFE_URL = re.compile(r"^(https?://|mailto:)", re.IGNORECASE)


def _inline(escaped_text):
    """Inline markup on already-escaped text (code, bold, italic,
    links). Runs after escaping, so no raw HTML can survive."""
    def _link(match):
        label, url = match.group(1), match.group(2)
        if _SAFE_URL.match(url):
            return (f'<span class="ext-link" data-url="'
                    f'{html.escape(url, quote=True)}">{label}</span>')
        return match.group(0)

    text = _LINK_RE.sub(_link, escaped_text)
    text = re.sub(r"`([^`]+)`", r'<code>\1</code>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<i>\1</i>", text)
    return text


def markdown_to_html(text):
    """Render untrusted markdown to a safe HTML fragment."""
    lines = (text or "").splitlines()
    html_parts = []
    para = []
    in_list = False
    i = 0

    def flush_para():
        if para:
            joined = "<br/>".join(_inline(html.escape(l))
                                  for l in para)
            html_parts.append(f"<p>{joined}</p>")
            para.clear()

    def close_list():
        nonlocal in_list
        if in_list:
            html_parts.append("</ul>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^```([A-Za-z0-9_+-]*)\s*$", line.strip())
        if fence:
            flush_para()
            close_list()
            lang = fence.group(1)
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing fence (or EOF)
            code = "\n".join(code_lines)
            html_parts.append(
                f'<pre class="code" data-lang="{html.escape(lang, quote=True)}">'
                f"{_highlight(code, lang)}</pre>")
            continue
        stripped = line.strip()
        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            flush_para()
            close_list()
            level = min(len(heading.group(1)) + 2, 6)
            html_parts.append(
                f"<h{level}>{_inline(html.escape(heading.group(2)))}</h{level}>")
            i += 1
            continue
        item = re.match(r"^[-*]\s+(.*)$", stripped)
        if item:
            flush_para()
            if not in_list:
                html_parts.append("<ul>")
                in_list = True
            html_parts.append(
                f"<li>{_inline(html.escape(item.group(1)))}</li>")
            i += 1
            continue
        close_list()
        if not stripped:
            flush_para()
        else:
            para.append(line)
        i += 1
    flush_para()
    close_list()
    return "\n".join(html_parts)


def plain_to_html(text):
    """User messages: escaped text with line breaks (no markup)."""
    return "<br/>".join(html.escape(l) for l in (text or "").splitlines())
