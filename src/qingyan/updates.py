"""User-initiated, read-only GitHub downloads. No inference data enters this module."""

import re
import urllib.request
from dataclasses import dataclass
from io import BytesIO
from urllib.parse import urlsplit

from .model import digest
from .packs import APP, MAX_SIZE, envelope, valid_id, version

BASE = "https://github.com/fengzi5422/Qingyan/releases"
FEED = "https://raw.githubusercontent.com/fengzi5422/Qingyan/main/updates/stable.txt"


@dataclass(frozen=True)
class Feed:
    release: str
    name: str
    size: int
    sha: str
    tag: str
    minimum: str

    @property
    def upgrade(self):
        return version(self.release) > version(APP)

    @property
    def compatible(self):
        return version(self.minimum) <= version(APP)

    @property
    def url(self):
        return f"{BASE}/download/{self.tag}/{self.name}.qymodel"


def parse(raw):
    stream = BytesIO(raw)
    _, fields = envelope(stream)
    magic, app, name, count, sha, tag, minimum = fields
    version(app)
    version(minimum)
    valid_id(name)
    if magic != "QYF1" or stream.read(1) or tag not in ("v" + app, "models-" + name):
        raise ValueError("无效的发布清单")
    if not 0 < int(count) <= MAX_SIZE or not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("无效的下载参数")
    return Feed(app, name, int(count), sha, tag, minimum)


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or dest.hostname not in {
            "github.com",
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "raw.githubusercontent.com",
            "github-releases.githubusercontent.com",
        }:
            raise ValueError("不支持的下载来源")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, start):
    req = urllib.request.Request(
        url, headers={"User-Agent": "Qingyan-Updater", "Accept-Encoding": "identity"}
    )
    if start:
        req.add_header("Range", f"bytes={start}-")
    return urllib.request.build_opener(GitHubRedirect()).open(req, timeout=25)


def check():
    with fetch(FEED, 0) as response:
        return parse(response.read(2049))


def download(store, feed, progress=lambda _: None, cancelled=lambda: False):
    if not feed.compatible:
        raise ValueError("请先升级应用")
    store.root.mkdir(parents=True, exist_ok=True)
    part = store.root / (feed.sha + ".part")
    start = part.stat().st_size if part.exists() else 0
    if start > feed.size:
        part.unlink()
        start = 0
    if start < feed.size:
        with fetch(feed.url, start) as response:
            if response.status == 200:
                start = 0
            elif (
                response.status != 206
                or response.headers.get("Content-Range")
                != f"bytes {start}-{feed.size - 1}/{feed.size}"
            ):
                raise ValueError("下载范围不符")
            with part.open("ab" if start else "wb") as out:
                while start < feed.size:
                    if cancelled():
                        raise InterruptedError()
                    block = response.read(min(262144, feed.size - start))
                    if not block:
                        raise ValueError("下载中断")
                    out.write(block)
                    start += len(block)
                    progress(start * 100 // feed.size)
                if response.read(1):
                    raise ValueError("文件大小不符")
    if digest(part) != feed.sha:
        part.unlink()
        raise ValueError("下载校验失败")
    with part.open("rb") as source:
        result = store.install(source)
    part.unlink()
    return result
