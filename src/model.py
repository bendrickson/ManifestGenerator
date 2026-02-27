from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Tuple


class Preset(str, Enum):
    OUTGOING_PULLS = "Outgoing Pulls (Plates)"
    DELIVERY = "Delivery Manifest (Internal/Vendor-style)"


class PackageType(str, Enum):
    PULLS = "Pulls"
    REVIEW = "Review"
    FINAL = "Final"


class SubmissionStage(str, Enum):
    PLATE_DELIVERY = "Plate Delivery"
    REVIEW = "Review"
    APPROVED_FINAL = "Approved Final"
    QC_FIX = "QC Fix"


class DeliverableType(str, Enum):
    # Outgoing
    PLATE = "Plate"
    ASSET = "Asset"
    # Delivery
    MAIN_COMP = "Main Comp"
    MATTE = "Matte"
    TEXTLESS = "Textless"


@dataclass
class AppConfig:
    # Allowed stage values shown in UI; Outgoing preset will be fixed to PLATE_DELIVERY.
    stage_values: Tuple[SubmissionStage, ...] = (
        SubmissionStage.PLATE_DELIVERY,
        SubmissionStage.REVIEW,
        SubmissionStage.APPROVED_FINAL,
        SubmissionStage.QC_FIX,
    )


@dataclass
class ManifestMeta:
    preset: Preset
    vendor: str
    package_type: str
    package_description: str
    submission_date_yyyymmdd: str
    default_stage: SubmissionStage


@dataclass
class LineItem:
    # What ends up as one row in the manifest
    shot_code: str  # blank allowed for global Asset rows
    deliverable_type: str
    version_number: str
    file_name: str
    fmt: str
    submission_note: str
    submission_stage: SubmissionStage  # editable per-row in review
    source_paths: List[Path] = field(default_factory=list)  # for debugging / traceability

    # Validation errors for strict mode
    errors: List[str] = field(default_factory=list)


@dataclass
class ParseOutput:
    items: List[LineItem]
    ignored_files: List[Path]