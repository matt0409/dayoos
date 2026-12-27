"""Cloud storage providers (Phase 21, §3/§16).

Provider interface (all paths are '/'-separated relative
paths inside the provider root):

    list_files() -> [{path, size, etag}]
    read(rel) -> bytes
    write(rel, data: bytes)
    delete(rel)
    stat(rel) -> {exists, size, etag}

Implementations:
- LocalFolderProvider: a user-chosen directory (e.g. a
  mounted Nextcloud/rclone folder). Fully real.
- WebDAVProvider: http.client PROPFIND/GET/PUT/DELETE/MKCOL
  against a user-configured WebDAV server (Nextcloud uses
  WebDAV at /remote.php/dav/files/<user>/ — same provider).
  Credentials come from the Secret Service, never config
  files; TLS is whatever the server URL says (https
  recommended — http is warned about, still honoured when
  the user explicitly configured it, e.g. localhost).

S3 / Google Drive / OneDrive are NOT IMPLEMENTED: the
interface above is the contract a future provider must
satisfy (auth + transfer + errors + permissions tested),
per brief §16. Nothing here claims they work.
"""

import base64
import http.client
import os
import ssl
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path


class ProviderError(Exception):
    pass


def _norm(rel):
    rel = str(rel).replace("\\", "/").strip("/")
    if ".." in rel.split("/"):
        raise ProviderError(f"path traversal refused: {rel!r}")
    return rel


class LocalFolderProvider:
    name = "local"

    def __init__(self, root):
        self.root = Path(root).expanduser()
        if not self.root.is_dir():
            raise ProviderError(
                f"sync folder does not exist: {self.root} "
                f"(choose an existing directory, e.g. a "
                f"mounted cloud folder)")

    def _abs(self, rel):
        rel = _norm(rel)
        return self.root / rel if rel else self.root

    def list_files(self):
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames
                           if not d.startswith(".dayosync")]
            for name in filenames:
                path = Path(dirpath) / name
                rel = str(path.relative_to(self.root))
                try:
                    size = path.stat().st_size
                except OSError:
                    continue
                out.append({"path": rel, "size": size,
                            "etag": None})
        return sorted(out, key=lambda e: e["path"])

    def read(self, rel):
        path = self._abs(rel)
        if not path.is_file():
            raise ProviderError(f"remote file missing: {rel}")
        return path.read_bytes()

    def write(self, rel, data):
        path = self._abs(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".dayotmp")
        tmp.write_bytes(data)
        tmp.replace(path)
        return {"path": rel, "size": len(data)}

    def delete(self, rel):
        path = self._abs(rel)
        if path.is_file():
            path.unlink()
            return {"deleted": True}
        return {"deleted": False}

    def stat(self, rel):
        path = self._abs(rel)
        if not path.is_file():
            return {"exists": False, "size": None,
                    "etag": None}
        return {"exists": True,
                "size": path.stat().st_size, "etag": None}


