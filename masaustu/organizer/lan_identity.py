"""Persistent TLS identity for Organizer's LAN listener."""
from datetime import datetime, timedelta, timezone
import base64
import os
from pathlib import Path
import ssl
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def server_identity(directory: Path):
    identity = directory / "organizer-lan.pem"
    if not identity.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Organizer")])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(days=1))
                .not_valid_after(now + timedelta(days=3650)).sign(key, hashes.SHA256()))
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as staging:
            try:
                staging.write(cert.public_bytes(serialization.Encoding.PEM))
                staging.write(key.private_bytes(serialization.Encoding.PEM,
                              serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
                staging.flush()
                os.fsync(staging.fileno())
                staging.close()
                try:
                    os.link(staging.name, identity)
                except FileExistsError:
                    pass
            finally:
                staging.close()
                os.unlink(staging.name)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(identity)
    cert = x509.load_pem_x509_certificate(identity.read_bytes())
    return context, base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode("ascii")
