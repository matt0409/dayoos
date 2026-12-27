"""Conversation storage for Dayo AI (Phase 17).

One JSON file per conversation under the data home
(``~/.local/share/dayoos-ai/conversations/``, directory mode
0700). Conversations may contain private text/attachments'
names, so the store never leaves the user's data directory and
exports only on explicit request.
"""

import json
import re
import time
import uuid
from pathlib import Path

from . import config as _cfg

_ID_RE = re.compile(r"^[0-9a-f]{12}$")


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _title_from(text):
    text = " ".join((text or "").split())
    return text[:60] + ("…" if len(text) > 60 else "") or "New conversation"


class ConversationStore:
    def __init__(self, data_dir=None):
        self.dir = Path(data_dir) if data_dir else (
            _cfg.data_home() / "conversations")

    def _path(self, cid):
        if not _ID_RE.match(cid or ""):
            raise ValueError(f"invalid conversation id: {cid!r}")
        return self.dir / f"{cid}.json"

    def _ensure(self):
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os_chmod = __import__("os").chmod
            os_chmod(self.dir, 0o700)
        except OSError:
            pass

    def create(self):
        self._ensure()
        cid = uuid.uuid4().hex[:12]
        conv = {"id": cid, "title": "New conversation",
                "created": _now(), "updated": _now(), "messages": []}
        self.save(conv)
        return conv

    def save(self, conv):
        self._ensure()
        conv["updated"] = _now()
        path = self._path(conv["id"])
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(conv, indent=2, ensure_ascii=False))
        tmp.replace(path)

    def load(self, cid):
        path = self._path(cid)
        return json.loads(path.read_text())

    def exists(self, cid):
        try:
            return self._path(cid).is_file()
        except ValueError:
            return False

    def list_summaries(self):
        if not self.dir.is_dir():
            return []
        out = []
        for path in self.dir.glob("*.json"):
            try:
                conv = json.loads(path.read_text())
            except Exception:  # noqa: BLE001
                continue
            out.append({
                "id": conv.get("id", path.stem),
                "title": conv.get("title", "Untitled"),
                "updated": conv.get("updated", ""),
                "created": conv.get("created", ""),
                "message_count": len(conv.get("messages", [])),
            })
        out.sort(key=lambda c: (c["updated"], c["id"]), reverse=True)
        return out

    def append(self, conv, role, content, provider=None, model=None,
               source_kind=None, attachments=None):
        msg = {"role": role, "content": content, "ts": _now()}
        if provider:
            msg["provider"] = provider
        if model:
            msg["model"] = model
        if source_kind:
            msg["source_kind"] = source_kind
        if attachments:
            msg["attachments"] = list(attachments)
        conv["messages"].append(msg)
        if role == "user" and len(conv["messages"]) == 1:
            conv["title"] = _title_from(content)
        return msg

    def delete(self, cid):
        path = self._path(cid)
        if path.is_file():
            path.unlink()
            return True
        return False

    def delete_all(self):
        count = 0
        if self.dir.is_dir():
            for path in self.dir.glob("*.json"):
                path.unlink()
                count += 1
        return count

    def search(self, query):
        """Case-insensitive substring search over titles+messages."""
        q = (query or "").strip().lower()
        if not q:
            return []
        results = []
        for summary in self.list_summaries():
            try:
                conv = self.load(summary["id"])
            except Exception:  # noqa: BLE001
                continue
            snippet = ""
            if q in summary["title"].lower():
                snippet = summary["title"]
            else:
                for msg in conv.get("messages", []):
                    text = msg.get("content", "")
                    idx = text.lower().find(q)
                    if idx >= 0:
                        start = max(0, idx - 40)
                        snippet = ("…" if start else "") + \
                            text[start:idx + len(q) + 40].replace("\n", " ")
                        break
            if snippet:
                results.append({**summary, "snippet": snippet})
        return results

    def export_markdown(self, conv):
        lines = [f"# {conv.get('title', 'Conversation')}", ""]
        lines.append(f"Exported from Dayo AI · "
                     f"{conv.get('created', '')} → "
                     f"{conv.get('updated', '')}")
        lines.append("")
        for msg in conv.get("messages", []):
            who = "You" if msg["role"] == "user" else "Dayo AI"
            meta = ""
            if msg.get("provider"):
                meta = f" ({msg['provider']}"
                if msg.get("model"):
                    meta += f" · {msg['model']}"
                meta += ")"
            lines.append(f"## {who}{meta} — {msg.get('ts', '')}")
            lines.append("")
            lines.append(msg.get("content", ""))
            if msg.get("attachments"):
                lines.append("")
                lines.append("_Attachments: " +
                             ", ".join(msg["attachments"]) + "_")
            lines.append("")
        return "\n".join(lines)

    def apply_retention(self, retention="keep_all", max_conversations=0,
                        max_age_days=0):
        """Delete old conversations per privacy settings.

        retention: 'keep_all' | 'last_n' | 'age_days'. Returns the
        number deleted. Never deletes the most recent conversation
        when applying 'last_n' with n>=1 semantics (n=0 handled by
        keep_all)."""
        if retention == "keep_all":
            return 0
        summaries = self.list_summaries()
        deleted = 0
        if retention == "last_n" and max_conversations and \
                max_conversations > 0:
            for summary in summaries[max_conversations:]:
                if self.delete(summary["id"]):
                    deleted += 1
        elif retention == "age_days" and max_age_days and \
                max_age_days > 0:
            cutoff = time.time() - max_age_days * 86400
            for summary in summaries:
                try:
                    upd = time.strptime(summary["updated"],
                                        "%Y-%m-%dT%H:%M:%SZ")
                    ts = time.mktime(time.gmtime(
                        *upd[:6])) if False else _epoch(summary["updated"])
                except Exception:  # noqa: BLE001
                    continue
                if ts < cutoff and self.delete(summary["id"]):
                    deleted += 1
        return deleted


def _epoch(stamp):
    import calendar
    parsed = time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    return calendar.timegm(parsed)
