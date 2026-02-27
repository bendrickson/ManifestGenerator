from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

from .model import LineItem, ParseOutput, DeliverableType, SubmissionStage
from .util import (
    split_tokens,
    frames_are_consecutive,
    peel_suffix_tokens,
    core_tokens_to_shot,
    ASSET_EXTS,
    SEQUENCE_EXTS,
    SINGLE_FILE_EXTS,
    SEQ_FRAME_RE,
    SEQ_FRAME_UNDERSCORE_RE,
)


def parse_outgoing(files: List[Path], fixed_stage: SubmissionStage) -> ParseOutput:
    ignored: List[Path] = []

    # --- Pass 1: collect plates (single files + sequences) and build shot set ---
    # Dot-delimited (e.g. name.1001.exr): unambiguous — single-frame groups allowed.
    # Underscore-delimited (e.g. name_1001.exr): ambiguous — shot codes can also end in
    # digits, so 2+ consecutive files are required before treating as a sequence.
    # The consecutive-increment check is the primary determinant.
    dot_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = {}
    underscore_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = {}
    plate_files: List[Path] = []

    for p in files:
        ext = p.suffix.lower()
        stem = p.stem  # without extension

        # ignore assets here; handled in pass 2
        if ext in ASSET_EXTS:
            continue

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

        # .mov: could be ref or plate. Determine by suffix token REF/Reference only.
        if ext == ".mov":
            tokens = split_tokens(stem)
            core, info = peel_suffix_tokens(
                tokens,
                allow_version=False,
                allow_delivery_deliverables=False,
                allow_ref=True,
                allow_plate_variant=False,
            )
            if info.get("is_ref"):
                # refs are not plates; handled in pass 2
                continue

        # Only recognised single-file formats can be plates; anything else (e.g. .csv,
        # .txt, manifest files) is ignored immediately rather than reaching shot parsing.
        if ext in SINGLE_FILE_EXTS:
            plate_files.append(p)
        else:
            ignored.append(p)

    # Confirm underscore groups only when 2+ files are consecutive.
    # A single image file with a trailing number is a plate, not a sequence.
    seq_groups: Dict[Tuple[str, str], List[Tuple[Path, int]]] = dict(dot_groups)
    for key, pf in underscore_groups.items():
        frames = [fr for _, fr in pf]
        if len(frames) >= 2 and frames_are_consecutive(frames):
            seq_groups[key] = pf
        else:
            plate_files.extend(p for p, _ in pf)

    # Build plate entries and shot set
    plate_entries: List[dict] = []
    shot_set: set[str] = set()

    # sequences => plate entries
    for (prefix, fmt), pf in sorted(seq_groups.items(), key=lambda x: x[0][0]):
        frames = [fr for _, fr in pf]
        if not frames_are_consecutive(frames):
            # Not a valid sequence per your rules
            # Mark the entire group as ignored (strict) by ignoring its members; advanced mode will show errors later
            ignored.extend([p for p, _ in pf])
            continue

        tokens = split_tokens(prefix)
        core, info = peel_suffix_tokens(
            tokens,
            allow_version=False,
            allow_delivery_deliverables=False,
            allow_ref=False,
            allow_plate_variant=True,
        )
        shot = core_tokens_to_shot(core)
        if not shot:
            ignored.extend([p for p, _ in pf])
            continue

        # file_name should be prefix without ".frame" (already), keep _A/_B if present
        stream_name = prefix
        shot_set.add(shot)
        plate_entries.append({
            "shot": shot,
            "stream": stream_name,
            "fmt": fmt,
            "frames": sorted(set(frames)),
            "paths": [p for p, _ in pf],
        })

    # single-file plates
    for p in sorted(plate_files):
        ext = p.suffix.lower()
        stem = p.stem

        tokens = split_tokens(stem)
        core, info = peel_suffix_tokens(
            tokens,
            allow_version=False,
            allow_delivery_deliverables=False,
            allow_ref=True,          # so *_REF.mov doesn't become a plate
            allow_plate_variant=True,
        )
        if info.get("is_ref"):
            continue  # ref handled in pass 2

        shot = core_tokens_to_shot(core)
        if not shot:
            ignored.append(p)
            continue

        shot_set.add(shot)
        plate_entries.append({
            "shot": shot,
            "stream": stem,  # for single-file plates, file_name is stem
            "fmt": ext.lstrip("."),
            "frames": None,
            "paths": [p],
        })

    stream_set = {pe["stream"] for pe in plate_entries}
    stream_assets: Dict[str, List[str]] = {s: [] for s in stream_set}

    # --- Pass 2: collect assets and associate using shot_set ---
    # per-shot attachments: shot -> list of filenames by label
    shot_assets: Dict[str, List[str]] = {s: [] for s in shot_set}
    # global assets: list of (path, label)
    global_assets: List[Tuple[Path, str]] = []

    def add_asset_label(ext: str, stem: str) -> str:
        if ext == ".cube":
            return "LUT"
        if ext == ".cdl":
            return "CDL"
        if ext == ".edl":
            return "EDL"
        if ext == ".avb":
            return "AVB"
        if ext == ".mov":
            return "REF"
        return "ASSET"

    for p in files:
        ext = p.suffix.lower()
        stem = p.stem

        is_asset_ext = ext in ASSET_EXTS
        is_ref_mov = (ext == ".mov")

        if not is_asset_ext and not is_ref_mov:
            continue
        # default: asset attaches at shot-level unless we can resolve a specific plate stream
        shot_guess = None
        stream_guess = None
        
        # For .mov, only treat as REF asset if suffix token REF/Reference is present
        if ext == ".mov":
            tokens = split_tokens(stem)
            core, info = peel_suffix_tokens(
                tokens,
                allow_version=False,
                allow_delivery_deliverables=False,
                allow_ref=True,
                allow_plate_variant=False,
            )
            if not info.get("is_ref"):
                continue  # it's a plate movie (already handled in pass 1)

            shot_guess = core_tokens_to_shot(core)
        else:
            tokens = split_tokens(stem)
            core, info = peel_suffix_tokens(
                tokens,
                allow_version=False,
                allow_delivery_deliverables=False,
                allow_ref=False,
                allow_plate_variant=True,
            )
            shot_guess = core_tokens_to_shot(core)
            variant = info.get("plate_variant")
            stream_guess = f"{shot_guess}_{variant}" if (shot_guess and variant) else None

        label = add_asset_label(ext, stem)

        if shot_guess and shot_guess in shot_set:
            # If it matches a specific plate stream (e.g. BL_000_022_A), attach only there
            if stream_guess and stream_guess in stream_set:
                stream_assets[stream_guess].append(f"{label}: {p.name}")
            else:
                # Otherwise attach at base-shot level (will apply to all streams)
                shot_assets[shot_guess].append(f"{label}: {p.name}")
        else:
            global_assets.append((p, f"Global {label}"))

    # --- Build final LineItems: plates + global assets ---
    items: List[LineItem] = []

    for pe in plate_entries:
        shot = pe["shot"]
        stream = pe["stream"]
        fmt = pe["fmt"]
        frames = pe["frames"]

        note_parts: List[str] = []
        if frames:
            note_parts.append(f"Frames {frames[0]}–{frames[-1]}")
        # attach shot assets
        note_parts.extend(stream_assets.get(stream, []))
        note_parts.extend(shot_assets.get(shot, []))

        li = LineItem(
            shot_code=shot,
            deliverable_type=DeliverableType.PLATE.value,
            version_number="",
            file_name=stream,
            fmt=fmt,
            submission_note="; ".join(note_parts).strip(),
            submission_stage=fixed_stage,
            source_paths=pe["paths"],
        )
        # strict validation
        if not li.shot_code:
            li.errors.append("Missing Shot Code for plate.")
        if not li.file_name:
            li.errors.append("Missing File Name for plate.")
        if not li.fmt:
            li.errors.append("Missing Format/extension.")
        items.append(li)

    for p, note in sorted(global_assets, key=lambda x: x[0].name.lower()):
        items.append(LineItem(
            shot_code="",
            deliverable_type=DeliverableType.ASSET.value,
            version_number="",
            file_name=p.stem,
            fmt=p.suffix.lstrip(".").lower(),
            submission_note=note,
            submission_stage=fixed_stage,
            source_paths=[p],
        ))

    return ParseOutput(items=items, ignored_files=sorted(set(ignored)))