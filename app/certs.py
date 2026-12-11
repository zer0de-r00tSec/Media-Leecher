"""Eigene kleine Zertifizierungsstelle (CA) fuer HTTPS im Heimnetz.

Beim ersten Start wird eine CA erzeugt, die per Name-Constraints NUR fuer private Adressen
(localhost, *.local, 10.x, 172.16-31.x, 192.168.x, 127.x) gueltig ist. Selbst wenn jemand den
CA-Schluessel stiehlt, kann er damit keine echten Webseiten (instagram.com usw.) faelschen.
Das Server-Zertifikat wird bei geaenderter IP oder kurz vor Ablauf automatisch neu ausgestellt.
"""
import datetime as dt
import ipaddress
import os
import socket

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

import shutil
from pathlib import Path

from .config import BASE

# Die CA liegt bewusst AUSSERHALB des App-Ordners: Wer die ZIP neu entpackt oder die App aktualisiert,
# behaelt dieselbe CA. Sonst passt das auf dem Handy installierte Profil nicht mehr (Safari meckert).
_XDG = Path(os.environ.get("APPDATA") if os.name == "nt" and os.environ.get("APPDATA")
            else os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DIR = _XDG / "media-leecher" / "certs"
OLD_DIR = BASE / "certs"
CA_KEY, CA_CRT = DIR / "ca.key", DIR / "ca.crt"
SRV_KEY, SRV_CRT = DIR / "server.key", DIR / "server.crt"

PRIVATE_NETS = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16"]


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _write_key(path, key):
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    os.chmod(path, 0o600)


def _load_key(path):
    return serialization.load_pem_private_key(path.read_bytes(), None)


def _make_ca():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"Media-Leecher lokale CA ({socket.gethostname()})"),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Media-Leecher")])
    constraints = x509.NameConstraints(
        permitted_subtrees=[x509.DNSName("localhost"), x509.DNSName("local")]
        + [x509.IPAddress(ipaddress.ip_network(n)) for n in PRIVATE_NETS],
        excluded_subtrees=None)
    crt = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
           .serial_number(x509.random_serial_number())
           .not_valid_before(_now() - dt.timedelta(days=1)).not_valid_after(_now() + dt.timedelta(days=3650))
           .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
           .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                        key_encipherment=False, data_encipherment=False, key_agreement=False,
                                        encipher_only=False, decipher_only=False), critical=True)
           .add_extension(constraints, critical=True)
           .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
           .sign(key, hashes.SHA256()))
    _write_key(CA_KEY, key)
    CA_CRT.write_bytes(crt.public_bytes(serialization.Encoding.PEM))


