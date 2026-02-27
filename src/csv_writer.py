from __future__ import annotations
import csv
from pathlib import Path
from .model import ManifestMeta, LineItem

def write_manifest_csv(out_path: Path, meta: ManifestMeta, items: list[LineItem]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)

        # Row 1 labels (7 columns)
        w.writerow(["Package Type:", "Submission Date:", "Vendor:", "Package Description:", "", "", ""])
        # Row 2 values
        w.writerow([meta.package_type, meta.submission_date_yyyymmdd, meta.vendor, meta.package_description, "", "", ""])
        # Row 3 blank
        w.writerow(["", "", "", "", "", "", ""])
        # Row 4 header
        w.writerow(["Shot Code", "Deliverable Type", "Version Number", "File Name", "Format", "Submission Note", "Submission Stage"])

        for it in items:
            w.writerow([
                it.shot_code,
                it.deliverable_type,
                it.version_number,
                it.file_name,
                it.fmt,
                it.submission_note,
                it.submission_stage.value if hasattr(it.submission_stage, "value") else str(it.submission_stage),
            ])