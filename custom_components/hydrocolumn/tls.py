"""Per-controller trust for the HydroColumn LAN HTTPS server."""

from __future__ import annotations

import asyncio
import re
import ssl
from dataclasses import dataclass

from aiohttp import ClientError, ClientSession
from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from yarl import URL

from .const import REQUEST_TIMEOUT_SECONDS

MAX_CA_BYTES = 4096


class InvalidCertificateError(ValueError):
    """The downloaded or stored certificate is not a HydroColumn root."""


@dataclass(frozen=True, slots=True)
class ControllerCA:
    """A single, canonical certificate bound to the firmware's device name."""

    device_id: str
    fingerprint: str
    pem: str

    @property
    def hostname(self) -> str:
        """Use the certificate DNS name even when connecting by IP."""
        return f"{self.device_id}.local"

    def client_context(self) -> ssl.SSLContext:
        """Trust this root alone. Run in an executor, outside the HA event loop."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.hostname_checks_common_name = False
        context.load_verify_locations(cadata=self.pem)
        return context


def parse_ca(pem: bytes) -> ControllerCA:
    """Validate the root and derive the fingerprint and trust from identical DER."""

    try:
        cert = x509.load_pem_x509_certificate(pem)
        canonical = cert.public_bytes(serialization.Encoding.PEM)
        if pem.strip().replace(b"\r\n", b"\n") != canonical.strip():
            raise ValueError
        cert.verify_directly_issued_by(cert)
        if not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:
            raise ValueError
        if not cert.extensions.get_extension_for_class(x509.KeyUsage).value.key_cert_sign:
            raise ValueError
        names = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
        if len(names) != 1:
            raise ValueError
        # Firmware uses this CA subject and issues a DNS-only server SAN.
        match = re.fullmatch(
            r"(hydrocolumn-[0-9a-f]{6})\.local HydroColumn Root CA", names[0].value
        )
        if not match:
            raise ValueError
        return ControllerCA(
            match[1], cert.fingerprint(hashes.SHA256()).hex(":").upper(), canonical.decode("ascii")
        )
    except (
        ValueError,
        TypeError,
        InvalidSignature,
        UnsupportedAlgorithm,
        x509.ExtensionNotFound,
        x509.DuplicateExtension,
        x509.UnsupportedGeneralNameType,
    ):
        raise InvalidCertificateError("Invalid HydroColumn CA certificate") from None


async def async_download_ca(session: ClientSession, base_url: str) -> ControllerCA:
    """Fetch only the firmware's public CA. It remains untrusted until confirmed."""

    # The firmware serves this public file on port 80 before trust is established.
    # Never use the authenticated API client or follow a redirect here.
    url = URL(base_url).with_scheme("http").with_port(None).with_path("/certificate.crt")
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
            async with session.get(url, allow_redirects=False, auto_decompress=False) as response:
                if response.status != 200:
                    raise ConnectionError
                body = bytearray()
                async for chunk in response.content.iter_chunked(MAX_CA_BYTES):
                    body.extend(chunk)
                    if len(body) > MAX_CA_BYTES:
                        raise InvalidCertificateError
    except ClientError, OSError, TimeoutError:
        raise ConnectionError("Could not download the controller certificate") from None
    return parse_ca(bytes(body))
