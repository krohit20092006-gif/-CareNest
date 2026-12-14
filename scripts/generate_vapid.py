"""Generate a VAPID EC key pair for CareNest Web Push."""
from pathlib import Path
import base64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

root = Path(__file__).resolve().parents[1]
key_dir = root / ".keys"
key_dir.mkdir(exist_ok=True)
private = ec.generate_private_key(ec.SECP256R1())
private_bytes = private.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
public_numbers = private.public_key().public_numbers()
raw_public = b"\x04" + public_numbers.x.to_bytes(32, "big") + public_numbers.y.to_bytes(32, "big")
public_b64 = base64.urlsafe_b64encode(raw_public).rstrip(b"=").decode()
private_path = key_dir / "vapid_private.pem"
private_path.write_bytes(private_bytes)
print("Private key saved to:", private_path)
print("Add this to .env as WEBPUSH_VAPID_PRIVATE_KEY=.keys/vapid_private.pem")
print("Add this public key to .env as WEBPUSH_VAPID_PUBLIC_KEY=" + public_b64)
print("Keep .keys/vapid_private.pem secret and never upload it to GitHub.")
