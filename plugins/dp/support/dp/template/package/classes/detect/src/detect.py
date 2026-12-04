"""detect: one catalog item per new version of the CSV file. The item key is "<url>|<sha256>" (catalog.noveltyKey url|sha256).
A run with the state it returned before gives no item while the file is unchanged: that is what makes the pipeline idempotent."""
import hashlib
import urllib.error
import urllib.request

from proc import ProcError, progress

# dryRun = no network: the conformance test at registration and local tests run with it.
FIXTURE = b"id,name\n1,example\n"

CONFIG_SCHEMA = {
    "type": "object",
    "required": ["csvUrl"],
    "properties": {
        "csvUrl": {"type": "string"},
        "state": {"type": ["object", "null"]},
        "dryRun": {"type": "boolean", "default": False},
    },
}
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["key", "url"],
                "properties": {"key": {"type": "string"}, "url": {"type": "string"}, "meta": {"type": "object"}},
            },
        }
    },
}


def spec(_params):
    return {"configSchema": CONFIG_SCHEMA, "outputSchema": OUTPUT_SCHEMA, "protocol": "1.1"}


def _url(params):
    url = params.get("csvUrl")
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ProcError("config_error", "csvUrl must be an http(s) URL")
    return url


def download(url, timeout=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "dp-package"}), timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as e:
        if e.code in (429, 500, 502, 503, 504):
            raise ProcError("transient_error", f"{url} answered {e.code}", retry_after_sec=300) from None
        raise ProcError("config_error", f"{url} answered {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise ProcError("transient_error", f"{url} is not reachable: {e}", retry_after_sec=300) from None


def check(params):
    url = _url(params)
    if not params.get("dryRun"):
        download(url, timeout=20)
    return {"ok": True}


def run(params):
    url = _url(params)
    content = FIXTURE if params.get("dryRun") else download(url)
    progress(f"read {len(content)} bytes")
    sha = hashlib.sha256(content).hexdigest()
    state = params.get("state") or {}
    new_state = {"sha256": sha}
    if state.get("sha256") == sha:
        return {"items": [], "state": new_state, "metrics": {"bytes": len(content)}}
    item = {"key": f"{url}|{sha}", "url": url, "meta": {"sha256": sha, "bytes": len(content)}}
    return {"items": [item], "state": new_state, "metrics": {"bytes": len(content)}}
