#!/usr/bin/env python3
"""Convert .eml files in a folder into a time-ordered text file."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Iterable, Optional


@dataclass(frozen=True)
class EmailEntry:
    timestamp: datetime
    source: Path
    subject: str
    sender: str
    to: str
    body: str


def parse_date(value: Optional[str]) -> datetime:
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)


def extract_body(message) -> str:
    if message.is_multipart():
        parts = []
        for part in message.walk():
            content_type = part.get_content_type()
            disposition = part.get_content_disposition()
            if disposition == "attachment":
                continue
            if content_type == "text/plain":
                try:
                    parts.append(part.get_content())
                except Exception:
                    payload = part.get_payload(decode=True) or b""
                    parts.append(payload.decode(part.get_content_charset() or "utf-8", errors="replace"))
        if parts:
            return "\n".join(p.strip() for p in parts if p.strip())
    try:
        return message.get_content().strip()
    except Exception:
        payload = message.get_payload(decode=True) or b""
        return payload.decode(message.get_content_charset() or "utf-8", errors="replace").strip()


def load_eml(path: Path) -> EmailEntry:
    with path.open("rb") as handle:
        message = BytesParser(policy=policy.default).parse(handle)
    timestamp = parse_date(message.get("date"))
    subject = message.get("subject", "")
    sender = message.get("from", "")
    to = message.get("to", "")
    body = extract_body(message)
    return EmailEntry(
        timestamp=timestamp,
        source=path,
        subject=subject,
        sender=sender,
        to=to,
        body=body,
    )


def iter_eml_files(folder: Path) -> Iterable[Path]:
    for entry in sorted(folder.iterdir()):
        if entry.is_file() and entry.suffix.lower() == ".eml":
            yield entry


def format_entry(entry: EmailEntry) -> str:
    timestamp = entry.timestamp.astimezone(timezone.utc).isoformat()
    return (
        "=" * 80
        + f"\nFile: {entry.source.name}\n"
        + f"Date (UTC): {timestamp}\n"
        + f"From: {entry.sender}\n"
        + f"To: {entry.to}\n"
        + f"Subject: {entry.subject}\n\n"
        + f"{entry.body}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read .eml files in a folder and write a time-ordered txt output.",
    )
    parser.add_argument("folder", help="Folder containing .eml files")
    parser.add_argument("output", help="Output txt file path")
    args = parser.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()

    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")

    entries = [load_eml(path) for path in iter_eml_files(folder)]
    entries.sort(key=lambda item: item.timestamp)

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(format_entry(entry))
            handle.write("\n")

    print(f"Wrote {len(entries)} emails to {output}")


if __name__ == "__main__":
    main()
