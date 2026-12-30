"""Self-signed ECDSA P-256 TLS certificate helper for LAN HTTPS/WSS phone access."""

from __future__ import annotations

import datetime
import ipaddress
import os
import tempfile
from pathlib import Path


def _default_cert_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA")
    base = Path(local_app) / "CDIDFreecam" / "certs" if local_app else Path(tempfile.gettempdir()) / "cdid-freecam-certs"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _is_cert_valid(cert_path: Path, key_path: Path, ip_file: Path, local_ip: str) -> bool:
    if not (cert_path.is_file() and key_path.is_file() and ip_file.is_file()):
        return False
    try:
        cached_ip = ip_file.read_text(encoding="utf-8").strip()
    except OSError:
        return False
    if cached_ip != local_ip:
        return False
    try:
        from cryptography import x509

        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        now = datetime.datetime.now(datetime.timezone.utc)
        expires = cert.not_valid_after_utc
        return (expires - now) > datetime.timedelta(days=30)
    except Exception:
        return False


def ensure_lan_certificate(local_ip: str, cert_dir: Path | None = None) -> tuple[Path, Path] | None:
    """Return (cert_path, key_path) valid for local_ip, regenerating if IP changed or expiring soon."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
    except ImportError:
        return None

    target_dir = cert_dir if cert_dir is not None else _default_cert_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    cert_path = target_dir / "cert.pem"
    key_path = target_dir / "key.pem"
    ip_file = target_dir / "ip.txt"

    if _is_cert_valid(cert_path, key_path, ip_file, local_ip):
        return (cert_path, key_path)

    key = ec.generate_private_key(ec.SECP256R1())
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "LixLabs CDID Freecam"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "LixLabs"),
        ]
    )

    san_entries: list[x509.GeneralName] = [
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
    ]
    try:
        parsed = ipaddress.ip_address(local_ip)
        if str(parsed) != "127.0.0.1":
            san_entries.append(x509.IPAddress(parsed))
    except ValueError:
        pass

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    cert_bytes = cert.public_bytes(serialization.Encoding.PEM)
    key_bytes = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    cert_path.write_bytes(cert_bytes)
    key_path.write_bytes(key_bytes)
    ip_file.write_text(local_ip, encoding="utf-8")
    return (cert_path, key_path)
