from __future__ import annotations

from dataclasses import dataclass
from email import policy
from email.message import Message
from email.parser import BytesHeaderParser
from pathlib import Path


HEADER_PARSER = BytesHeaderParser(policy=policy.default)


@dataclass(slots=True)
class MboxRecord:
    index: int
    from_line: bytes
    message_bytes: bytes

    def as_message(self) -> Message:
        return HEADER_PARSER.parsebytes(self.message_bytes)

    def as_mbox_bytes(self) -> bytes:
        record = self.from_line + self.message_bytes
        if not record.endswith(b"\n"):
            record += b"\n"
        return record


def iter_mbox_records(source: Path):
    if not source.exists():
        raise FileNotFoundError(f"mbox file not found: {source}")

    with source.open("rb") as handle:
        index = 0
        from_line: bytes | None = None
        current_chunks: list[bytes] = []

        for line in handle:
            if line.startswith(b"From "):
                if from_line is None:
                    from_line = line
                    continue

                index += 1
                yield MboxRecord(index=index, from_line=from_line, message_bytes=b"".join(current_chunks))
                from_line = line
                current_chunks = []
                continue

            if from_line is None:
                if not line.strip():
                    continue
                raise ValueError(f"Invalid mbox format before first separator in {source}")

            current_chunks.append(line)

        if from_line is not None:
            index += 1
            yield MboxRecord(index=index, from_line=from_line, message_bytes=b"".join(current_chunks))


def append_record_to_mbox(target: Path, record: MboxRecord) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)

    needs_separator = target.exists() and target.stat().st_size > 0
    append_newline = False
    if needs_separator:
        with target.open("rb") as existing:
            existing.seek(-1, 2)
            append_newline = existing.read(1) != b"\n"

    with target.open("ab") as handle:
        if append_newline:
            handle.write(b"\n")
        handle.write(record.as_mbox_bytes())
