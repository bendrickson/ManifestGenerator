from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple, List, Dict

# ----- Token rules (suffix-only) -----

DELIVERY_DELIVERABLE_TOKENS = {
    "matte": "Matte",
    "textless": "Textless",
}
REF_TOKENS = {"ref", "reference"}

VERSION_TOKEN_RE = re.compile(r"(?i)^v\d+$")  # v1, V01, v001, etc.

# Plate variant (Outgoing): single trailing letter token, e.g. _A / _B
PLATE_VARIANT_RE = re.compile(r"^[A-Za-z]$")

# Sequence frame: MUST be dot + digits at end of stem (before extension)
SEQ_FRAME_RE = re.compile(r"^(?P<prefix>.+)\.(?P<frame>\d{3,8})$")

ASSET_EXTS = {".cube", ".cdl", ".edl", ".avb"}
SEQUENCE_EXTS = {".exr", ".dpx", ".tif", ".tiff", ".png", ".jpg", ".jpeg"}  # extend if needed


def is_hidden(p: Path) -> bool:
    return any(part.startswith(".") for part in p.parts)


def split_tokens(stem: str) -> List[str]:
    # split on underscores/hyphens; do not split on dots (dots are used for frame parsing)
    return [t for t in re.split(r"[_\-]+", stem) if t]


def detect_sequence_prefix_and_frame(stem: str) -> Optional[Tuple[str, int]]:
    """
    Only matches <prefix>.<frame> at end of stem (dot required).
    Example: ABC_010_0010_A.1001 -> ("ABC_010_0010_A", 1001)
    """
    m = SEQ_FRAME_RE.match(stem)
    if not m:
        return None
    return m.group("prefix"), int(m.group("frame"))


def frames_are_consecutive(frames: List[int]) -> bool:
    if len(frames) < 2:
        return True  # 1-frame "sequence" is allowed (edge case)
    frames_sorted = sorted(set(frames))
    return all((b - a) == 1 for a, b in zip(frames_sorted, frames_sorted[1:]))


def peel_suffix_tokens(
    tokens: List[str],
    *,
    allow_version: bool,
    allow_delivery_deliverables: bool,
    allow_ref: bool,
    allow_plate_variant: bool,
    allow_freeform_modifiers: bool = False,
) -> Tuple[List[str], Dict[str, object]]:
    """
    Right-to-left peel of known suffix tokens ONLY.

    Important behavior:
    - We do NOT peel arbitrary tokens as modifiers by default.
    - If allow_freeform_modifiers=True, we will only peel unknown tokens
      as modifiers AFTER at least one known suffix token has been peeled.
      This prevents stripping normal shot codes like TPL_202_0010.
    """
    info: Dict[str, object] = {"modifiers": []}
    i = len(tokens) - 1

    peeled_any_known = False

    while i >= 0:
        t = tokens[i]
        tl = t.lower()

        # REF marker
        if allow_ref and tl in REF_TOKENS:
            info["is_ref"] = True
            peeled_any_known = True
            i -= 1
            continue

        # Delivery deliverables
        if allow_delivery_deliverables and tl in DELIVERY_DELIVERABLE_TOKENS:
            info["deliverable"] = DELIVERY_DELIVERABLE_TOKENS[tl]
            peeled_any_known = True
            i -= 1
            continue

        # Version token
        if allow_version and VERSION_TOKEN_RE.match(t):
            info["version"] = "v" + t[1:]
            peeled_any_known = True
            i -= 1
            continue

        # Plate variant
        if allow_plate_variant and PLATE_VARIANT_RE.match(t):
            info["plate_variant"] = t
            peeled_any_known = True
            i -= 1
            continue

        # Freeform modifiers: only allowed if we've already peeled something known
        if allow_freeform_modifiers and peeled_any_known:
            info["modifiers"].insert(0, t)
            i -= 1
            continue

        # Stop at first non-peelable token
        break

    core = tokens[: i + 1] if i >= 0 else []
    return core, info


def core_tokens_to_shot(core_tokens: List[str]) -> Optional[str]:
    """
    Convert remaining core tokens into shot code.
    Sanity: at least 2 tokens and at least one token contains a digit.
    """
    if len(core_tokens) < 2:
        return None
    if not any(any(ch.isdigit() for ch in tok) for tok in core_tokens):
        return None
    return "_".join(core_tokens)