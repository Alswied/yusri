# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Web Push (P3, decision D2): reminders on a phone while Yusri is closed. An online extra (household/online.py): off
until an admin switches it on, and nothing here runs while it's off.

A push always goes through the phone maker's push service (Apple's or Google's, Mozilla's for Firefox). The family
chooses what it carries:
- `plain`: no content at all. The phone shows "Yusri has a reminder for you"; the service learns only that a message
  was sent, to which phone, and when.
- `text`: the reminder's title, encrypted end to end for that phone (RFC 8291, aes128gcm), so the push service still
  can't read it.

Each message is signed with this home's own VAPID key (RFC 8292), made when the extra is first switched on. Only the
push services' own addresses are accepted as a phone's endpoint, so a subscription can't point Yusri anywhere else.
"""

import base64
import json
import os
import time
from urllib.parse import urlparse

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MODES = ("plain", "text")
# The push services phones use. A subscription with any other endpoint is refused.
SERVICES = ("fcm.googleapis.com", "android.googleapis.com", "web.push.apple.com", ".push.apple.com",
            "updates.push.services.mozilla.com", ".notify.windows.com")
SUBJECT = "mailto:yusri@example.com"  # who runs the sender, as RFC 8292 asks; deliberately no family address
TTL = 12 * 3600  # a reminder older than this isn't worth showing
RECORD = 4096


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _public_bytes(key) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def new_keys() -> dict:
    """This home's VAPID key pair: the public half goes to each phone, the private half stays in `settings`."""
    key = ec.generate_private_key(ec.SECP256R1())
    return {"private": b64u(key.private_numbers().private_value.to_bytes(32, "big")), "public": b64u(_public_bytes(key))}


def _private(keys: dict):
    return ec.derive_private_key(int.from_bytes(unb64u(keys["private"]), "big"), ec.SECP256R1())


def service_ok(endpoint: str) -> bool:
    """Only a push service's https address, on its usual port."""
    try:
        url = urlparse(endpoint)
    except ValueError:
        return False
    host = (url.hostname or "").lower()
    return url.scheme == "https" and url.port in (None, 443) and not url.username and any(
        host == s or (s.startswith(".") and host.endswith(s)) for s in SERVICES)


def vapid(endpoint: str, keys: dict, now: float | None = None) -> str:
    """The Authorization header: a JWT for the push service, signed ES256 with this home's key."""
    url = urlparse(endpoint)
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64u(json.dumps({"aud": f"{url.scheme}://{url.netloc}", "exp": int((now or time.time()) + TTL), "sub": SUBJECT},
                             separators=(",", ":")).encode())
    r, s = decode_dss_signature(_private(keys).sign(f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
    token = f"{head}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    return f"vapid t={token}, k={keys['public']}"


def _hkdf(salt: bytes, info: bytes, length: int, ikm: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


def encrypt(payload: bytes, p256dh: str, auth: str, *, salt: bytes | None = None, server=None) -> bytes:
    """RFC 8291: only the phone holding the subscription's private key can read this, not the push service."""
    phone = unb64u(p256dh)
    server = server or ec.generate_private_key(ec.SECP256R1())
    server_public = _public_bytes(server)
    shared = server.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), phone))
    ikm = _hkdf(unb64u(auth), b"WebPush: info\x00" + phone + server_public, 32, shared)
    salt = salt or os.urandom(16)
    key = _hkdf(salt, b"Content-Encoding: aes128gcm\x00", 16, ikm)
    nonce = _hkdf(salt, b"Content-Encoding: nonce\x00", 12, ikm)
    body = AESGCM(key).encrypt(nonce, payload + b"\x02", None)  # one record, the last: padding delimiter 2
    return salt + RECORD.to_bytes(4, "big") + bytes([len(server_public)]) + server_public + body


def send(sub: dict, keys: dict, text: str | None, post) -> str:
    """One message to one phone. Returns ok, gone (the phone unsubscribed: forget it) or the reason it failed.
    `text` None sends no content at all. `post(url, headers, body)` is the only call that leaves the home."""
    if not service_ok(sub["endpoint"]):
        return "not_a_push_service"
    headers = {"TTL": str(TTL), "Urgency": "normal", "Authorization": vapid(sub["endpoint"], keys)}
    body = b""
    if text is not None:
        body = encrypt(json.dumps({"title": "Yusri", "body": text}, ensure_ascii=False).encode(), sub["p256dh"], sub["auth"])
        headers |= {"Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream"}
    try:
        status = post(sub["endpoint"], headers, body)
    except OSError:
        return "no_internet"
    except Exception as exc:  # noqa: BLE001  httpx's errors: the network, a timeout
        return "no_internet" if "connect" in type(exc).__name__.lower() or "timeout" in type(exc).__name__.lower() else "failed"
    if status in (200, 201, 202):
        return "ok"
    if status in (404, 410):
        return "gone"
    return f"status_{status}"


def http_post(url: str, headers: dict, body: bytes) -> int:
    import httpx
    return httpx.post(url, headers=headers, content=body, timeout=15).status_code