def allowed(ip: str) -> bool:
    """Nur Adressen, fuer die die CA gilt (Heimnetz)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False  # Name statt IP
    return any(a in ipaddress.ip_network(n) for n in PRIVATE_NETS)


def _wanted_names(ips: list[str]):
    host = socket.gethostname().split(".")[0].lower()
    # Nur Namen innerhalb der Name-Constraints der CA (localhost, *.local), sonst waere das Zertifikat ungueltig
    dns = ["localhost", f"{host}.local"] + sorted({i.lower() for i in ips if i.lower().endswith(".local")} - {f"{host}.local"})
    allips = sorted({"127.0.0.1", *[i for i in ips if allowed(i)]})
    return dns, allips


def _server_problem(required: list[str]) -> str:
    """Leer = Server-Zertifikat passt. Sonst der Grund, warum es neu ausgestellt werden muss."""
    if not (SRV_CRT.exists() and SRV_KEY.exists()):
        return "neu ausgestellt (noch keins vorhanden)"
    try:
        crt = x509.load_pem_x509_certificate(SRV_CRT.read_bytes())
        ca = x509.load_pem_x509_certificate(CA_CRT.read_bytes())
    except Exception:
        return "neu ausgestellt (Datei beschädigt)"
    if crt.not_valid_after_utc - _now() < dt.timedelta(days=30):
        return "neu ausgestellt (läuft bald ab)"
    if crt.issuer != ca.subject:
        return "neu ausgestellt (gehörte zu einer anderen CA)"
    san = crt.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    have = {str(i) for i in san.get_values_for_type(x509.IPAddress)}
    dns = set(san.get_values_for_type(x509.DNSName))
    want_dns, want_ips = _wanted_names(required)
    missing = sorted(set(want_ips) - have)
    if missing:
        return f"neu ausgestellt (neue Adresse {', '.join(missing)})"
    if not set(want_dns) <= dns:
        return "neu ausgestellt (Rechnername geändert)"
    return ""


def _make_server(ips: list[str]):
    # Altes Server-Zertifikat ersetzen (nicht sammeln). Die CA bleibt, Geraete muessen nichts neu installieren.
    for f in (SRV_CRT, SRV_KEY):
        f.unlink(missing_ok=True)
    ca_key, ca = _load_key(CA_KEY), x509.load_pem_x509_certificate(CA_CRT.read_bytes())
    key = ec.generate_private_key(ec.SECP256R1())
    dns, allips = _wanted_names(ips)
    san = [x509.DNSName(d) for d in dns] + [x509.IPAddress(ipaddress.ip_address(i)) for i in allips]
    crt = (x509.CertificateBuilder()
           .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Media-Leecher")]))
           .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
           .not_valid_before(_now() - dt.timedelta(days=1)).not_valid_after(_now() + dt.timedelta(days=397))
           .add_extension(x509.SubjectAlternativeName(san), critical=False)
           .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
           .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
           .add_extension(x509.KeyUsage(digital_signature=True, key_encipherment=False, content_commitment=False,
                                        data_encipherment=False, key_agreement=False, key_cert_sign=False,
                                        crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
           .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
           .sign(ca_key, hashes.SHA256()))
    _write_key(SRV_KEY, key)
    SRV_CRT.write_bytes(crt.public_bytes(serialization.Encoding.PEM) + CA_CRT.read_bytes())


def _migrate():
    """Alte CA aus <App>/certs an den festen Ort holen (nur einmal, nichts doppelt liegen lassen)."""
    if (OLD_DIR / "ca.key").exists() and (OLD_DIR / "ca.crt").exists() and not CA_KEY.exists():
        for n in ("ca.key", "ca.crt"):
            shutil.copy2(OLD_DIR / n, DIR / n)
            os.chmod(DIR / n, 0o600 if n.endswith(".key") else 0o644)
    if OLD_DIR.exists() and CA_KEY.exists():
        shutil.rmtree(OLD_DIR, ignore_errors=True)


def ensure(ips: list[str], required: list[str] | None = None) -> tuple[bool, str]:
    """Sorgt fuer CA und passendes Server-Zertifikat. Gibt (CA neu?, Grund fuer neues Server-Zertifikat) zurueck.

    Neu ausgestellt wird nur, wenn noetig: fehlt, laeuft in < 30 Tagen ab, andere CA, oder eine der
    Haupt-Adressen (WLAN/LAN) fehlt. Wechselnde VPN-/Docker-Adressen loesen nichts aus."""
    DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(DIR, 0o700)
    _migrate()
    new_ca = not (CA_KEY.exists() and CA_CRT.exists())
    if new_ca:
        _make_ca()
    reason = "neu ausgestellt (neue CA)" if new_ca else _server_problem(required if required is not None else ips)
    if reason:
        _make_server(ips)
    return new_ca, reason


def ca_der() -> bytes:
    return x509.load_pem_x509_certificate(CA_CRT.read_bytes()).public_bytes(serialization.Encoding.DER)


def ca_fingerprint() -> str:
    fp = x509.load_pem_x509_certificate(CA_CRT.read_bytes()).fingerprint(hashes.SHA256()).hex().upper()
    return ":".join(fp[i:i + 2] for i in range(0, 16, 2)) + " …"


def ca_dates() -> tuple[str, str]:
    """(erstellt, gueltig bis) fuer den Vergleich mit dem Profil auf dem Geraet."""
    crt = x509.load_pem_x509_certificate(CA_CRT.read_bytes())
    created = crt.not_valid_before_utc + dt.timedelta(days=1)  # not_before liegt 1 Tag zurueck
    return created.astimezone().strftime("%d.%m.%Y"), crt.not_valid_after_utc.astimezone().strftime("%d.%m.%Y")
