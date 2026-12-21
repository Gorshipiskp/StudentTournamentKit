"""LAN certificates and single-map station invitations."""

import getpass
import hashlib
import hmac
import ipaddress
import os
import socket
import ssl
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx


def private_ipv4(host=""):
    if not host:
        options = sorted(
            {
                x[4][0]
                for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
                if eligible(x[4][0])
            }
        )
        if len(options) == 1:
            return options[0]
        if not options:
            raise SystemExit(
                "Нет адреса локальной сети. Подключитесь к Wi-Fi или Ethernet."
            )
        for i, addr in enumerate(options):
            print(f"{i + 1}. {addr}")
        answer = input("Номер адреса общей сети с ноутбуками > ").strip()
        if not answer.isdecimal() or not 1 <= int(answer) <= len(options):
            raise SystemExit("Выберите адрес из списка.")
        return options[int(answer) - 1]
    if not eligible(host):
        raise SystemExit("Выберите частный IPv4-адрес этого компьютера.")
    return host


def eligible(host):
    return any(
        ipaddress.IPv4Address(host) in ipaddress.ip_network(n)
        for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    )


def certificate(folder, host):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True, mode=0o700)
    crt = folder / (host + ".crt")
    key = folder / (host + ".key")
    now = datetime.now(UTC)
    cert = (
        x509.load_pem_x509_certificate(crt.read_bytes())
        if crt.exists() and key.exists()
        else None
    )
    if not cert or cert.not_valid_after_utc < now + timedelta(days=1):
        private = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, host)])
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(private.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=90))
            .add_extension(
                x509.SubjectAlternativeName(
                    [x509.IPAddress(ipaddress.ip_address(host))]
                ),
                critical=False,
            )
            .add_extension(
                x509.BasicConstraints(ca=False, path_length=None), critical=True
            )
            .sign(private, hashes.SHA256())
        )
        with open(
            key, "wb", opener=lambda path, flags: os.open(path, flags, 0o600)
        ) as f:
            f.write(
                private.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return str(crt), str(key), cert.fingerprint(hashes.SHA256()).hex()


def invitation(roles):
    # The secret stays in the fragment, never in the query string or process list.
    link = urlsplit(
        os.environ.get("STUDIO_INVITE")
        or getpass.getpass(
            "Вставьте приглашение из раздела «Доступ» и нажмите Enter > "
        ).strip()
    )
    query = parse_qs(link.query)
    frag = parse_qs(link.fragment)
    role = query.get("station", [""])[0]
    if (
        role not in roles
        or link.username
        or not link.hostname
        or (
            link.scheme != "https"
            and not (
                link.scheme == "http" and link.hostname in ("127.0.0.1", "localhost")
            )
        )
    ):
        raise SystemExit("Проверьте роль и защищённый адрес Studio.")
    import re

    cup = query.get("cup", [""])[0]
    match = query.get("match", [""])[0]
    if not all(re.fullmatch("[a-f0-9]{16}", s) for s in [cup, match]) or not frag.get(
        "access"
    ):
        raise SystemExit("Скопируйте полное приглашение.")
    verify = True
    if frag.get("pin") and link.scheme == "https":
        pem = ssl.get_server_certificate((link.hostname, link.port or 443), timeout=5)
        digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
        if not hmac.compare_digest(digest, frag["pin"][0]):
            raise SystemExit("Сертификат Studio изменился. Получите новую ссылку.")
        verify = ssl.create_default_context(cadata=pem)
    return (
        role,
        match,
        httpx.Client(
            base_url=f"{link.scheme}://{link.netloc}/cups/{cup}/",
            timeout=8,
            trust_env=False,
            verify=verify,
            headers={"Authorization": "Bearer " + frag["access"][0]},
        ),
    )
