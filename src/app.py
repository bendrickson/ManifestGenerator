from __future__ import annotations
import sys
from pathlib import Path
from datetime import datetime
from PySide6 import QtWidgets

from .model import Preset, ManifestMeta, SubmissionStage
from .scan import scan_folder
from .parse_outgoing import parse_outgoing
from .parse_delivery import parse_delivery
from .csv_writer import write_manifest_csv
from .ui_dialog import StartDialog
from .ui_review import ReviewWindow
from .macos_style import apply_macos_app_style


def pick_folder_if_needed() -> Path | None:
    dlg = QtWidgets.QFileDialog()
    dlg.setFileMode(QtWidgets.QFileDialog.Directory)
    dlg.setOption(QtWidgets.QFileDialog.ShowDirsOnly, True)
    if dlg.exec():
        sel = dlg.selectedFiles()
        if sel:
            return Path(sel[0])
    return None


def main():
    app = QtWidgets.QApplication(sys.argv)

    # Folder input from args
    folder: Path | None = None
    if len(sys.argv) >= 2:
        # Finder may pass multiple; for v1 take the first
        folder = Path(sys.argv[1]).expanduser().resolve()
    if folder is None or not folder.exists():
        folder = pick_folder_if_needed()
    if folder is None:
        return 0

    # Start dialog
    d = StartDialog(folder_display=str(folder))
    if d.exec() != QtWidgets.QDialog.Accepted:
        return 0

    preset, vendor, package_type, stage_default, desc = d.values()
    
    if not desc:
        desc = folder.name

    today = datetime.now().strftime("%Y%m%d")

    # Scan + parse
    files = scan_folder(folder)

    if preset == Preset.OUTGOING_PULLS:
        stage_default = SubmissionStage.PLATE_DELIVERY  # enforce fixed stage
        parsed = parse_outgoing(files, fixed_stage=stage_default)
    else:
        parsed = parse_delivery(files, default_stage=stage_default)

    # Always show Review & Edit
    review = ReviewWindow(
        parent=None,
        preset=preset,
        items=parsed.items,
        ignored_files=[str(p.relative_to(folder)) for p in parsed.ignored_files],
    )
    if review.exec() != QtWidgets.QDialog.Accepted:
        return 0

    # Final validation again
    if any(it.errors for it in parsed.items):
        QtWidgets.QMessageBox.critical(None, "Errors", "Fix errors before generating.")
        return 1

    meta = ManifestMeta(
        preset=preset,
        vendor=vendor,
        package_type=package_type,
        package_description=desc,
        submission_date_yyyymmdd=today,
        default_stage=stage_default,
    )

    safe_name = folder.name.replace(" ", "_")
    out_csv = folder / f"{safe_name}_ManifestList.csv"
    write_manifest_csv(out_csv, meta, parsed.items)

    QtWidgets.QMessageBox.information(None, "Done", f"Wrote:\n{out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())