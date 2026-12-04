"""Post queued videos through an official API route, one per account per run.

Queue layout (default root /mnt/project-files/queue, override with RV_QUEUE):

  accounts.json                 {"ddod": {"upload_post_user": "...", "platforms": ["tiktok", "youtube"]}, ...}
  <account>/<name>.mp4          the video
  <account>/<name>.json         {"title": ..., "description": ..., "tiktok_caption": ..., "edit_style": ...}
  posted.jsonl                  one line per post attempt (the log that the reports read)

Files are posted oldest name first. A posted video moves to <account>/posted/.

accounts.json maps each account to its targets, for example
  {"ddod": {"targets": [{"backend": "youtube", "channel": "ddod"}, {"backend": "tiktok-inbox", "user": "ddod"}]},
   "rankvault": {"targets": [{"backend": "youtube", "channel": "rankvault"}]}}

Backends (all official APIs):
  youtube        YouTube Data API videos.insert, OAuth refresh token per channel
  tiktok-inbox   TikTok Content Posting API, upload to the creator's inbox as a draft (they tap Post)
  upload-post    Upload-Post API (the route in use since Dec 3 2026). Key in .credentials/upload-post.json.
  dry-run        logs what would be posted; used by tests.

OAuth tokens live in CREDS (default /mnt/project-files/.credentials, override with RV_CREDS):
  google-client.json, youtube-<channel>.json, tiktok-client.json, tiktok-<user>.json
Scheduled runs read and refresh them there, so nobody has to sign in again.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

QUEUE = Path(os.environ.get("RV_QUEUE", "/mnt/project-files/queue"))
CREDS = Path(os.environ.get("RV_CREDS", "/mnt/project-files/.credentials"))
UPLOAD_POST_URL = "https://api.upload-post.com/api/upload"


@dataclass
class Item:
    account: str
    video: Path
    meta: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.video.stem


def load_accounts(root: Path = QUEUE) -> dict:
    return json.loads((root / "accounts.json").read_text())


def pending(account: str, root: Path = QUEUE) -> list[Item]:
    d = root / account
    items = []
    for v in sorted(d.glob("*.mp4")):
        meta_path = v.with_suffix(".json")
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        items.append(Item(account, v, meta))
    return items


def _form(item: Item, platforms: list[str], user: str) -> list[tuple[str, str]]:
    m = item.meta
    title = m.get("title") or item.name.replace("-", " ")
    fields = [("user", user), ("title", title)]
    fields += [("platform[]", p) for p in platforms]
    if "youtube" in platforms:
        fields += [("description", m.get("description", "")),
                   ("privacyStatus", "public"),
                   ("categoryId", m.get("youtube_category", "15"))]  # 15 = Pets & Animals
    if "tiktok" in platforms:
        # Upload-Post uses `title` as the TikTok caption, so send the TikTok caption explicitly.
        fields += [("tiktok_title", m.get("tiktok_caption", title)),
                   ("privacy_level", "PUBLIC_TO_EVERYONE")]
    return fields


def post_upload_post(item: Item, cfg: dict) -> dict:
    import requests

    key = os.environ.get("UPLOAD_POST_API_KEY")
    if not key and (CREDS / "upload-post.json").exists():
        key = _creds("upload-post.json")["api_key"]
    if not key:
        raise RuntimeError("no Upload-Post API key (UPLOAD_POST_API_KEY or .credentials/upload-post.json)")
    with item.video.open("rb") as fh:
        r = requests.post(
            UPLOAD_POST_URL,
            headers={"Authorization": f"Apikey {key}", "Idempotency-Key": f"{item.account}-{item.name}"},
            data=_form(item, cfg["platforms"], cfg["upload_post_user"]),
            files={"video": (item.video.name, fh, "video/mp4")},
            timeout=600,
        )
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
    if r.status_code >= 400:
        raise RuntimeError(f"Upload-Post {r.status_code}: {body}")
    return body


def _creds(name: str) -> dict:
    return json.loads((CREDS / name).read_text())


def _save_creds(name: str, data: dict) -> None:
    CREDS.mkdir(parents=True, exist_ok=True)
    path = CREDS / name
    path.write_text(json.dumps(data, indent=1))
    path.chmod(0o600)


# ---------- YouTube Data API ----------

def youtube_access_token(channel: str) -> str:
    import requests

    client, tok = _creds("google-client.json"), _creds(f"youtube-{channel}.json")
    r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
        "client_id": client["client_id"], "client_secret": client["client_secret"],
        "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


def post_youtube(item: Item, target: dict) -> dict:
    import requests

    m = item.meta
    token = youtube_access_token(target["channel"])
    body = {"snippet": {"title": (m.get("title") or item.name)[:100], "description": m.get("description", ""),
                        "categoryId": m.get("youtube_category", "15")},  # 15 = Pets & Animals
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    size = item.video.stat().st_size
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {token}", "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(size)}, json=body, timeout=60)
    init.raise_for_status()
    with item.video.open("rb") as fh:
        up = requests.put(init.headers["Location"], data=fh, timeout=1800,
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"})
    up.raise_for_status()
    v = up.json()
    return {"youtube_id": v["id"], "url": f"https://youtube.com/shorts/{v['id']}",
            "privacy": v.get("status", {}).get("privacyStatus")}


# ---------- TikTok Content Posting API (inbox drafts) ----------

TIKTOK = "https://open.tiktokapis.com/v2"


def tiktok_access_token(user: str) -> str:
    import requests

    client, tok = _creds("tiktok-client.json"), _creds(f"tiktok-{user}.json")
    r = requests.post(f"{TIKTOK}/oauth/token/", timeout=60, data={
        "client_key": client["client_key"], "client_secret": client["client_secret"],
        "grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
    r.raise_for_status()
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"TikTok token refresh failed: {data}")
    tok["refresh_token"] = data.get("refresh_token", tok["refresh_token"])  # TikTok may rotate it
    _save_creds(f"tiktok-{user}.json", tok)
    return data["access_token"]


CHUNK = 10 * 1024 * 1024


def tiktok_chunks(size: int, chunk: int = CHUNK) -> list[tuple[int, int]]:
    """Byte ranges per TikTok's rules: chunks of `chunk` bytes, the last one absorbs the remainder."""
    if size <= chunk:
        return [(0, size - 1)]
    n = size // chunk
    return [(i * chunk, (size - 1) if i == n - 1 else (i + 1) * chunk - 1) for i in range(n)]


