#!/usr/bin/env python3
"""Serve the creator page and proxy one read-only gnodev query.

The browser cannot call 127.0.0.1:26657 directly (CORS). This process
serves index.html and forwards vm/qrender to the local node.

    python3 serve.py

Then open http://127.0.0.1:8787/ while gnodev is running.
"""

import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = "gno.land/r/g1hch7wujf2yq0jwauaucjn3xrzckf4t7ezha2hj/troll"
REMOTE = os.environ.get("TROLL_REMOTE", "http://127.0.0.1:26657")
PORT = 8787


def decode_value(value):
    if not value:
        return ""
    if not isinstance(value, str):
        return str(value)
    raw = value[2:] if value.startswith("0x") else value
    if raw and len(raw) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in raw):
        try:
            return bytes.fromhex(raw).decode("utf-8")
        except UnicodeDecodeError:
            pass
    import base64
    try:
        return base64.b64decode(value, validate=True).decode("utf-8")
    except Exception:
        return value


def score_text(text):
    if not text:
        return -1
    printable = 0
    for c in text:
        if c.isprintable() or c in "\n\t":
            printable += 1
    ratio = printable / float(len(text))
    if ratio < 0.85:
        return 0
    bonus = 0
    for marker in ("name:", "spaces ", "unknown symbol", "supply:", "no spaces", "creator:", "gnot:", "WINDOW", "address:", "WALLET", "COIN ", "full:"):
        if marker in text:
            bonus += 40
    return ratio * 10 + bonus


def collect_blobs(obj, found):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() in ("data", "value") and isinstance(value, str) and value:
                found.append(value)
            else:
                collect_blobs(value, found)
    elif isinstance(obj, list):
        for value in obj:
            collect_blobs(value, found)


def realm_path(raw):
    raw = (raw or "").strip()
    low = raw.lower()
    if low in ("", "inventory", "mintquote"):
        return low
    if low == "feed" or low.startswith("feed:"):
        rest = low[5:] if low.startswith("feed:") else ""
        allowed = "abcdefghijklmnopqrstuvwxyz0123456789,:_"
        if any(c not in allowed for c in rest):
            raise ValueError("bad feed")
        return low
    if low.startswith("account:"):
        addr = raw.split(":", 1)[1].strip().lower()
        if not addr.startswith("g1") or len(addr) < 20 or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789" for c in addr):
            raise ValueError("bad address")
        return "account:" + addr
    if low.startswith("inventory:"):
        sym = raw.split(":", 1)[1].strip().upper()
        if len(sym) < 2 or len(sym) > 6 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in sym):
            raise ValueError("symbol must be 2 to 6 letters or digits")
        return "inventory:" + sym
    if low.startswith("quote:"):
        rest = raw.split(":", 1)[1]
        bits = rest.split(":")
        if len(bits) < 2 or len(bits) > 4:
            raise ValueError("bad quote")
        sym = bits[0].strip().upper()
        amt = bits[1].strip()
        if len(sym) < 2 or len(sym) > 6 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in sym):
            raise ValueError("symbol must be 2 to 6 letters or digits")
        if not amt.isdigit() or amt == "0" or len(amt) > 8:
            raise ValueError("bad amount")
        out = "quote:" + sym + ":" + amt
        if len(bits) >= 3:
            price = bits[2].strip()
            if not price.isdigit() or price == "0" or len(price) > 18:
                raise ValueError("bad price")
            out += ":" + price
        if len(bits) == 4:
            addr = bits[3].strip().lower()
            if not addr.startswith("g1") or len(addr) < 20 or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789" for c in addr):
                raise ValueError("bad address")
            out += ":" + addr
        return out
    sym = raw.upper()
    if sym and (len(sym) > 6 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in sym)):
        raise ValueError("symbol must be 2 to 6 letters or digits")
    return sym


def chosen(name):
    if name == "onyx":
        return "onyx-1", "https://onyx.rpc.onbloc.xyz"
    if name == "mainnet":
        return "gnoland-1", "https://rpc.gno.land:443"
    return "dev", REMOTE


def query_render(path, remote=None):
    data = (PKG + ":" + path).encode()
    texts = abci_texts("vm/qrender", data, remote)
    best = ""
    best_score = -1
    for text in texts:
        rank = score_text(text)
        if rank > best_score:
            best = text
            best_score = rank
    return best


def abci_texts(path, data, remote=None):
    import urllib.parse
    remote = remote or REMOTE
    url = (
        remote
        + "/abci_query?path="
        + urllib.parse.quote('"' + path + '"')
        + "&data=0x"
        + data.hex()
        + "&prove=false"
    )
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        payload = json.loads(resp.read().decode())
    if payload.get("error"):
        err = payload["error"]
        raise RuntimeError(err.get("message") if isinstance(err, dict) else str(err))
    response = (payload.get("result") or {}).get("response") or {}
    code = response.get("code", response.get("Code", 0))
    if str(code) not in ("0", "", "None"):
        raise RuntimeError(response.get("log") or response.get("Log") or "query failed")
    blobs = []
    collect_blobs(response, blobs)
    return [decode_value(blob) for blob in blobs]


