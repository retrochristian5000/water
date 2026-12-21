#!/usr/bin/env python3
"""Inspect Windows 3.x driver references in a guest SYSTEM.INI without loading them."""
import argparse
import codecs
import json
from pathlib import Path
import re

MAX_SIZE = 1024 * 1024
SECTION = re.compile(r"\[([^\]]+)\][ \t]*(?:;.*)?")
VXD_LISTS = {"network", "netcard", "netcard3", "netmisc", "transport"}
KEYS = {
    "386enh": VXD_LISTS | {"device", "display"},
    "boot": {"network.drv", "display.drv", "286grabber", "386grabber"},
    "network": {"autostart"},
}


def inspect(contents):
    if "\0" in contents:
        raise ValueError("unexpected NUL in SYSTEM.INI")

    section = None
    entries, warnings = [], []
    first_scalar = {}
    for number, raw in enumerate(re.split(r"\r\n|\r|\n", contents), 1):
        line = raw.strip(" \t")
        if not line or line.startswith(";"):
            continue
        if line.startswith("["):
            match = SECTION.fullmatch(line)
            section = match[1].strip(" \t").lower() if match else None
            if not match:
                warnings.append(f"line {number}: malformed section header")
            continue
        key, equals, value = line.partition("=")
        key = key.strip(" \t").lower()
        if not equals or key not in KEYS.get(section, ()):
            continue

        value = value.strip(" \t")
        entry = {"line": number, "section": section, "key": key, "value": value}
        entries.append(entry)
        if key != "device":
            previous = first_scalar.setdefault((section, key), number)
            if previous != number:
                warnings.append(f"line {number}: duplicate [{section}] {key}; "
                                f"first seen on line {previous}")
        elif not value:
            warnings.append(f"line {number}: empty device reference")

        if key == "display":
            if not value or value == "*":
                warnings.append(f"line {number}: empty virtual display reference")
            else:
                entry["driver"] = {
                    "reference": value,
                    "kind": "builtin" if value.startswith("*") else "file",
                }
        elif key in VXD_LISTS or key == "autostart":
            # WfW documents a single comma-separated line. Do not infer
            # continuation, quoting or inline comment rules for driver lists.
            tokens = [token.strip(" \t") for token in value.split(",")] if value else []
            if any(not token or token == "*" or any(c in token for c in ' \t;"')
                   for token in tokens):
                warnings.append(f"line {number}: malformed or unsupported {key} list")
            elif key == "autostart":
                entry["components"] = tokens
            else:
                entry["drivers"] = [
                    {"reference": token, "kind": "builtin" if token[0] == "*" else "file"}
                    for token in tokens
                ]

    return {"entries": entries, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="guest SYSTEM.INI path")
    parser.add_argument("--encoding", default="cp1252", help="encoding without a BOM")
    args = parser.parse_args()
    try:
        with args.file.open("rb") as source:
            data = source.read(MAX_SIZE + 1)
        if len(data) > MAX_SIZE:
            raise ValueError("SYSTEM.INI exceeds the 1 MiB inspection limit")
        encoding = args.encoding
        if data.startswith(codecs.BOM_UTF8):
            encoding = "utf-8-sig"
        elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            encoding = "utf-16"
        result = inspect(data.decode(encoding))
    except (OSError, ValueError, LookupError) as exc:
        parser.exit(2, f"inspect-win386-ini: {exc}\n")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
