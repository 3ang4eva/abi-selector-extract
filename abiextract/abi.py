"""ABI loading, canonical signatures, and selector derivation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .keccak import keccak256


class AbiError(ValueError):
    """Raised when the ABI document is missing or malformed."""


def load_abi(path: str | Path) -> list[dict[str, Any]]:
    """Read an ABI document and return its object entries."""
    target = Path(path)
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise AbiError(f"cannot read {target}: {exc.strerror}") from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AbiError(f"invalid JSON in {target} at line {exc.lineno}") from exc
    if isinstance(document, dict):
        document = document.get("abi")
    if not isinstance(document, list):
        raise AbiError("ABI must be a JSON array or an object with an 'abi' key")
    return [entry for entry in document if isinstance(entry, dict)]


def _canonical(param: dict[str, Any]) -> str:
    kind = param.get("type", "")
    if kind.startswith("tuple"):
        inner = ",".join(_canonical(part) for part in param.get("components", []))
        return f"({inner}){kind[len('tuple'):]}"
    return kind


def signature(entry: dict[str, Any]) -> str:
    """Return the canonical signature text for a function or event entry."""
    name = entry.get("name") or ""
    inputs = ",".join(_canonical(param) for param in entry.get("inputs", []))
    return f"{name}({inputs})"


def _entries(abi: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [entry for entry in abi if entry.get("type") == kind]


def function_selectors(abi: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Return (signature, 4-byte selector) pairs sorted by signature."""
    found = []
    for entry in _entries(abi, "function"):
        text = signature(entry)
        found.append((text, "0x" + keccak256(text.encode("utf-8")).hex()[:8]))
    return sorted(found, key=lambda item: item[0])


def event_topics(abi: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Return (signature, 32-byte topic0) pairs sorted by signature."""
    found = []
    for entry in _entries(abi, "event"):
        text = signature(entry)
        found.append((text, "0x" + keccak256(text.encode("utf-8")).hex()))
    return sorted(found, key=lambda item: item[0])
