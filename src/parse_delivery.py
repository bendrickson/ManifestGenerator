from __future__ import annotations

from pathlib import Path
from typing import List

from .model import LineItem, ParseOutput, DeliverableType, SubmissionStage
from .util import split_tokens, peel_suffix_tokens, core_tokens_to_shot


def parse_delivery(files: List[Path], default_stage: SubmissionStage) -> ParseOutput:
    ignored: List[Path] = []
    items: List[LineItem] = []

    for p in files:
        if not p.is_file():
            continue

        ext = p.suffix.lstrip(".").lower()
        stem = p.stem

        tokens = split_tokens(stem)
        core, info = peel_suffix_tokens(
            tokens,
            allow_version=True,
            allow_delivery_deliverables=True,
            allow_ref=True,           # if someone includes *_REF.mov in delivery folders
            allow_plate_variant=False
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

        # Only allowed delivery deliverables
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
            submission_stage=default_stage,  # editable in review
            source_paths=[p],
        )

        # strict rules
        if not li.version_number:
            li.errors.append("Missing version token (must be v/V + digits at end).")

        items.append(li)

    return ParseOutput(items=items, ignored_files=sorted(set(ignored)))