def ugnot_in_plain(text):
    for part in str(text).replace(" ", "").split(","):
        if part.endswith("ugnot") and part[:-5].isdigit():
            return int(part[:-5])
    return None


def find_ugnot(obj):
    if isinstance(obj, str):
        return ugnot_in_plain(obj)
    if isinstance(obj, dict):
        denom = str(obj.get("denom") or obj.get("Denom") or "")
        if denom == "ugnot" and ("amount" in obj or "Amount" in obj):
            return int(obj.get("amount", obj.get("Amount")))
        coins = obj.get("coins") if "coins" in obj else obj.get("Coins")
        if isinstance(coins, str):
            found = ugnot_in_plain(coins)
            if found is not None:
                return found
        for value in obj.values():
            found = find_ugnot(value)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = find_ugnot(value)
            if found is not None:
                return found
    return None


def account_ugnot(address, remote=None):
    address = address.strip().lower()
    if len(address) != 40 or not address.startswith("g1") or any(c not in "0123456789abcdefghijklmnopqrstuvwxyz" for c in address):
        raise ValueError("address must be a g1 account")
    for path in ("bank/balances/" + address, "auth/accounts/" + address):
        try:
            texts = abci_texts(path, b"", remote)
        except Exception:
            continue
        for text in texts:
            found = ugnot_in_plain(text)
            if found is None:
                try:
                    found = find_ugnot(json.loads(text))
                except Exception:
                    found = None
            if found is not None:
                return found
    return 0


def chain_id():
    req = urllib.request.Request(REMOTE + "/status", headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        payload = json.loads(resp.read().decode())
    node = (payload.get("result") or {}).get("node_info") or {}
    return node.get("network") or "dev"


def account_view(address, remote=None):
    address = address.strip().lower()
    if len(address) != 40 or not address.startswith("g1") or any(c not in "0123456789abcdefghijklmnopqrstuvwxyz" for c in address):
        raise ValueError("address must be a g1 account")
    texts = []
    try:
        texts = abci_texts("auth/accounts/" + address, b"", remote)
    except Exception:
        texts = []
    blob = "\n".join(texts).strip()
    exists = bool(blob) and blob != "null" and address in blob.lower()
    return {"ugnot": account_ugnot(address, remote), "exists": exists}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[serve] " + (fmt % args))

    def _send(self, status, body, content_type):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/nacl.min.js":
            self._send(200, (ROOT / "nacl.min.js").read_bytes(), "text/javascript; charset=utf-8")
            return
        name = path[1:] if path.startswith("/") else path
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if name and "/" not in name and ".." not in name and ext in ("png", "jpg", "jpeg", "gif", "webp"):
            file = ROOT / name
            if file.is_file():
                kind = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}[ext]
                self._send(200, file.read_bytes(), kind)
                return
        if path == "/api/render":
            from urllib.parse import parse_qs, unquote
            query = self.path.split("?", 1)[1] if "?" in self.path else ""
            qs = parse_qs(query, keep_blank_values=True)
            raw = ""
            if "path" in qs:
                raw = unquote(qs["path"][0])
            elif "symbol" in qs:
                raw = unquote(qs["symbol"][0])
            chain_name, remote = chosen((qs.get("net") or ["local"])[0])
            try:
                text = query_render(realm_path(raw), remote)
            except Exception as exc:
                self._send(502, json.dumps({"error": str(exc)}), "application/json")
                return
            self._send(200, json.dumps({"text": text, "chainId": chain_name, "remote": remote}), "application/json")
            return
        if path == "/api/status":
            from urllib.parse import parse_qs
            query = self.path.split("?", 1)[1] if "?" in self.path else ""
            qs = parse_qs(query, keep_blank_values=True)
            chain_name, remote = chosen((qs.get("net") or ["local"])[0])
            self._send(200, json.dumps({"chainId": chain_name, "remote": remote}), "application/json")
            return
        if path == "/api/balance":
            from urllib.parse import parse_qs, unquote
            query = self.path.split("?", 1)[1] if "?" in self.path else ""
            qs = parse_qs(query, keep_blank_values=True)
            address = unquote((qs.get("address") or [""])[0]).strip()
            chain_name, remote = chosen((qs.get("net") or ["local"])[0])
            try:
                info = account_view(address, remote)
            except Exception as exc:
                self._send(502, json.dumps({"error": str(exc)}), "application/json")
                return
            info["chainId"] = chain_name
            info["remote"] = remote
            self._send(200, json.dumps(info), "application/json")
            return
        self._send(404, json.dumps({"error": "not found"}), "application/json")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("open http://127.0.0.1:%d/  (RPC %s)" % (PORT, REMOTE))
    server.serve_forever()
