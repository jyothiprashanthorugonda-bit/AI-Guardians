"""EXIF extraction executed BEFORE image re-encoding.

Missing EXIF is always reported as UNKNOWN, never as evidence of fakery.
"""

from __future__ import annotations

import io
from typing import Any

from PIL import ExifTags, Image

from app.modules.exif.geolocation import reverse_geocode_offline

MISSING_EXIF_NOTE = (
    "No metadata available. This alone says nothing about authenticity."
)

_EDITING_SOFTWARE_MARKERS = (
    "photoshop",
    "gimp",
    "lightroom",
    "snapseed",
    "canva",
    "affinity",
    "pixlr",
    "facetune",
    "midjourney",
    "stable diffusion",
)

_EXIF_TAG_NAMES: dict[int, str] = ExifTags.TAGS
_GPS_TAG_NAMES: dict[int, str] = ExifTags.GPSTAGS


def _clean_text(value: Any, max_len: int = 240) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        try:
            text = value.decode("utf-8", errors="replace")
        except Exception:
            return None
    else:
        text = str(value)
    text = text.replace("\x00", "").strip()
    if not text:
        return None
    return text[:max_len]


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _dms_to_decimal(dms: Any, ref: str | None) -> float | None:
    if not isinstance(dms, (tuple, list)) or len(dms) != 3:
        return None
    deg = _to_float(dms[0])
    minutes = _to_float(dms[1])
    seconds = _to_float(dms[2])
    if deg is None or minutes is None or seconds is None:
        return None
    decimal = deg + (minutes / 60.0) + (seconds / 3600.0)
    if ref and ref.upper().startswith(("S", "W")):
        decimal = -decimal
    return round(decimal, 6)


def _extract_gps(gps_ifd: dict[Any, Any]) -> dict[str, Any] | None:
    named: dict[str, Any] = {}
    for key, val in gps_ifd.items():
        tag_name = _GPS_TAG_NAMES.get(key, str(key))
        named[tag_name] = val

    lat_ref = _clean_text(named.get("GPSLatitudeRef"), 8)
    lon_ref = _clean_text(named.get("GPSLongitudeRef"), 8)
    lat = _dms_to_decimal(named.get("GPSLatitude"), lat_ref)
    lon = _dms_to_decimal(named.get("GPSLongitude"), lon_ref)
    if lat is None or lon is None:
        return None

    gps: dict[str, Any] = {"latitude": lat, "longitude": lon}
    alt = _to_float(named.get("GPSAltitude"))
    if alt is not None:
        alt_ref = named.get("GPSAltitudeRef")
        if alt_ref in (1, b"\x01"):
            alt = -alt
        gps["altitude_m"] = round(alt, 1)
    return gps


def extract_exif_from_bytes(image_bytes: bytes) -> dict[str, Any]:
    """Read key EXIF fields from raw original bytes before re-encoding."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            exif = img.getexif()
    except Exception:
        return {
            "available": False,
            "fields": {},
            "geolocation": None,
            "software_hint": None,
            "status": "UNKNOWN",
            "note": MISSING_EXIF_NOTE,
        }

    if not exif:
        return {
            "available": False,
            "fields": {},
            "geolocation": None,
            "software_hint": None,
            "status": "UNKNOWN",
            "note": MISSING_EXIF_NOTE,
        }

    fields: dict[str, Any] = {}

    base_tags: dict[str, Any] = {}
    for tag_id, value in exif.items():
        name = _EXIF_TAG_NAMES.get(tag_id, str(tag_id))
        base_tags[name] = value

    # Sub-IFD containing DateTimeOriginal / DateTimeDigitized
    exif_ifd_tags: dict[str, Any] = {}
    try:
        exif_ifd = exif.get_ifd(0x8769)
        for tag_id, value in exif_ifd.items():
            name = _EXIF_TAG_NAMES.get(tag_id, str(tag_id))
            exif_ifd_tags[name] = value
    except Exception:
        exif_ifd_tags = {}

    mapping = [
        ("datetime_original", exif_ifd_tags.get("DateTimeOriginal")),
        ("datetime_digitized", exif_ifd_tags.get("DateTimeDigitized")),
        ("datetime", base_tags.get("DateTime")),
        ("camera_make", base_tags.get("Make")),
        ("camera_model", base_tags.get("Model")),
        ("software", base_tags.get("Software")),
        ("orientation", base_tags.get("Orientation")),
    ]
    for dest_key, raw_val in mapping:
        if dest_key == "orientation" and isinstance(raw_val, int):
            fields[dest_key] = raw_val
        else:
            cleaned = _clean_text(raw_val)
            if cleaned is not None:
                fields[dest_key] = cleaned

    geolocation: dict[str, Any] | None = None
    try:
        gps_ifd = exif.get_ifd(0x8825)
        if gps_ifd:
            gps = _extract_gps(gps_ifd)
            if gps is not None:
                fields["gps"] = gps
                geolocation = reverse_geocode_offline(
                    gps["latitude"], gps["longitude"]
                )
    except Exception:
        geolocation = None

    if not fields:
        return {
            "available": False,
            "fields": {},
            "geolocation": None,
            "software_hint": None,
            "status": "UNKNOWN",
            "note": MISSING_EXIF_NOTE,
        }

    fields["dimensions"] = f"{width}x{height}"

    software_hint: str | None = None
    software_value = str(fields.get("software", "")).lower()
    if software_value and any(
        marker in software_value for marker in _EDITING_SOFTWARE_MARKERS
    ):
        software_hint = (
            f"Editing software recorded in metadata ({fields['software']}). "
            "This is a low-confidence hint only and does not prove manipulation."
        )

    return {
        "available": True,
        "fields": fields,
        "geolocation": geolocation,
        "software_hint": software_hint,
        "status": "AVAILABLE",
        "note": "Metadata extracted from the original file prior to safe re-encoding.",
    }
