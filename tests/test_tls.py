"""Test the certificate bootstrap and real HTTPS handshakes on loopback."""

import asyncio
import ssl
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from custom_components.hydrocolumn.api import HydroColumnApiClient, HydroColumnCertificateError
from custom_components.hydrocolumn.const import API_KEY_HEADER
from custom_components.hydrocolumn.tls import (
    MAX_CA_BYTES,
    InvalidCertificateError,
    async_download_ca,
    parse_ca,
)


def test_fingerprint_and_single_root(ca, authority):
    assert ca.fingerprint == authority[0].fingerprint(hashes.SHA256()).hex(":").upper()
    assert ca.client_context().get_ca_certs(binary_form=True) == [
        authority[0].public_bytes(serialization.Encoding.DER)
    ]
    for bad in [b"not a certificate", ca.pem.encode() * 2, ca.pem.encode() + b"junk"]:
        with pytest.raises(InvalidCertificateError):
            parse_ca(bad)


async def test_public_ca_download_is_bounded_and_credential_free(ca):
    session = MagicMock()
    response = session.get.return_value.__aenter__.return_value
    response.status = 200
    response.content = MagicMock()
    chunks = response.content.iter_chunked.return_value
    chunks.__aiter__.return_value = [ca.pem[:12].encode(), ca.pem[12:].encode()]
    url = "https://controller.test:8443"
    assert await async_download_ca(session, url) == ca
    args, kwargs = session.get.call_args
    assert str(args[0]) == "http://controller.test/certificate.crt"
    assert kwargs == {"allow_redirects": False, "auto_decompress": False}
    chunks.__aiter__.return_value = [b"x" * MAX_CA_BYTES, b"x"]
    with pytest.raises(InvalidCertificateError):
        await async_download_ca(session, url)
    response.status = 307
    with pytest.raises(ConnectionError):
        await async_download_ca(session, url)


def server_context(authority, hostname, tmp_path):
    """Issue a short-lived leaf without relying on a system trust store."""
    root, issuer_key = authority
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(UTC)
    leaf = (
        x509.CertificateBuilder()
        .issuer_name(root.subject)
        .subject_name(x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, hostname)]))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=2))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=False)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), critical=False)
        .add_extension(
            x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .sign(issuer_key, hashes.SHA256())
    )
    key_file = tmp_path / "test.key"
    cert_file = tmp_path / "test.pem"
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    cert_file.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_file, key_file)
    return context


async def test_https_by_ip_checks_issuer_and_hostname_before_credentials(
    hass, socket_enabled, ca, authority, tmp_path, status_payload
):
    """Use HA's socket fixture to start a loopback-only TLS test server."""
    received = []
    # asyncio debug mode reports deliberately rejected handshakes on the
    # server as unhandled transport errors. The client still checks each failure.
    loop = asyncio.get_running_loop()
    debug = loop.get_debug()

    async def status(request):
        received.append(request.headers.get(API_KEY_HEADER))
        return web.json_response(status_payload)

    app = web.Application()
    app.router.add_get("/api/status", status)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        loop.set_debug(False)
        # The same root must work across a leaf renewal, even by IP address.
        for hostname in (ca.hostname, ca.hostname, "wrong.local"):
            context = await hass.async_add_executor_job(
                server_context, authority, hostname, tmp_path
            )
            site = web.TCPSite(runner, "127.0.0.1", 0, ssl_context=context)
            await site.start()
            url = f"https://127.0.0.1:{runner.addresses[0][1]}"
            client = await HydroColumnApiClient.async_create(hass, url, "test-token", ca)
            if hostname == ca.hostname:
                assert await client.async_get_status() == status_payload
            else:
                with pytest.raises(HydroColumnCertificateError):
                    await client.async_get_status()
            untrusted = HydroColumnApiClient(
                client._session,
                url,
                "must-never-arrive",
                context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
                hostname=hostname,
                lock=asyncio.Lock(),
            )
            with pytest.raises(HydroColumnCertificateError):
                await untrusted.async_get_status()
            await site.stop()
    finally:
        await runner.cleanup()
        await hass.async_block_till_done()
        loop.set_debug(debug)
    assert received == ["test-token", "test-token"]