def post_tiktok_inbox(item: Item, target: dict) -> dict:
    import requests

    token = tiktok_access_token(target["user"])
    size = item.video.stat().st_size
    ranges = tiktok_chunks(size)
    chunk = ranges[0][1] + 1
    r = requests.post(f"{TIKTOK}/post/publish/inbox/video/init/", timeout=60,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                      json={"source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                            "chunk_size": chunk, "total_chunk_count": len(ranges)}})
    data = r.json()
    if r.status_code >= 400 or data.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok init {r.status_code}: {data}")
    url = data["data"]["upload_url"]
    with item.video.open("rb") as fh:
        for a, b in ranges:
            fh.seek(a)
            up = requests.put(url, data=fh.read(b - a + 1), timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Range": f"bytes {a}-{b}/{size}"})
            if up.status_code >= 400:
                raise RuntimeError(f"TikTok upload {up.status_code}: {up.text[:300]}")
    # The caption can't be sent with inbox uploads; it goes in the log so it's ready to paste.
    return {"publish_id": data["data"]["publish_id"], "caption": item.meta.get("tiktok_caption", "")}


# ---------- Upload-Post (route in use) ----------

def post_upload_post_target(item: Item, target: dict) -> dict:
    return post_upload_post(item, {"platforms": target["platforms"], "upload_post_user": target["user"]})


BACKENDS = {
    "youtube": post_youtube,
    "tiktok-inbox": post_tiktok_inbox,
    "upload-post": post_upload_post_target,
    "dry-run": lambda item, target: {"dry_run": True, "target": target, "title": item.meta.get("title")},
}


def post_next(account: str, root: Path = QUEUE, dry_run: bool = False, check=None) -> dict | None:
    """Post the oldest queued video for `account` to each of its targets.

    Returns the log record, or None if the queue is empty. A target that already succeeded for this
    video (per posted.jsonl) is skipped, so a run that failed halfway can simply be retried.
    `check(path)` is the quality gate; a video that fails it moves to <account>/rejected/.
    """
    targets = load_accounts(root)[account]["targets"]
    items = pending(account, root)
    if not items:
        return None
    item = items[0]
    if check is not None:
        problems = check(item.video)
        if problems:
            bad = root / account / "rejected"
            bad.mkdir(exist_ok=True)
            for p in (item.video, item.video.with_suffix(".json")):
                if p.exists():
                    shutil.move(str(p), bad / p.name)
            _log(root, {"account": account, "video": item.name, "ok": False, "rejected": problems})
            raise RuntimeError(f"{item.name} failed the quality check: {problems}")
    done_before = _succeeded(root, account, item.name)
    rec = {"account": account, "video": item.name, "edit_style": item.meta.get("edit_style", "light"),
           "results": {}}
    for t in targets:
        key = f"{t['backend']}:{t.get('channel') or t.get('user')}"
        if key in done_before:
            continue
        try:
            rec["results"][key] = BACKENDS["dry-run" if dry_run else t["backend"]](item, t)
        except Exception as e:
            rec["results"][key] = {"error": str(e)}
    rec["ok"] = all("error" not in r for r in rec["results"].values())
    _log(root, rec)
    if rec["ok"] and not dry_run:
        done = root / account / "posted"
        done.mkdir(exist_ok=True)
        for p in (item.video, item.video.with_suffix(".json")):
            if p.exists():
                shutil.move(str(p), done / p.name)
    if not rec["ok"]:
        raise RuntimeError(json.dumps(rec["results"]))
    return rec


def _log(root: Path, rec: dict) -> None:
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **rec}
    with (root / "posted.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")


def _succeeded(root: Path, account: str, name: str) -> set[str]:
    log = root / "posted.jsonl"
    keys: set[str] = set()
    if log.exists():
        for line in log.read_text().splitlines():
            r = json.loads(line)
            if r.get("account") == account and r.get("video") == name:
                keys |= {k for k, v in r.get("results", {}).items() if "error" not in v and not v.get("dry_run")}
    return keys
