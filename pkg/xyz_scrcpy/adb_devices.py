"""Parse ``adb devices -l`` and cache per-serial metadata for menu labels.

Performance (typical phone count N):
  Before: 1× ``adb devices`` + N× ``adb shell getprop ro.product.model``.
  After:  1× ``adb devices -l`` + getprop only for rows missing ``model:`` in the listing.
"""

from __future__ import annotations

from dataclasses import dataclass

ADB_DEVICES_LISTING_BENCHMARK_NOTE = (
    "Device listing uses one `adb devices -l` subprocess per refresh; getprop is reserved "
    "for serials that omit `model:` in that output (was one getprop per ready device every time)."
)


@dataclass(frozen=True, slots=True)
class AdbDeviceRow:
    serial: str
    state: str
    model: str | None = None
    device_codename: str | None = None
    product: str | None = None
    transport_id: str | None = None


_last_rows: dict[str, AdbDeviceRow] = {}


def clear_device_cache() -> None:
    """Drop cached rows (tests)."""
    _last_rows.clear()


def cached_row(serial: str) -> AdbDeviceRow | None:
    return _last_rows.get(serial)


def ingest_devices_long_output(text: str) -> list[AdbDeviceRow]:
    """Parse ``adb devices -l`` body, update cache, return rows in order."""
    rows = parse_devices_long_output(text)
    _last_rows.clear()
    for row in rows:
        _last_rows[row.serial] = row
    return rows


def model_display_name(raw: str | None) -> str | None:
    """Turn ``model:Mi_11`` style tokens into a human label (underscores → spaces)."""
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    return cleaned.replace("_", " ")


def model_for_serial(serial: str) -> str | None:
    row = _last_rows.get(serial)
    if row is None:
        return None
    return model_display_name(row.model)


def parse_devices_long_output(text: str) -> list[AdbDeviceRow]:
    """Parse stdout of ``adb devices -l`` (header line optional)."""
    rows: list[AdbDeviceRow] = []
    for line in text.splitlines():
        row = _parse_devices_long_line(line)
        if row is not None:
            rows.append(row)
    return rows


def _parse_devices_long_line(line: str) -> AdbDeviceRow | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("List of devices"):
        return None
    parts = stripped.split(maxsplit=2)
    if len(parts) < 2:
        return None
    serial, state = parts[0], parts[1]
    extras_text = parts[2] if len(parts) > 2 else ""
    if state == "no" and extras_text.startswith("permissions"):
        state = "no permissions"
        extras_text = ""
    extras = _parse_key_colon_value_tokens(extras_text.split())
    return AdbDeviceRow(
        serial=serial,
        state=state,
        model=extras.get("model"),
        device_codename=extras.get("device"),
        product=extras.get("product"),
        transport_id=extras.get("transport_id"),
    )


def _parse_key_colon_value_tokens(tokens: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for tok in tokens:
        if ":" not in tok:
            continue
        key, value = tok.split(":", 1)
        if key:
            out[key] = value
    return out
