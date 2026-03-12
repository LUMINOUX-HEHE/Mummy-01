"""Utilities for extracting valid JSON objects from noisy model responses."""

from __future__ import annotations

import json
import re
from typing import Any, Callable, List, Optional


JsonValidator = Optional[Callable[[Any], bool]]


def strip_reasoning_blocks(content: Any) -> str:
    """Remove model reasoning blocks and normalize the response to text."""
    text = str(content or "")
    if not text.strip():
        return ""
    return re.sub(r'<think>[\s\S]*?</think>\s*', '', text).strip()


def extract_json_objects(response_content: Any, validator: JsonValidator = None) -> List[Any]:
    """Extract valid JSON objects from fenced or mixed-content model output."""
    cleaned = strip_reasoning_blocks(response_content)
    if not cleaned:
        return []

    parsed_objects: List[Any] = []
    seen_fingerprints = set()

    for candidate in _build_json_candidates(cleaned):
        for parsed in _parse_candidate_objects(candidate, validator):
            fingerprint = _fingerprint_json(parsed)
            if fingerprint in seen_fingerprints:
                continue
            seen_fingerprints.add(fingerprint)
            parsed_objects.append(parsed)

    return parsed_objects


def extract_first_json_object(response_content: Any, validator: JsonValidator = None) -> Optional[Any]:
    """Return the first valid JSON object parsed from a model response."""
    objects = extract_json_objects(response_content, validator=validator)
    if not objects:
        return None
    return objects[0]


def _build_json_candidates(cleaned: str) -> List[str]:
    candidates: List[str] = []

    fenced_blocks = re.findall(
        r'```(?:json)?\s*([\s\S]*?)```',
        cleaned,
        flags=re.IGNORECASE,
    )
    candidates.extend(block.strip() for block in fenced_blocks if block.strip())

    open_fence_match = re.search(r'```(?:json)?\s*', cleaned, flags=re.IGNORECASE)
    if open_fence_match:
        trailing_after_fence = cleaned[open_fence_match.end():].strip()
        if trailing_after_fence:
            candidates.append(trailing_after_fence)

    candidates.append(cleaned)
    return candidates


def _parse_candidate_objects(candidate: str, validator: JsonValidator) -> List[Any]:
    parsed_objects: List[Any] = []
    stripped = candidate.strip()
    if not stripped:
        return parsed_objects

    direct = _try_load_json(stripped)
    if _is_valid_json_match(direct, validator):
        parsed_objects.append(direct)

    for json_text in _extract_balanced_json_objects(stripped):
        parsed = _try_load_json(json_text)
        if _is_valid_json_match(parsed, validator):
            parsed_objects.append(parsed)

    return parsed_objects


def _try_load_json(candidate: str) -> Optional[Any]:
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return None


def _is_valid_json_match(parsed: Any, validator: JsonValidator) -> bool:
    if parsed is None:
        return False
    if validator is None:
        return True
    return bool(validator(parsed))


def _fingerprint_json(parsed: Any) -> str:
    try:
        return json.dumps(parsed, sort_keys=True)
    except TypeError:
        return repr(parsed)


def _extract_balanced_json_objects(text: str) -> List[str]:
    objects: List[str] = []
    start_index: Optional[int] = None
    depth = 0
    in_string = False
    escape_next = False

    for index, char in enumerate(text):
        if in_string:
            if escape_next:
                escape_next = False
            elif char == '\\':
                escape_next = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            continue

        if char == '{':
            if depth == 0:
                start_index = index
            depth += 1
            continue

        if char == '}' and depth > 0:
            depth -= 1
            if depth == 0 and start_index is not None:
                objects.append(text[start_index:index + 1])
                start_index = None

    return objects
