"""Anchoring: obtain and check RFC 3161 timestamp tokens (section 2.5, FR7).

Only a hash is sent to the timestamping authority, never a response.
The token is checked against the authority's own certificate, and that
certificate is followed up to a root certificate in the Mozilla root store
that ships with the 'requests' library (certifi).
"""
import base64
import warnings
from datetime import timezone

import certifi
import rfc3161ng
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from pyasn1.codec.der import decoder, encoder

# Tried in this order; the first that answers is used.
AUTHORITIES = [
    ("DigiCert", "http://timestamp.digicert.com"),
    ("Sectigo", "http://timestamp.sectigo.com"),
]

_roots = None


def _root_store():
    global _roots
    if _roots is None:
        with open(certifi.where(), "rb") as f, warnings.catch_warnings():
            warnings.simplefilter("ignore")      # one old root in the store has a non-standard serial number
            _roots = x509.load_pem_x509_certificates(f.read())
    return _roots


def _name(cert):
    for oid in (NameOID.ORGANIZATION_NAME, NameOID.COMMON_NAME):
        attrs = cert.subject.get_attributes_for_oid(oid)
        if attrs:
            return attrs[0].value
    return cert.subject.rfc4514_string()


def anchor(hash_hex):
    """Ask each authority in turn for a token on hash_hex.

    Returns (entry, problems). entry is None when no authority could be reached;
    the certificate is then marked as unanchored.
    """
    problems = []
    for name, url in AUTHORITIES:
        try:
            stamper = rfc3161ng.RemoteTimestamper(url, hashname="sha256",
                                                  include_tsa_certificate=True, timeout=20)
            token = stamper(digest=bytes.fromhex(hash_hex))
            info = check_token(token, hash_hex)
            return {
                "authority": info["authority"],
                "url": url,
                "time": info["time"],
                "token": base64.b64encode(token).decode("ascii"),
                "authority_certificates": info["certificates_pem"],
            }, problems
        except rfc3161ng.TimestampingError:          # network down or authority refused
            problems.append(f"{name}: could not be reached")
        except Exception as exc:                    # the token returned does not pass the checks
            problems.append(f"{name}: {exc}")
    return None, problems


def check_token(token, hash_hex):
    """Check one token. Raises ValueError with a plain reason if it fails.

    Returns the time it records, the authority that signed it and the root it chains to.
    """
    if isinstance(token, str):
        token = base64.b64decode(token)
    try:
        tst, _ = decoder.decode(token, asn1Spec=rfc3161ng.TimeStampToken())
        certs = [x509.load_der_x509_certificate(encoder.encode(c[0]))
                 for c in tst.content["certificates"]]
        serial = int(tst.content["signerInfos"][0]["issuerAndSerialNumber"]["serialNumber"])
    except Exception:
        raise ValueError("The token cannot be read")
    signer = next((c for c in certs if c.serial_number == serial), None)
    if signer is None:
        raise ValueError("The token does not carry the certificate of the authority that signed it")

    # 1. The token is for this hash and its signature is valid.
    try:
        rfc3161ng.check_timestamp(token, certificate=signer.public_bytes(serialization.Encoding.DER),
                                  digest=bytes.fromhex(hash_hex), hashname="sha256")
    except ValueError as exc:
        if "imprint" in str(exc).lower():
            raise ValueError("The token was issued for a different hash")
        raise ValueError(f"The token is not valid: {exc}")
    except Exception:
        raise ValueError("The signature on the token is not valid")

    # 2. The signer is a timestamping authority and its certificate was valid at that time.
    when = rfc3161ng.get_timestamp(token, naive=False).astimezone(timezone.utc)
    try:
        eku = signer.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    except x509.ExtensionNotFound:
        eku = []
    if ExtendedKeyUsageOID.TIME_STAMPING not in eku:
        raise ValueError("The signing certificate is not a timestamping certificate")
    if not (signer.not_valid_before_utc <= when <= signer.not_valid_after_utc):
        raise ValueError("The signing certificate was not valid at the time in the token")

    # 3. The signer's certificate chains to a root in the Mozilla root store.
    root = _chain_to_root(signer, certs)
    return {
        "time": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "authority": _name(signer),
        "root": _name(root),
        "certificates_pem": [c.public_bytes(serialization.Encoding.PEM).decode("ascii") for c in certs],
    }


def _chain_to_root(cert, pool):
    for _ in range(8):
        for root in _root_store():
            if root.subject == cert.issuer:
                try:
                    cert.verify_directly_issued_by(root)
                    return root
                except Exception:
                    pass
        issuer = next((c for c in pool if c.subject == cert.issuer and c != cert), None)
        if issuer is None:
            break
        try:
            cert.verify_directly_issued_by(issuer)
        except Exception:
            raise ValueError("A certificate in the authority's chain is not signed by its issuer")
        cert = issuer
    raise ValueError("The authority's certificate does not lead to a trusted root certificate")
