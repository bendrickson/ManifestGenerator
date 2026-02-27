from __future__ import annotations
from PySide6 import QtCore, QtWidgets
from .model import LineItem, SubmissionStage, Preset

class LineItemModel(QtCore.QAbstractTableModel):
    COLS = ["Shot Code", "Deliverable Type", "Version Number", "File Name", "Format", "Submission Note", "Submission Stage", "Errors"]

    def __init__(self, items: list[LineItem], preset: Preset):
        super().__init__()
        self.items = items
        self.preset = preset

    def rowCount(self, parent=QtCore.QModelIndex()) -> int:
        return len(self.items)

    def columnCount(self, parent=QtCore.QModelIndex()) -> int:
        return len(self.COLS)

    def data(self, index, role=QtCore.Qt.DisplayRole):
        if not index.isValid():
            return None
        it = self.items[index.row()]
        col = index.column()

        if role in (QtCore.Qt.DisplayRole, QtCore.Qt.EditRole):
            if col == 0: return it.shot_code
            if col == 1: return it.deliverable_type
            if col == 2: return it.version_number
            if col == 3: return it.file_name
            if col == 4: return it.fmt
            if col == 5: return it.submission_note
            if col == 6: return it.submission_stage.value
            if col == 7: return "; ".join(it.errors)
        if role == QtCore.Qt.ToolTipRole and col == 7:
            return "\n".join(it.errors)
        return None

    def headerData(self, section, orientation, role):
        if orientation == QtCore.Qt.Horizontal:
            if role == QtCore.Qt.DisplayRole:
                return self.COLS[section]
            if role == QtCore.Qt.TextAlignmentRole:
                return int(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
            return None
        if role == QtCore.Qt.DisplayRole:
            return str(section + 1)
        return None

    def flags(self, index):
        if not index.isValid():
            return QtCore.Qt.ItemIsEnabled
        base = super().flags(index)
        col = index.column()
        if col == 6:
            # Stage editable only for Delivery preset; Outgoing fixed.
            if self.preset == Preset.DELIVERY:
                return base | QtCore.Qt.ItemIsEditable | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled
            return base | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled
        return base | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled

    def setData(self, index, value, role=QtCore.Qt.EditRole):
        if role != QtCore.Qt.EditRole:
            return False
        it = self.items[index.row()]
        if index.column() == 6:
            it.submission_stage = SubmissionStage(value)
            self.dataChanged.emit(index, index, [QtCore.Qt.DisplayRole])
            return True
        return False
    
    def sort(self, column, order):
        reverse = (order == QtCore.Qt.DescendingOrder)

        def sort_key(item):
            if column == 0:
                return item.shot_code or ""
            if column == 1:
                return item.deliverable_type or ""
            if column == 2:
                return item.version_number or ""
            if column == 3:
                return item.file_name or ""
            if column == 4:
                return item.fmt or ""
            if column == 5:
                return item.submission_note or ""
            if column == 6:
                return item.submission_stage.value if hasattr(item.submission_stage, "value") else ""
            return ""

        self.layoutAboutToBeChanged.emit()
        self.items.sort(key=sort_key, reverse=reverse)
        self.layoutChanged.emit()


class StageDelegate(QtWidgets.QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        combo = QtWidgets.QComboBox(parent)
        combo.addItems([s.value for s in SubmissionStage])
        return combo

    def setEditorData(self, editor, index):
        editor.setCurrentText(index.data(QtCore.Qt.DisplayRole))

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText(), QtCore.Qt.EditRole)


class ReviewWindow(QtWidgets.QDialog):
    def __init__(self, parent, preset: Preset, items: list[LineItem], ignored_files: list[str]):
        super().__init__(parent)
        self.setWindowTitle("Review & Edit Manifest Items")
        self.setMinimumSize(980, 600)
        self.preset = preset
        self.items = items

        self.model = LineItemModel(items, preset)

        self.table = QtWidgets.QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        self.table.sortByColumn(0, QtCore.Qt.AscendingOrder)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.setCornerButtonEnabled(False)
        self.table.setWordWrap(False)

        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)

        hh = self.table.horizontalHeader()
        hh.setSectionsMovable(False)   # mac tables usually fixed order
        hh.setStretchLastSection(False)

        # Allow manual resizing by default
        hh.setSectionResizeMode(QtWidgets.QHeaderView.Interactive)

        # Optional: smarter defaults per column
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)  # Shot
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)  # Type
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)  # Version
        hh.setSectionResizeMode(3, QtWidgets.QHeaderView.Interactive)       # File Name
        hh.setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeToContents)  # Format
        hh.setSectionResizeMode(5, QtWidgets.QHeaderView.Interactive)       # Note
        hh.setSectionResizeMode(6, QtWidgets.QHeaderView.ResizeToContents)  # Stage
        hh.setSectionResizeMode(7, QtWidgets.QHeaderView.Interactive)       # Errors


        # Stage dropdown delegate for stage column
        self.table.setItemDelegateForColumn(6, StageDelegate(self.table))

        # Bulk apply controls
        bulk_row = QtWidgets.QHBoxLayout()
        bulk_row.addWidget(QtWidgets.QLabel("Set stage for selected:"))
        self.bulk_stage = QtWidgets.QComboBox()
        self.bulk_stage.addItems([s.value for s in SubmissionStage])
        bulk_row.addWidget(self.bulk_stage)
        self.apply_selected_btn = QtWidgets.QPushButton("Apply")
        self.apply_all_btn = QtWidgets.QPushButton("Apply to all")
        bulk_row.addWidget(self.apply_selected_btn)
        bulk_row.addWidget(self.apply_all_btn)
        bulk_row.addStretch(1)

        self.apply_selected_btn.clicked.connect(self.apply_selected_stage)
        self.apply_all_btn.clicked.connect(self.apply_all_stage)

        # Ignored files (collapsible)
        self.ignored = QtWidgets.QTextEdit()
        self.ignored.setReadOnly(True)
        self.ignored.setPlainText("\n".join(ignored_files) if ignored_files else "(none)")
        self.ignored.setMinimumHeight(120)

        self.ignored_toggle = QtWidgets.QToolButton()
        self.ignored_toggle.setText("Ignored Files (not in manifest)")
        self.ignored_toggle.setCheckable(True)
        self.ignored_toggle.setChecked(False)
        self.ignored_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.ignored_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.ignored_toggle.toggled.connect(self._toggle_ignored)

        self.ignored_container = QtWidgets.QWidget()
        ig_layout = QtWidgets.QVBoxLayout(self.ignored_container)
        ig_layout.setContentsMargins(0, 0, 0, 0)
        ig_layout.addWidget(self.ignored)
        self.ignored_container.setVisible(False)

        # Errors summary + generate button
        self.error_label = QtWidgets.QLabel("")
        self.error_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.error_label.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred
        )
        self.generate_btn = QtWidgets.QPushButton("Generate CSV")
        self.cancel_btn = QtWidgets.QPushButton("Cancel")

        self.generate_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addWidget(self.error_label, 1)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.generate_btn)

        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addLayout(bulk_row)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.ignored_toggle)
        layout.addWidget(self.ignored_container)
        layout.addLayout(btn_row)
        self.setLayout(layout)

        self.refresh_validation()

    def apply_selected_stage(self):
        if self.preset != Preset.DELIVERY:
            return
        stage = SubmissionStage(self.bulk_stage.currentText())
        for idx in self.table.selectionModel().selectedRows():
            model_idx = self.model.index(idx.row(), 6)
            self.model.setData(model_idx, stage.value)
        self.refresh_validation()

    def apply_all_stage(self):
        if self.preset != Preset.DELIVERY:
            return
        stage = SubmissionStage(self.bulk_stage.currentText())
        for r in range(self.model.rowCount()):
            model_idx = self.model.index(r, 6)
            self.model.setData(model_idx, stage.value)
        self.refresh_validation()

    def refresh_validation(self):
        # Disable Generate if any errors exist
        errs = sum(1 for it in self.items if it.errors)
        if errs:
            self.error_label.setText(f"Fix errors before generating ({errs} item(s) have issues).")
            self.generate_btn.setEnabled(False)
        else:
            self.error_label.setText("Ready to generate.")
            self.generate_btn.setEnabled(True)
    
    def _toggle_ignored(self, checked: bool):
        self.ignored_container.setVisible(checked)
        self.ignored_toggle.setArrowType(QtCore.Qt.DownArrow if checked else QtCore.Qt.RightArrow)