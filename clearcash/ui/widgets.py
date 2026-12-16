"""Reusable widgets: cards, results tree."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..core.cleaner import fmt_size
from ..i18n import t
from ..core.models import ScanTarget


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")


class StatCard(Card):
    def __init__(self, title: str, value: str = "-", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(2)
        self._title = QLabel(title)
        self._title.setObjectName("StatTitle")
        self._value = QLabel(value)
        self._value.setObjectName("StatValue")
        lay.addWidget(self._title)
        lay.addWidget(self._value)

    def set_value(self, value: str) -> None:
        self._value.setText(value)


class ResultsTree(QTreeWidget):
    """Applications (tri-state) -> cache folders (checkable)."""

    # (file count, bytes) of the checked folders. 'object' on purpose: a C int overflows above 2 GB
    # and crashed the program on large scans.
    selection_changed = Signal(object, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setColumnCount(4)
        self.setHeaderLabels([t("Application / folder"), t("Files"), t("Size"), t("Path")])
        self.setAlternatingRowColors(True)
        self.setUniformRowHeights(True)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setRootIsDecorated(True)
        hdr = self.header()
        hdr.setStretchLastSection(True)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.setColumnWidth(0, 330)
        self.setColumnWidth(1, 80)
        self.setColumnWidth(2, 110)
        self._targets: dict[str, ScanTarget] = {}
        self._building = False
        self.itemChanged.connect(self._on_item_changed)

    # ------------------------------------------------------------- populate
    def set_targets(self, targets: list[ScanTarget]) -> None:
        self._building = True
        self.clear()
        self._targets = {x.target_id: x for x in targets}
        groups: dict[str, list[ScanTarget]] = {}
        for tg in targets:
            groups.setdefault(tg.app_name, []).append(tg)
        ordered = sorted(groups.items(), key=lambda kv: -sum(x.size_bytes for x in kv[1]))
        for app, items in ordered:
            parent = QTreeWidgetItem(self)
            parent.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsSelectable
            )
            parent.setText(0, t(app))
            parent.setText(1, str(sum(x.file_count for x in items)))
            parent.setText(2, fmt_size(sum(x.size_bytes for x in items)))
            parent.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            parent.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            font = parent.font(0)
            font.setBold(True)
            parent.setFont(0, font)
            for tg in sorted(items, key=lambda x: -x.size_bytes):
                child = QTreeWidgetItem(parent)
                child.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable
                )
                child.setText(0, t(tg.label))
                child.setText(1, str(tg.file_count))
                child.setText(2, fmt_size(tg.size_bytes))
                child.setText(3, "\u200e" + tg.path)  # LRM keeps paths left-to-right in RTL mode
                child.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                child.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                tip = tg.path
                if tg.note:
                    tip += "\n" + t(tg.note)
                if tg.skipped_protected or tg.skipped_links or tg.skipped_recent:
                    tip += "\n" + t(
                        "Kept untouched: {p} protected, {l} links, {r} recently modified",
                        p=tg.skipped_protected, l=tg.skipped_links, r=tg.skipped_recent,
                    )
                if tg.requires_admin:
                    tip += "\n" + t("May need administrator rights - inaccessible files are skipped.")
                child.setToolTip(0, tip)
                child.setToolTip(3, tip)
                child.setData(0, Qt.ItemDataRole.UserRole, tg.target_id)
                child.setCheckState(0, Qt.CheckState.Checked if tg.selected else Qt.CheckState.Unchecked)
            parent.setExpanded(True)
        self._building = False
        self._emit_selection()

    # ------------------------------------------------------------ selection
    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._building or column != 0:
            return
        tid = item.data(0, Qt.ItemDataRole.UserRole)
        if tid in self._targets:
            self._targets[tid].selected = item.checkState(0) == Qt.CheckState.Checked
        self._emit_selection()

    def _emit_selection(self) -> None:
        chosen = self.selected_targets()
        self.selection_changed.emit(sum(x.file_count for x in chosen), sum(x.size_bytes for x in chosen))

    def selected_targets(self) -> list[ScanTarget]:
        return [x for x in self._targets.values() if x.selected]

    def set_all_checked(self, checked: bool) -> None:
        self._building = True
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.topLevelItemCount()):
            parent = self.topLevelItem(i)
            for j in range(parent.childCount()):
                child = parent.child(j)
                child.setCheckState(0, state)
                tid = child.data(0, Qt.ItemDataRole.UserRole)
                if tid in self._targets:
                    self._targets[tid].selected = checked
            parent.setCheckState(0, state)
        self._building = False
        self._emit_selection()
