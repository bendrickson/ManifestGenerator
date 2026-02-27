from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

from .model import LineItem, ParseOutput, DeliverableType, SubmissionStage
from .util import (
    split_tokens,
    peel_suffix_tokens,
    core_tokens_to_shot,
    frames_are_consecutive,
    SEQUENCE_EXTS,
    ASSET_EXTS,
    SINGLE_FILE_EXTS,
    SEQ_FRAME_RE,
    SEQ_FRAME_UNDERSCORE_RE,
)


def parse_delivery(files: List[Path], default_stage: SubmissionStage) -> ParseOutput:
    ignored: List[Path] = []
    items: List[LineItem] = []

    # --- Pass 1: group image sequences ---
    # Dot-delimited (e.g. name.1001.exr): unambiguous — single-frame groups allowed.
    # Underscore-delimited (e.g. name_1001.exr): ambiguous — shot codes can also end in
    # digits, so 2+ consecutive files are required before treating as a sequence.
    # The consecutive-increment check is the primary determinant.
    dot_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = {}
    underscore_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = {}
    single_files: List[Path] = []

    for p in files:
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        stem = p.stem

        if ext in SEQUENCE_EXTS:
            m = SEQ_FRAME_RE.match(stem)
            if m:
                key = (m.group("prefix"), ext.lstrip("."))
                dot_groups.setdefault(key, []).append((p, int(m.group("frame"))))
                continue
            m = SEQ_FRAME_UNDERSCORE_RE.match(stem)
            if m:
                key = (m.group("prefix"), ext.lstrip("."))
                underscore_groups.setdefault(key, []).append((p, int(m.group("frame"))))
                continue

        # Non-image file, or image with no detectable frame suffix → single file
        single_files.append(p)

    # Confirm underscore groups only when 2+ files are consecutive.
    # A single image file with a trailing number is a shot, not a sequence.
    seq_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = dict(dot_groups)
    for key, pf in underscore_groups.items():
        frames = [fr for _, fr in pf]
        if len(frames) >= 2 and frames_are_consecutive(frames):
            seq_groups[key] = pf
        else:
            single_files.extend(p for p, _ in pf)

    # --- Process confirmed sequences as single line items ---
    for (prefix, ext), pf in sorted(seq_groups.items(), key=lambda x: x[0][0]):
        frames = [fr for _, fr in pf]
        if not frames_are_consecutive(frames):
            ignored.extend([p for p, _ in pf])
            continue

        tokens = split_tokens(prefix)
        core, info = peel_suffix_tokens(
            tokens,
            allow_version=True,
            allow_delivery_deliverables=True,
            allow_ref=True,
            allow_plate_variant=False,
        )

        if info.get("is_ref"):
            ignored.extend([p for p, _ in pf])
            continue

        shot = core_tokens_to_shot(core)
        if not shot:
            ignored.extend([p for p, _ in pf])
            continue

        ver = info.get("version")
        deliverable = info.get("deliverable") or DeliverableType.MAIN_COMP.value
        if deliverable not in (
            DeliverableType.MAIN_COMP.value,
            DeliverableType.MATTE.value,
            DeliverableType.TEXTLESS.value,
        ):
            deliverable = DeliverableType.MAIN_COMP.value

        frames_sorted = sorted(set(frames))
        li = LineItem(
            shot_code=shot,
            deliverable_type=deliverable,
            version_number=ver or "",
            file_name=prefix,
            fmt=ext,
            submission_note=f"Frames {frames_sorted[0]}–{frames_sorted[-1]}",
            submission_stage=default_stage,
            source_paths=[p for p, _ in pf],
        )
        if not li.version_number:
            li.errors.append("Missing version token (must be v/V + digits at end).")
        items.append(li)

    # --- Process single files ---
    _KNOWN_SINGLE_EXTS = SEQUENCE_EXTS | ASSET_EXTS | SINGLE_FILE_EXTS
    for p in sorted(single_files):
        if p.suffix.lower() not in _KNOWN_SINGLE_EXTS:
            ignored.append(p)
            continue

        ext = p.suffix.lstrip(".").lower()
        stem = p.stem

        tokens = split_tokens(stem)
        core, info = peel_suffix_tokens(
            tokens,
            allow_version=True,
            allow_delivery_deliverables=True,
            allow_ref=True,
            allow_plate_variant=False,
        )

        if info.get("is_ref"):
            ignored.append(p)
            continue

        shot = core_tokens_to_shot(core)
        if not shot:
            ignored.append(p)
            continue

        ver = info.get("version")
        deliverable = info.get("deliverable") or DeliverableType.MAIN_COMP.value
        if deliverable not in (
            DeliverableType.MAIN_COMP.value,
            DeliverableType.MATTE.value,
            DeliverableType.TEXTLESS.value,
        ):
            deliverable = DeliverableType.MAIN_COMP.value

        modifiers = info.get("modifiers") or []
        note = ""
        if modifiers:
            note = "Modifiers: " + " ".join(modifiers)

        li = LineItem(
            shot_code=shot,
            deliverable_type=deliverable,
            version_number=ver or "",
            file_name=stem,
            fmt=ext,
            submission_note=note,
            submission_stage=default_stage,
            source_paths=[p],
        )
        if not li.version_number:
            li.errors.append("Missing version token (must be v/V + digits at end).")
        items.append(li)

    return ParseOutput(items=items, ignored_files=sorted(set(ignored)))