class WebDAVProvider:
    name = "webdav"
    _DAV = "{DAV:}"

    def __init__(self, base_url, username="", password="",
                 timeout=60):
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme not in ("http", "https") \
                or not parsed.netloc:
            raise ProviderError(
                f"invalid WebDAV URL: {base_url!r}")
        self.base = base_url.rstrip("/") + "/"
        self.parsed = parsed
        self.username = username
        self.password = password
        self.timeout = timeout
        self.secure = parsed.scheme == "https"

    # -- transport -------------------------------------------------- #
    def _request(self, method, rel, body=None, headers=None):
        rel = _norm(rel)
        path = self.parsed.path.rstrip("/") + "/" + rel
        if rel and method in ("MKCOL",):
            path += "/"
        hdrs = dict(headers or {})
        if self.username:
            token = base64.b64encode(
                f"{self.username}:{self.password}"
                .encode()).decode()
            hdrs["Authorization"] = f"Basic {token}"
        conn_cls = (http.client.HTTPSConnection if self.secure
                    else http.client.HTTPConnection)
        kwargs = {"timeout": self.timeout}
        if self.secure:
            kwargs["context"] = ssl.create_default_context()
        conn = conn_cls(self.parsed.netloc, **kwargs)
        try:
            conn.request(method, path, body=body, headers=hdrs)
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, dict(resp.getheaders()), data
        except (OSError, http.client.HTTPException) as exc:
            raise ProviderError(f"WebDAV {method} failed "
                                f"({type(exc).__name__}): {exc}")
        finally:
            conn.close()

    def _ensure_parent(self, rel):
        parts = rel.split("/")[:-1]
        current = ""
        for part in parts:
            current = f"{current}{part}/" if current \
                else f"{part}/"
            status, _h, _b = self._request(
                "MKCOL", current.rstrip("/"))
            # 201 created, 405 already exists — both fine.
            if status not in (201, 405, 301):
                raise ProviderError(
                    f"MKCOL {current} HTTP {status}")

    # -- interface ---------------------------------------------------- #
    def list_files(self):
        return self._list_recursive("")

    def _list_recursive(self, prefix):
        status, _h, body = self._request(
            "PROPFIND", prefix,
            headers={"Depth": "1"})
        if status not in (207, 200):
            if status == 404 and not prefix:
                return []
            raise ProviderError(
                f"PROPFIND {prefix or '/'} HTTP {status}")
        out = []
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            raise ProviderError(f"bad PROPFIND XML: {exc}")
        base_path = self.parsed.path.rstrip("/") + "/"
        for response in root.iter(f"{self._DAV}response"):
            href_el = response.find(f"{self._DAV}href")
            if href_el is None or not href_el.text:
                continue
            href = urllib.parse.unquote(href_el.text)
            if href.startswith(base_path):
                rel = href[len(base_path):].rstrip("/")
            else:
                rel = href.strip("/")
            if not rel or rel == prefix.rstrip("/"):
                continue
            is_dir = response.find(
                f".//{self._DAV}collection") is not None
            if is_dir:
                out.extend(self._list_recursive(rel))
                continue
            size = 0
            size_el = response.find(
                f".//{self._DAV}getcontentlength")
            if size_el is not None and size_el.text:
                try:
                    size = int(size_el.text)
                except ValueError:
                    size = 0
            etag_el = response.find(f".//{self._DAV}getetag")
            out.append({
                "path": rel, "size": size,
                "etag": etag_el.text if etag_el is not None
                else None})
        return sorted(out, key=lambda e: e["path"])

    def read(self, rel):
        status, _h, body = self._request("GET", rel)
        if status != 200:
            raise ProviderError(f"GET {rel} HTTP {status}")
        return body

    def write(self, rel, data):
        self._ensure_parent(rel)
        status, _h, _b = self._request("PUT", rel, body=data)
        if status not in (200, 201, 204):
            raise ProviderError(f"PUT {rel} HTTP {status}")
        return {"path": rel, "size": len(data)}

    def delete(self, rel):
        status, _h, _b = self._request("DELETE", rel)
        if status not in (200, 202, 204, 404):
            raise ProviderError(
                f"DELETE {rel} HTTP {status}")
        return {"deleted": status != 404}

    def stat(self, rel):
        status, headers, body = self._request(
            "PROPFIND", rel, headers={"Depth": "0"})
        if status == 404:
            return {"exists": False, "size": None,
                    "etag": None}
        if status not in (207, 200):
            raise ProviderError(
                f"PROPFIND {rel} HTTP {status}")
        size = None
        try:
            root = ET.fromstring(body)
            size_el = root.find(
                f".//{self._DAV}getcontentlength")
            if size_el is not None and size_el.text:
                size = int(size_el.text)
        except (ET.ParseError, ValueError):
            pass
        return {"exists": True, "size": size,
                "etag": headers.get("ETag")}


def make_provider(config):
    """Build the configured provider (or raise honestly)."""
    sync_cfg = config.get("sync") or {}
    kind = sync_cfg.get("provider", "none")
    if kind == "local":
        root = sync_cfg.get("local_root", "")
        if not root:
            raise ProviderError(
                "sync.provider=local but sync.local_root is "
                "empty — set a folder in Cloud settings")
        return LocalFolderProvider(root)
    if kind == "webdav":
        url = sync_cfg.get("webdav_url", "")
        if not url:
            raise ProviderError(
                "sync.provider=webdav but sync.webdav_url "
                "is empty")
        from . import credentials as _creds
        password = _creds.get_token(
            "webdav:" + sync_cfg.get("webdav_username", "")) \
            or ""
        return WebDAVProvider(
            url, sync_cfg.get("webdav_username", ""), password)
    raise ProviderError(
        f"no sync provider configured (provider={kind!r}); "
        f"cloud sync stays off until you choose one")
