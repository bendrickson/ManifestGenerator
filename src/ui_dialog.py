from __future__ import annotations
from PySide6 import QtCore, QtWidgets
from .model import Preset, PackageType, SubmissionStage

class StartDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, folder_display: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Generate Manifest CSV")
        self.setMinimumWidth(560)

        form = QtWidgets.QFormLayout()
        form.setLabelAlignment(QtCore.Qt.AlignLeft)
        form.setFormAlignment(QtCore.Qt.AlignTop)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)

        self.preset = QtWidgets.QComboBox()
        self.preset.addItems([p.value for p in Preset])
        form.addRow("Preset", self.preset)

        self.vendor = QtWidgets.QLineEdit()
        self.vendor.setPlaceholderText("Required")
        form.addRow("Vendor", self.vendor)
        self.vendor.textChanged.connect(self._validate)

        self.package_type = QtWidgets.QComboBox()
        self.package_type.addItems([PackageType.PULLS.value, PackageType.REVIEW.value, PackageType.FINAL.value])
        form.addRow("Package Type", self.package_type)

        self.stage = QtWidgets.QComboBox()
        self.stage.addItems([s.value for s in SubmissionStage])
        form.addRow("Default Submission Stage", self.stage)

        self.desc = QtWidgets.QLineEdit()
        self.desc.setPlaceholderText("Optional (defaults to folder name)")
        form.addRow("Package Description", self.desc)

        if folder_display:
            folder = QtWidgets.QLineEdit(folder_display)
            folder.setReadOnly(True)
            form.addRow("Folder", folder)

        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        btns.setCenterButtons(False)  # mac default: right-aligned cluster
        self.ok_button = btns.button(QtWidgets.QDialogButtonBox.Ok)
        self.ok_button.setEnabled(False)
        self.ok_button.setDefault(True)

        self.ok_button = btns.button(QtWidgets.QDialogButtonBox.Ok)
        self.ok_button.setEnabled(False)  # start disabled until vendor filled

        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)

        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)
        layout.addLayout(form)
        layout.addWidget(btns)
        self.setLayout(layout)

        self.preset.currentIndexChanged.connect(self._on_preset_changed)
        self._on_preset_changed()
        self._validate()

    def _on_preset_changed(self):
        preset = Preset(self.preset.currentText())
        self.package_type.clear()
        if preset == Preset.OUTGOING_PULLS:
            self.package_type.addItems([PackageType.PULLS.value])
            # stage fixed to Plate Delivery
            self.stage.setCurrentText(SubmissionStage.PLATE_DELIVERY.value)
            self.stage.setEnabled(False)
        else:
            self.package_type.addItems([PackageType.REVIEW.value, PackageType.FINAL.value])
            self.stage.setEnabled(True)

    def _validate(self):
        vendor_ok = bool(self.vendor.text().strip())
        self.ok_button.setEnabled(vendor_ok)

    def values(self):
        preset = Preset(self.preset.currentText())
        vendor = self.vendor.text().strip()
        package_type = self.package_type.currentText()
        stage = SubmissionStage(self.stage.currentText())
        desc = self.desc.text().strip()
        return preset, vendor, package_type, stage, desc
    