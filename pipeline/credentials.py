"""Loopback TLS identity, deliberately outside Git. Rotate by explicit user action."""

import datetime, ipaddress, os, secrets
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from .contract import RUN


def initialize():
    RUN.mkdir(mode=0o700, exist_ok=True)
    keyfile = RUN / "tls.key"
    certfile = RUN / "tls.crt"
    if keyfile.exists() != certfile.exists():
        raise ValueError("Incomplete TLS credentials")
    if not keyfile.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .serial_number(x509.random_serial_number())
            .public_key(key.public_key())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=365))
            .add_extension(
                x509.SubjectAlternativeName(
                    [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
                ),
                critical=False,
            )
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256())
        )
        keyfile.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    token = RUN / "token"
    if not token.exists():
        token.write_text(secrets.token_urlsafe(40) + "\n")
    for f in [keyfile, certfile, token]:
        f.chmod(0o600)


if __name__ == "__main__":
    os.umask(0o077)
    initialize()
