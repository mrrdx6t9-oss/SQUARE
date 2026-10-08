import json
import os

import requests

BASE = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
NAME = "square_memory.bin"
TIMEOUT = 15


class DriveError(Exception):
    """kind is one of: offline, auth, permission, api, limit, other"""

    def __init__(self, kind, detail=""):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


def _call(method, url, token, **kwargs):
    headers = {"Authorization": f"Bearer {token}"}
    headers.update(kwargs.pop("headers", {}))
    try:
        r = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as e:
        raise DriveError("offline", str(e))
    if r.status_code in (200, 201, 204):
        return r
    text = r.text[:400]
    low = text.lower()
    if r.status_code == 401:
        raise DriveError("auth", text)
    if r.status_code == 429:
        raise DriveError("limit", text)
    if r.status_code == 403:
        if "accessnotconfigured" in low or "has not been used" in low or "service_disabled" in low:
            raise DriveError("api", text)
        if "ratelimit" in low or "quota" in low:
            raise DriveError("limit", text)
        raise DriveError("permission", text)
    raise DriveError("other", f"{r.status_code} {text}")


def find(token):
    """Returns info about our memory file in the app folder, or None."""
    r = _call("GET", BASE, token, params={
        "spaces": "appDataFolder",
        "q": f"name = '{NAME}' and trashed = false",
        "fields": "files(id,name,size,modifiedTime)",
        "pageSize": 5,
    })
    files = r.json().get("files", [])
    return files[0] if files else None


def download(token):
    f = find(token)
    if not f:
        return None
    r = _call("GET", f"{BASE}/{f['id']}", token, params={"alt": "media"})
    return r.content


def _multipart(metadata, content):
    boundary = "square" + os.urandom(8).hex()
    head = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n--{boundary}\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode("utf-8")
    tail = f"\r\n--{boundary}--".encode("utf-8")
    return head + content + tail, f"multipart/related; boundary={boundary}"


def upload(token, data):
    f = find(token)
    if f:
        _call("PATCH", f"{UPLOAD}/{f['id']}", token, params={"uploadType": "media"},
              data=data, headers={"Content-Type": "application/octet-stream"})
    else:
        body, ctype = _multipart({"name": NAME, "parents": ["appDataFolder"]}, data)
        _call("POST", UPLOAD, token, params={"uploadType": "multipart"},
              data=body, headers={"Content-Type": ctype})


def delete(token):
    f = find(token)
    if f:
        _call("DELETE", f"{BASE}/{f['id']}", token)
        return True
    return False