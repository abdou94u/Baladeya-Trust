"""Signature HMAC partagée entre le serveur gRPC et le simulateur."""
import hashlib
import hmac

HMAC_KEY = b"demo-hmac-key"


def sign(site, code, metric, value, ts):
    msg = f"{site}|{code}|{metric}|{float(value)!r}|{ts}"
    return hmac.new(HMAC_KEY, msg.encode(), hashlib.sha256).hexdigest()
