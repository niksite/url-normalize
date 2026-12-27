"""URL host normalization."""

from __future__ import annotations

import re
from contextlib import suppress
from encodings.idna import nameprep
from ipaddress import AddressValueError, IPv6Address
from urllib.parse import unquote

import idna

from ._encoding import force_unicode, has_display_controls

IDNA_DOT_TRANSLATION = str.maketrans("\u3002\uff0e\uff61", "...")
_SAFE_REG_NAME = re.compile(r"[A-Za-z0-9._~-]*")


def _normalize_ip_literal(host: str) -> str:
    """Canonicalize a bracketed IPv6 address, preserving its zone identifier."""
    address, separator, zone = host[1:-1].partition("%")
    try:
        ipv6 = IPv6Address(address)
    except AddressValueError:
        # Keep the existing case policy for IPvFuture and other literal text.
        address = address.lower()
    else:
        mapped = ipv6.ipv4_mapped
        # Choose mixed notation explicitly for consistent Python-version output.
        address = f"::ffff:{mapped}" if mapped is not None else str(ipv6)
    return f"[{address}{separator}{zone}]"


def _map_reg_name(host: str) -> str | None:
    """Map before checking escapes, retaining dots around ignored labels."""
    if host.isascii():
        return host.lower()
    parts = host.translate(IDNA_DOT_TRANSLATION).split(".")
    try:
        return ".".join(idna.uts46_remap(part, std3_rules=False) for part in parts)
    except idna.IDNAError:
        return None


def _encode_url_label(label: str) -> str:
    """Validate a mapped label without enforcing the DNS wire length limit."""
    if not label:
        return ""
    # A plain alphanumeric label needs no further checks. idna.ulabel also
    # enforces a length limit, even on plain ASCII.
    if label.isascii():
        if not label.isalnum():
            idna.ulabel(label)
        return label
    idna.check_label(label)
    return "xn--" + label.encode("punycode").decode("ascii")


def _encode_reg_name(host: str, mapped: str | None) -> str:
    """Encode a registered name, preserving the legacy whole-host fallback."""
    if mapped is not None:
        # https://url.spec.whatwg.org/#idna keeps ASCII names as written
        # apart from case. Unicode input still requires Punycode validation.
        check_punycode = not host.isascii() and "xn--" in mapped
        if not check_punycode and _SAFE_REG_NAME.fullmatch(mapped):
            return mapped
        with suppress(idna.IDNAError):
            return ".".join(_encode_url_label(part) for part in mapped.split("."))

    # Legacy IDNA must validate the original input, including ignored labels.
    parts = host.lower().translate(IDNA_DOT_TRANSLATION).split(".")
    return ".".join(
        part.encode("idna").decode("ascii") if part else "" for part in parts
    )


def _decode_host_escapes(host: str) -> str | None:
    """Decode one safe layer. Leave an empty result for normalize_host to reject."""
    try:
        decoded = unquote(host, errors="strict")
        encoded = _encode_reg_name(decoded, _map_reg_name(decoded))
    except UnicodeError:
        return None
    if has_display_controls(decoded) or not _SAFE_REG_NAME.fullmatch(encoded):
        return None
    return encoded


def _encode_escaped_reg_name(host: str) -> str:
    """Recognize host escapes before converting international labels to Punycode."""
    mapped = _map_reg_name(host)
    spelling = host if mapped is None else mapped
    if "%" in spelling:
        decoded = _decode_host_escapes(spelling)
        if decoded is not None:
            return decoded

    encoded = _encode_reg_name(host, mapped)
    # IDNA can map U+FF3C to a backslash after parsing. Keep it in the host
    # so a second pass cannot mistake it for the start of the path.
    if "\\" in encoded and "\\" not in host:
        return encoded.replace("\\", "%5c")
    # Legacy nameprep can also join an escape. Decode the Unicode spelling
    # before Punycode so its non-ASCII character positions remain correct.
    if "%" in encoded and encoded != spelling:
        labels = host.lower().translate(IDNA_DOT_TRANSLATION).split(".")
        legacy = ".".join(nameprep(label) for label in labels)
        if legacy != encoded:
            decoded = _decode_host_escapes(legacy)
            if decoded is not None:
                return decoded
        decoded = _decode_host_escapes(encoded)
        if decoded is not None:
            return decoded
    return encoded


def normalize_host(host: str | bytes) -> str:
    """Normalize host part of the url.

    Lowercase and remove a single final dot, preserving other empty labels.
    Canonicalize IPv6 literals while preserving zone identifiers.
    Also, handle IDN domains using IDNA2008 with UTS46 processing.

    Params:
        host : str | bytes : URL host as text or UTF-8 bytes, e.g., 'site.com'

    Returns:
        string : normalized host data.

    Raises:
        UnicodeError: The host contains display controls or invalid IDNA text,
            or mapping a name leaves it empty or introduces brackets.

    """
    host = force_unicode(host)
    if not host:
        return host
    if has_display_controls(host):
        msg = "Host must not contain display controls"
        raise UnicodeError(msg)
    if host.startswith("[") and host.endswith("]"):
        return _normalize_ip_literal(host)
    host = _encode_escaped_reg_name(host)
    # A nonempty name must not vanish or become IP literal syntax on reparse.
    if not host or "[" in host or "]" in host:
        msg = "Invalid URL authority"
        raise UnicodeError(msg)
    # Preserve repeated trailing dots and the DNS root itself as fixed points.
    if len(host) > 1 and host.endswith(".") and not host.endswith(".."):
        return host[:-1]
    return host
