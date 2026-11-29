# -*- coding: utf-8 -*-
"""登录桩客户端：create_* 落库与登录的本地实现（S2-CRM/IAM 未合入时的桩）。"""
import hashlib
import hmac
import json
import time


class StubResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class StubClient:
    """create_* 的 client 注入实现；真实环境替换为 requests.Session 即可（README 有说明）。"""

    _SECRET = b"stub-signing-key"
    _ids = 0

    def post(self, path, json=None):
        StubClient._ids += 1
        if path == "/stub/login":
            username = (json or {}).get("username", "")
            token = self._sign(username)
            return StubResponse({"token": token, "username": username})
        return StubResponse({"id": f"srv-{StubClient._ids:04d}", "ok": True})

    def _sign(self, sub: str) -> str:
        import base64

        b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=")
        header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload = b64(json.dumps({"sub": sub, "iat": int(time.time())}).encode())
        sig = hmac.new(self._SECRET, header + b"." + payload, hashlib.sha256).digest()
        return (header + b"." + payload + b"." + b64(sig)).decode()
