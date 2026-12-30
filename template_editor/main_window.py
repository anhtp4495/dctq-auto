"""Main window for browsing and editing template JSON files."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import QSettings, QStringListModel, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMenu, QMessageBox, QPushButton, QSpinBox, QSplitter,
    QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from PIL import Image

from template_editor.image_preview import ImagePreview


REPO_ROOT = Path(__file__).resolve().parents[1]
APP_DATA_DIR = Path(os.getenv("APPDATA") or (Path.home() / "AppData" / "Roaming")) / "DCTQAuto"
SETTINGS_PATH = APP_DATA_DIR / "template_editor_settings.ini"
RECT_KEYS = ("top", "left", "right", "bottom")
MATCH_METHODS = ("TM_CCOEFF_NORMED", "TM_CCORR_NORMED", "TM_SQDIFF_NORMED")


def _pack_rectangles(items: list[dict], padding: int = 2) -> tuple[tuple[int, int], dict[str, tuple[int, int]]]:
    """Pack image rectangles with MaxRects Best Short Side Fit."""
    if not items:
        raise ValueError("Không có ảnh template để ghép.")

    packed_items = [
        {
            "key": item["key"],
            "width": item["image"].width + padding * 2,
            "height": item["image"].height + padding * 2,
        }
        for item in items
    ]
    total_area = sum(item["width"] * item["height"] for item in packed_items)
    max_width = max(item["width"] for item in packed_items)
    max_height = max(item["height"] for item in packed_items)
    bin_width = max(max_width, int(total_area ** 0.5))
    bin_height = max(max_height, (total_area + bin_width - 1) // bin_width)

    def try_pack(width: int, height: int):
        free = [(0, 0, width, height)]
        placements = {}
        ordered = sorted(
            packed_items,
            key=lambda item: (max(item["width"], item["height"]),
                              item["width"] * item["height"],
                              min(item["width"], item["height"])),
            reverse=True,
        )
        for item in ordered:
            best = None
            for index, (fx, fy, fw, fh) in enumerate(free):
                if item["width"] <= fw and item["height"] <= fh:
                    short_side = min(fw - item["width"], fh - item["height"])
                    long_side = max(fw - item["width"], fh - item["height"])
                    score = (short_side, long_side, fy, fx)
                    if best is None or score < best[0]:
                        best = (score, index, fx, fy)
            if best is None:
                return None
            _, _, x, y = best
            used = (x, y, item["width"], item["height"])
            placements[item["key"]] = (x + padding, y + padding)
            split = []
            for rect in free:
                rx, ry, rw, rh = rect
                ux, uy, uw, uh = used
                if ux >= rx + rw or ux + uw <= rx or uy >= ry + rh or uy + uh <= ry:
                    split.append(rect)
                    continue
                if ux > rx:
                    split.append((rx, ry, ux - rx, rh))
                if ux + uw < rx + rw:
                    split.append((ux + uw, ry, rx + rw - (ux + uw), rh))
                if uy > ry:
                    split.append((rx, ry, rw, uy - ry))
                if uy + uh < ry + rh:
                    split.append((rx, uy + uh, rw, ry + rh - (uy + uh)))
            pruned = []
            for i, rect in enumerate(split):
                rx, ry, rw, rh = rect
                contained = False
                for j, other in enumerate(split):
                    if i == j:
                        continue
                    ox, oy, ow, oh = other
                    if rx >= ox and ry >= oy and rx + rw <= ox + ow and ry + rh <= oy + oh:
                        contained = True
                        break
                if not contained and rw > 0 and rh > 0:
                    pruned.append(rect)
            free = pruned
        return placements

    # Grow the shorter side until every rectangle fits.
    for _ in range(10000):
        placements = try_pack(bin_width, bin_height)
        if placements is not None:
            used_width = max(
                placements[item["key"]][0] + item["image"].width + padding
                for item in items
            )
            used_height = max(
                placements[item["key"]][1] + item["image"].height + padding
                for item in items
            )
            return (used_width, used_height), placements
        if bin_width <= bin_height:
            bin_width += max(1, int(bin_width * 0.08))
        else:
            bin_height += max(1, int(bin_height * 0.08))
    raise ValueError("Không thể sắp xếp các template vào atlas.")



def _template_source_rect(definition: dict, template_name: str = "template") -> dict:
    """Return the valid SOURCE_RECT, falling back to RECT."""
    rect = definition.get("source_rect")
    if not TemplateEditorWindow._valid_coordinate_rect(rect):
        rect = definition.get("rect")
    if not TemplateEditorWindow._valid_coordinate_rect(rect):
        raise ValueError(f"Template '{template_name}' không có SOURCE_RECT/RECT hợp lệ.")
    return {key: int(rect[key]) for key in RECT_KEYS}


def _build_template_atlas(entries: list[dict], output_path: Path, padding: int = 2):
    """Crop each template into a temporary folder, then pack all crops into one atlas."""
    if not entries:
        raise ValueError("Không có template để ghép.")

    crop_items = []
    with tempfile.TemporaryDirectory(prefix="dctq_template_crops_") as temporary_dir:
        crop_dir = Path(temporary_dir)
        for entry in entries:
            rect = _template_source_rect(entry["definition"], entry["name"])
            left, top, right, bottom = (
                rect[key] for key in ("left", "top", "right", "bottom")
            )
            with Image.open(entry["source_path"]) as image:
                source_image = image.convert("RGBA")
                if right > source_image.width or bottom > source_image.height:
                    raise ValueError(
                        f"SOURCE_RECT/RECT của '{entry['name']}' vượt ngoài kích thước ảnh "
                        f"{source_image.width}x{source_image.height}."
                    )
                crop = source_image.crop((left, top, right, bottom))

            safe_name = "".join(
                char if char.isalnum() or char in "-_." else "_"
                for char in str(entry["key"])
            )
            crop.save(crop_dir / f"{safe_name}.png", format="PNG")
            crop_items.append({
                "key": entry["key"],
                "name": entry["name"],
                "definition": entry["definition"],
                "source_rect": rect,
                "image": crop,
            })

        atlas_size, placements = _pack_rectangles(crop_items, padding=padding)
        atlas = Image.new("RGBA", atlas_size, (0, 0, 0, 0))
        for item in crop_items:
            atlas.paste(item["image"], placements[item["key"]])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        atlas.save(output_path, format="PNG")

    return crop_items, placements




class TemplateExportDialog(QDialog):
    """Choose source screens to stitch vertically into a destination screen."""

    def __init__(self, screens: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Templates")
        self.resize(520, 620)
        layout = QVBoxLayout(self)

        target_row = QHBoxLayout()
        target_row.addWidget(QLabel("Screen đích:"))
        self.target_combo = QComboBox()
        self.target_combo.addItems(list(screens))
        target_row.addWidget(self.target_combo, 1)
        layout.addLayout(target_row)

        layout.addWidget(QLabel("Chọn các screen cần ghép nối bên dưới screen đích:"))
        self.screen_list = QListWidget()
        for screen_name in screens:
            item = QListWidgetItem(screen_name)
            item.setData(Qt.ItemDataRole.UserRole, screen_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.screen_list.addItem(item)
        layout.addWidget(self.screen_list, 1)

        layout.addWidget(QLabel(
            "Ảnh của screen đích sẽ nằm trên cùng, các screen được chọn nối tiếp từ trên xuống dưới. "
            "Tọa độ template sẽ tự dịch theo vị trí ảnh; tên trùng sẽ được thêm hậu tố _1, _2... ."
        ))

        selection = QHBoxLayout()
        select_all = QPushButton("Chọn tất cả")
        select_all.clicked.connect(lambda: self._set_all(Qt.CheckState.Checked))
        deselect_all = QPushButton("Bỏ chọn")
        deselect_all.clicked.connect(lambda: self._set_all(Qt.CheckState.Unchecked))
        selection.addWidget(select_all)
        selection.addWidget(deselect_all)
        selection.addStretch(1)
        layout.addLayout(selection)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _set_all(self, state):
        for index in range(self.screen_list.count()):
            self.screen_list.item(index).setCheckState(state)

    def selected_screens(self):
        return [
            self.screen_list.item(index).data(Qt.ItemDataRole.UserRole)
            for index in range(self.screen_list.count())
            if self.screen_list.item(index).checkState() == Qt.CheckState.Checked
        ]


class DerivedScreenExportDialog(QDialog):
    """Choose a parent screen and the templates copied into a derived screen."""

    def __init__(self, screens: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Derived Screen")
        self.resize(480, 560)
        self.screens = screens
        self.target_screens = {}
        self.target_document_error = None
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.screen_name_edit = QLineEdit()
        self.screen_name_edit.setPlaceholderText("screen_b")
        self.screen_completer = QCompleter([])
        self.screen_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.screen_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.screen_name_edit.setCompleter(self.screen_completer)
        self.screen_name_edit.textChanged.connect(self._populate_templates)
        form.addRow("Tên screen đích:", self.screen_name_edit)

        output_row = QHBoxLayout()
        self.output_path_edit = QLineEdit()
        self.output_path_edit.setText(str(
            parent.template_path.with_name(
                parent.template_path.stem + "_derived.json"
            )
        ) if parent and getattr(parent, "template_path", None) else "")
        self.output_path_edit.setPlaceholderText("Đường dẫn file JSON đích")
        self.output_path_edit.editingFinished.connect(self._load_target_screens)
        browse_output = QPushButton("Chọn...")
        browse_output.clicked.connect(self._browse_output_path)
        output_row.addWidget(self.output_path_edit, 1)
        output_row.addWidget(browse_output)
        form.addRow("File JSON đích:", output_row)

        self.parent_combo = QComboBox()
        self.parent_combo.addItems([
            name for name, screen in screens.items()
            if not screen.get("parent") and not screen.get("parent_id")
        ])
        form.addRow("Screen nguồn:", self.parent_combo)
        layout.addLayout(form)

        layout.addWidget(QLabel("Chọn các template cần đưa sang screen phụ:"))
        self.template_list = QListWidget()
        layout.addWidget(self.template_list, 1)
        self.template_warning_label = QLabel()
        self.template_warning_label.setWordWrap(True)
        self.template_warning_label.setStyleSheet("color: #c08020;")
        layout.addWidget(self.template_warning_label)
        self.parent_combo.currentTextChanged.connect(
            lambda _name: self._populate_templates(self.screen_name_edit.text())
        )
        self._load_target_screens()
        self._populate_templates(self.screen_name_edit.text())

        buttons_row = QHBoxLayout()
        select_all = QPushButton("Chọn tất cả")
        select_all.clicked.connect(lambda: self._set_all(Qt.CheckState.Checked))
        deselect_all = QPushButton("Bỏ chọn")
        deselect_all.clicked.connect(lambda: self._set_all(Qt.CheckState.Unchecked))
        buttons_row.addWidget(select_all)
        buttons_row.addWidget(deselect_all)
        buttons_row.addStretch(1)
        layout.addLayout(buttons_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_output_path(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Chọn file JSON đích",
            self.output_path_edit.text(),
            "JSON files (*.json)",
        )
        if path:
            if not path.lower().endswith(".json"):
                path += ".json"
            self.output_path_edit.setText(path)
            self._load_target_screens()

    def _load_target_screens(self):
        path = Path(self.output_path_edit.text().strip()).expanduser()
        if not path.is_absolute() and self.parent() and getattr(self.parent(), "template_path", None):
            path = (self.parent().template_path.parent / path).resolve()
        target_screens = {}
        self.target_document_error = None
        if path.is_file():
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(document, dict) or not isinstance(document.get("screens"), dict):
                    raise ValueError("File JSON đích không có cấu trúc screens hợp lệ.")
                target_screens = document["screens"]
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                self.target_document_error = str(exc)
        self.target_screens = target_screens
        self.screen_completer.setModel(QStringListModel(list(target_screens), self))
        self._populate_templates(self.screen_name_edit.text())

    def _populate_templates(self, screen_name):
        self.template_list.clear()
        target_screen = self.target_screens.get(screen_name.strip(), {})
        existing_names = set(target_screen.get("templates", {}))
        source_screen = self.screens.get(self.parent_combo.currentText(), {})
        source_names = set(source_screen.get("templates", {}))
        absent_names = sorted(existing_names - source_names)
        if absent_names:
            self.template_warning_label.setText(
                "Cảnh báo: Screen đích có các template không tồn tại trong screen nguồn: "
                + ", ".join(absent_names)
            )
        else:
            self.template_warning_label.clear()
        for name in source_screen.get("templates", {}):
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if name in existing_names
                else Qt.CheckState.Unchecked
            )
            self.template_list.addItem(item)

    def missing_templates(self):
        target_screen = self.target_screens.get(self.screen_name_edit.text().strip(), {})
        existing_names = set(target_screen.get("templates", {}))
        source_screen = self.screens.get(self.parent_combo.currentText(), {})
        return [
            name for name in source_screen.get("templates", {})
            if name not in existing_names
        ]

    def _set_all(self, state):
        for index in range(self.template_list.count()):
            self.template_list.item(index).setCheckState(state)

    def selected_templates(self):
        return [
            self.template_list.item(index).data(Qt.ItemDataRole.UserRole)
            for index in range(self.template_list.count())
            if self.template_list.item(index).checkState() == Qt.CheckState.Checked
        ]


class TemplateImportDialog(QDialog):
    """Import a source-image region and position it relative to a target anchor."""

    def __init__(self, source_path: Path, target_path: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Template")
        self.source_path = source_path
        self.target_path = target_path
        self.source_rect = self._empty_rect()
        self.target_rect = self._empty_rect()
        self.search_rect = self._empty_rect()
        self.anchor = {"x": -1, "y": -1}
        self._phase = None
        self._updating = False

        layout = QVBoxLayout(self)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Template key:"))
        self.name_edit = QLineEdit(source_path.stem)
        self.name_edit.setPlaceholderText("ten_template")
        name_row.addWidget(self.name_edit, 1)
        layout.addLayout(name_row)

        previews = QHBoxLayout()
        source_panel = QVBoxLayout()
        source_panel.addWidget(QLabel("ẢNH NGUỒN — RECT / SOURCE_RECT / SEARCH_RECT"))
        self.source_preview = ImagePreview()
        self.source_preview.set_content(source_path)
        self.source_preview.region_selected.connect(self._on_source_selected)
        source_panel.addWidget(self.source_preview, 1)
        previews.addLayout(source_panel, 1)

        target_panel = QVBoxLayout()
        target_panel.addWidget(QLabel("ẢNH ĐÍCH — ANCHOR"))
        self.target_preview = ImagePreview()
        self.target_preview.set_content(target_path)
        self.target_preview.point_selected.connect(self._on_anchor_selected)
        target_panel.addWidget(self.target_preview, 1)
        previews.addLayout(target_panel, 1)
        layout.addLayout(previews, 1)

        self.fields = {}
        for field_name, pick_callback, tooltip in (
            ("rect", lambda: self._start_rect_selection("rect"), "Chọn RECT trên ảnh nguồn"),
            ("source_rect", lambda: self._start_rect_selection("source_rect"), "Chọn SOURCE_RECT trên ảnh nguồn"),
            ("search_rect", lambda: self._start_rect_selection("search_rect"), "Chọn SEARCH_RECT trên ảnh nguồn"),
        ):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            section_label = QLabel(field_name.upper())
            section_label.setFixedWidth(112)
            row.addWidget(section_label)
            self.fields[field_name] = {}
            for key in RECT_KEYS:
                field_layout = QHBoxLayout()
                field_layout.setContentsMargins(0, 0, 0, 0)
                field_layout.setSpacing(3)
                field_layout.addWidget(QLabel(key.capitalize()))
                spin = QSpinBox()
                spin.setRange(-1, 100000)
                spin.setKeyboardTracking(False)
                spin.valueChanged.connect(self._coordinates_changed)
                self.fields[field_name][key] = spin
                field_layout.addWidget(spin, 1)
                row.addLayout(field_layout, 1)
            pick_button = QToolButton()
            pick_button.setText("⌖")
            pick_button.setToolTip(tooltip)
            pick_button.setFixedSize(28, 28)
            pick_button.clicked.connect(pick_callback)
            row.addWidget(pick_button)
            layout.addLayout(row)

        anchor_row = QHBoxLayout()
        anchor_row.setContentsMargins(0, 0, 0, 0)
        anchor_row.setSpacing(6)
        anchor_label = QLabel("ANCHOR")
        anchor_label.setFixedWidth(112)
        anchor_row.addWidget(anchor_label)
        self.anchor_fields = {}
        for key in ("x", "y"):
            field_layout = QHBoxLayout()
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.setSpacing(3)
            field_layout.addWidget(QLabel(key.upper()))
            spin = QSpinBox()
            spin.setRange(-1, 100000)
            spin.setKeyboardTracking(False)
            self.anchor_fields[key] = spin
            spin.valueChanged.connect(self._coordinates_changed)
            field_layout.addWidget(spin, 1)
            anchor_row.addLayout(field_layout, 1)
        self.anchor_pick_button = QToolButton()
        self.anchor_pick_button.setText("⌖")
        self.anchor_pick_button.setToolTip("Click lên ảnh đích để đặt ANCHOR")
        self.anchor_pick_button.setFixedSize(28, 28)
        self.anchor_pick_button.clicked.connect(self._start_anchor_selection)
        anchor_row.addWidget(self.anchor_pick_button)
        layout.addLayout(anchor_row)

        self.instruction = QLabel(
            "Chọn RECT, SOURCE_RECT và SEARCH_RECT trên ảnh nguồn. "
            "Đặt ANCHOR trên ảnh đích: góc trên-trái của vùng SOURCE_RECT được "
            "đặt đúng tại điểm này. Khi IMPORT, RECT và SOURCE_RECT được dịch "
            "theo ANCHOR; SEARCH_RECT giữ nguyên."
        )
        self.instruction.setWordWrap(True)
        layout.addWidget(self.instruction)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Import")
        buttons.accepted.connect(self._accept_import)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.showFullScreen)

    def _confirm_exit(self):
        answer = QMessageBox.question(
            self,
            "Thoát Import Template",
            "Bạn có chắc muốn thoát Import Template? Các tọa độ chưa Import sẽ bị hủy.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Yes

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self._confirm_exit():
                self.reject()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        if self._confirm_exit():
            event.accept()
        else:
            event.ignore()

    @staticmethod
    def _empty_rect():
        return {"top": -1, "left": -1, "right": -1, "bottom": -1}

    def _read_rect(self, name):
        return {key: self.fields[name][key].value() for key in RECT_KEYS}

    def _set_rect(self, name, rect):
        self._updating = True
        for key in RECT_KEYS:
            self.fields[name][key].setValue(int(rect[key]))
        self._updating = False
        self._coordinates_changed()

    def _set_anchor(self, point):
        self._updating = True
        self.anchor_fields["x"].setValue(int(point["x"]))
        self.anchor_fields["y"].setValue(int(point["y"]))
        self._updating = False
        self._coordinates_changed()

    def _coordinates_changed(self, *_):
        if self._updating:
            return
        self.source_rect = self._read_rect("source_rect")
        self.target_rect = self._read_rect("rect")
        self.search_rect = self._read_rect("search_rect")
        self.anchor = {key: self.anchor_fields[key].value() for key in ("x", "y")}
        self.source_preview.set_overlays(
            rect=self.target_rect,
            source_rect=self.source_rect,
            search_rect=self.search_rect,
        )

        # ANCHOR is the exact top-left destination point of the SOURCE_RECT
        # crop. RECT is a separate template coordinate, translated on Import.
        if (
            self._valid_rect(self.source_rect)
            and self.anchor["x"] >= 0
            and self.anchor["y"] >= 0
        ):
            preview_rect = {
                "top": self.anchor["y"],
                "left": self.anchor["x"],
                "right": self.anchor["x"] + self.source_rect["right"] - self.source_rect["left"],
                "bottom": self.anchor["y"] + self.source_rect["bottom"] - self.source_rect["top"],
            }
            self.target_preview.set_replacement_preview(
                self.source_path, self.source_rect, preview_rect
            )
        else:
            self.target_preview.set_replacement_preview(None)

    @staticmethod
    def _valid_rect(rect):
        try:
            return (
                all(int(rect[key]) >= 0 for key in RECT_KEYS)
                and int(rect["right"]) > int(rect["left"])
                and int(rect["bottom"]) > int(rect["top"])
            )
        except (KeyError, TypeError, ValueError):
            return False

    @staticmethod
    def _anchor_rect(rect, source_rect, anchor):
        # Map the source crop's top-left corner onto the selected destination
        # anchor, then apply that same translation to any related rectangle.
        offset_x = int(anchor["x"]) - int(source_rect["left"])
        offset_y = int(anchor["y"]) - int(source_rect["top"])
        return {
            "top": int(rect["top"]) + offset_y,
            "left": int(rect["left"]) + offset_x,
            "right": int(rect["right"]) + offset_x,
            "bottom": int(rect["bottom"]) + offset_y,
        }

    def _start_rect_selection(self, name):
        self._phase = name
        self.target_preview.set_point_selection_enabled(False)
        self.source_preview.set_selection_enabled(True)
        self.instruction.setText(f"Kéo chọn {name.upper()} trên ảnh nguồn.")

    def _start_anchor_selection(self):
        self._phase = "anchor"
        self.source_preview.set_selection_enabled(False)
        self.target_preview.set_point_selection_enabled(True)
        self.instruction.setText("Click lên ảnh đích để đặt ANCHOR (x, y).")

    def _on_source_selected(self, rect):
        if self._phase not in ("rect", "source_rect", "search_rect"):
            return
        name, self._phase = self._phase, None
        self.source_preview.set_selection_enabled(False)
        self._set_rect(name, rect)
        self.instruction.setText(f"Đã cập nhật {name.upper()} trên ảnh nguồn.")

    def _on_anchor_selected(self, point):
        if self._phase != "anchor":
            return
        self._phase = None
        self._set_anchor(point)
        self.target_preview.set_point_selection_enabled(False)
        self.instruction.setText(f"ANCHOR trên ảnh đích: ({point['x']}, {point['y']}).")

    def _accept_import(self):
        self._coordinates_changed()
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu tên", "Hãy nhập tên template key.")
            return
        if not self._valid_rect(self.source_rect):
            QMessageBox.warning(self, "SOURCE_RECT không hợp lệ", "Hãy chọn SOURCE_RECT hợp lệ trên ảnh nguồn.")
            return
        if not self._valid_rect(self.target_rect):
            QMessageBox.warning(self, "RECT không hợp lệ", "Hãy chọn RECT hợp lệ trên ảnh nguồn.")
            return
        if not self._valid_rect(self.search_rect):
            self.search_rect = self._empty_rect()
        if self.anchor["x"] < 0 or self.anchor["y"] < 0:
            QMessageBox.warning(self, "ANCHOR không hợp lệ", "Hãy đặt ANCHOR trên ảnh đích.")
            return

        # ANCHOR is the exact top-left destination point of the SOURCE_RECT
        # crop. Keep crop coordinates for reading source pixels, and calculate
        # the destination crop separately from RECT (which describes the template).
        self.source_crop_rect = dict(self.source_rect)
        self.destination_crop_rect = {
            "top": self.anchor["y"],
            "left": self.anchor["x"],
            "right": self.anchor["x"] + self.source_crop_rect["right"] - self.source_crop_rect["left"],
            "bottom": self.anchor["y"] + self.source_crop_rect["bottom"] - self.source_crop_rect["top"],
        }
        self.target_rect = self._anchor_rect(
            self.target_rect, self.source_crop_rect, self.anchor
        )
        self.source_rect = self._anchor_rect(
            self.source_rect, self.source_crop_rect, self.anchor
        )
        self.accept()


class CustomTitleBar(QWidget):
    """Compact VS Code-style title bar with quick-access commands."""

    def __init__(self, window: QMainWindow, save, undo, redo):
        super().__init__(window)
        self._window = window
        self.setFixedHeight(38)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 6, 0)
        layout.setSpacing(4)

        self.app_icon = QLabel()
        icon = window.windowIcon()
        if not icon.isNull():
            self.app_icon.setPixmap(icon.pixmap(18, 18))
        else:
            self.app_icon.setText("⚔")
        self.app_icon.setFixedSize(22, 22)
        self.app_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.app_icon)

        self.file_button = QToolButton(self)
        self.file_button.setText("File")
        self.file_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.file_button.setFixedHeight(28)
        self.file_button.setStyleSheet("QToolButton { border: 0; border-radius: 4px; padding: 0 9px; font-size: 13px; } QToolButton:hover { background: palette(mid); }")
        layout.addWidget(self.file_button)

        for symbol, tooltip, callback in (
            ("💾", "Lưu thay đổi (Ctrl+S)", save),
            ("↶", "Undo (Ctrl+Z)", undo),
            ("↷", "Redo (Ctrl+Y / Ctrl+Shift+Z)", redo),
        ):
            button = QToolButton(self)
            button.setText(symbol)
            button.setToolTip(tooltip)
            button.setFixedSize(28, 28)
            button.clicked.connect(callback)
            layout.addWidget(button)
            if symbol == "💾":
                self.save_button = button
            elif symbol == "↶":
                self.undo_button = button
            else:
                self.redo_button = button

        self.title_label = QLabel("DCTQ Auto - Template Editor")
        self.title_label.setStyleSheet("font-size: 12px;")
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.title_label)
        layout.addStretch(1)

        self.minimize_button = self._window_button("—", "Thu nhỏ", window.showMinimized)
        self.maximize_button = self._window_button("□", "Phóng to / khôi phục", self._toggle_maximized)
        self.close_button = self._window_button("×", "Đóng", window.close)
        self.close_button.setStyleSheet(
            "QToolButton { border: 0; padding: 0 12px; font-size: 17px; }"
            "QToolButton:hover { background: #c42b1c; color: white; }"
        )
        layout.addWidget(self.minimize_button)
        layout.addWidget(self.maximize_button)
        layout.addWidget(self.close_button)
        self.setStyleSheet(
            "CustomTitleBar { background: palette(window); }"
            "QToolButton { border: 0; border-radius: 4px; font-size: 15px; }"
            "QToolButton:hover { background: palette(mid); }"
        )

    def _window_button(self, text, tooltip, callback):
        button = QToolButton(self)
        button.setText(text)
        button.setToolTip(tooltip)
        button.setFixedSize(42, 30)
        button.clicked.connect(callback)
        return button

    def _toggle_maximized(self):
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None:
                handle.startSystemMove()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_maximized()
        super().mouseDoubleClickEvent(event)




class CoordinatePropertyControl(QWidget):
    """Reusable coordinate editor placed directly into a shared 3-column property grid."""

    def __init__(self, title: str, pick_callback, parent=None):
        super().__init__(parent)
        self._inputs = {}
        self._rows: list[tuple[QLabel, QSpinBox]] = []

        self.expand_button = QToolButton()
        self.expand_button.setText("▾")
        self.expand_button.setToolTip("Collapse")
        self.expand_button.setFixedSize(14, 24)
        self.expand_button.setStyleSheet(
            "QToolButton { border: 0; background: transparent; padding: 0; }"
        )
        self.expand_button.clicked.connect(self._toggle_expanded)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("background: transparent;")
        self.title_label.setAutoFillBackground(False)

        self.pick_button = QToolButton()
        self.pick_button.setText("⌖")
        self.pick_button.setToolTip(f"Select {title} on the image")
        self.pick_button.setFixedSize(26, 24)
        self.pick_button.clicked.connect(pick_callback)

        for key in RECT_KEYS:
            label = QLabel(key.capitalize())
            label.setContentsMargins(6, 0, 0, 0)
            label.setStyleSheet("background: transparent;")
            label.setAutoFillBackground(False)

            spin = QSpinBox()
            spin.setRange(-1, 100000)
            spin.setKeyboardTracking(False)
            self._inputs[key] = spin
            self._rows.append((label, spin))

        self._expanded = True

    def add_to_grid(self, grid: QGridLayout, row: int) -> int:
        """Add header row and coordinate rows to the shared 3-column grid."""
        grid.addWidget(
            self.expand_button,
            row,
            0,
            Qt.AlignmentFlag.AlignCenter,
        )
        grid.addWidget(
            self.title_label,
            row,
            1,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        )
        grid.addWidget(
            self.pick_button,
            row,
            2,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )
        row += 1
        for label, spin in self._rows:
            grid.addWidget(
                label,
                row,
                1,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            )
            grid.addWidget(spin, row, 2)
            row += 1
        return row

    def _toggle_expanded(self):
        self._expanded = not self._expanded
        for label, spin in self._rows:
            label.setVisible(self._expanded)
            spin.setVisible(self._expanded)
        self.expand_button.setText("▾" if self._expanded else "▸")
        self.expand_button.setToolTip("Collapse" if self._expanded else "Expand")

    def values(self):
        return self._inputs.values()

    def __getitem__(self, key):
        return self._inputs[key]


class TemplateEditorWindow(QMainWindow):
    """Browse template files and edit individual template definitions."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DCTQ Auto · Template Editor")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.resize(1480, 900)
        self.setMinimumSize(1120, 700)
        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.settings = QSettings(str(SETTINGS_PATH), QSettings.Format.IniFormat)
        self.template_path: Path | None = None
        self.document: dict = {}
        self.current_screen: str | None = None
        self.current_name: str | None = None
        self._loading = False
        self._dirty = False
        self._selection_mode = None
        self._undo_stack: list[str] = []
        self._redo_stack: list[str] = []
        self._history_current = None
        self._saved_document_snapshot = None
        self._json_cache = {}
        self._history_limit = 100
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.setInterval(450)
        self._history_timer.timeout.connect(self._commit_history)
        self._build_ui()
        self._restore_window_settings()
        self._load_history()

    def _restore_window_settings(self):
        geometry = self.settings.value("window/geometry")
        if geometry:
            self.restoreGeometry(geometry)
        splitter_state = self.settings.value("window/splitter_state")
        if splitter_state:
            self.splitter.restoreState(splitter_state)
        if self.settings.value("window/maximized", False, type=bool):
            self.showMaximized()

    def _save_window_settings(self):
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("window/splitter_state", self.splitter.saveState())
        self.settings.setValue("window/maximized", self.isMaximized())
        self.settings.sync()

    def _build_ui(self):
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.title_bar = CustomTitleBar(
            self, self.save_file, self.undo, self.redo
        )
        root.addWidget(self.title_bar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(14, 10, 14, 12)
        content_layout.setSpacing(10)
        root.addWidget(content, 1)

        self.menu = QMenu(self)
        format_menu = self.menu.addMenu("Format")
        self.format_action = format_menu.addAction("Format JSON Template")
        self.format_action.triggered.connect(self.format_file)
        truncate_action = format_menu.addAction("Truncate Template")
        truncate_action.triggered.connect(self._show_truncate_template_placeholder)
        self.menu.addSeparator()
        self.export_action = self.menu.addAction("Export Templates")
        self.export_action.triggered.connect(self.export_templates)
        self.export_derived_action = self.menu.addAction("Export Derived Screen")
        self.export_derived_action.triggered.connect(self.export_derived_screen)
        self.menu.addSeparator()
        create_action = self.menu.addAction("Create a new Template")
        create_action.triggered.connect(self.create_file)
        open_action = self.menu.addAction("Open Template")
        open_action.triggered.connect(self.open_file)
        self.close_template_action = self.menu.addAction("Close Template")
        self.close_template_action.triggered.connect(self.close_template)
        self.menu.addSeparator()
        self.recent_menu = self.menu.addMenu("Open Recent")
        self.title_bar.file_button.setMenu(self.menu)

        actions = QHBoxLayout()
        actions.addStretch(1)
        content_layout.addLayout(actions)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter = splitter
        splitter.setChildrenCollapsible(False)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 6, 0)
        tree_header = QHBoxLayout()
        tree_header.setContentsMargins(0, 0, 0, 0)
        tree_header.setSpacing(4)
        tree_header.addWidget(QLabel("DANH SÁCH SCREEN / OBJECT"))
        tree_header.addStretch(1)
        self.move_template_up_button = QToolButton()
        self.move_template_up_button.setText("↑")
        self.move_template_up_button.setToolTip("Di chuyển template lên")
        self.move_template_up_button.setFixedSize(26, 24)
        self.move_template_up_button.clicked.connect(lambda: self._move_template_order(-1))
        self.move_template_down_button = QToolButton()
        self.move_template_down_button.setText("↓")
        self.move_template_down_button.setToolTip("Di chuyển template xuống")
        self.move_template_down_button.setFixedSize(26, 24)
        self.move_template_down_button.clicked.connect(lambda: self._move_template_order(1))
        self.move_template_up_button.setEnabled(False)
        self.move_template_down_button.setEnabled(False)
        tree_header.addWidget(self.move_template_up_button)
        tree_header.addWidget(self.move_template_down_button)
        left_layout.addLayout(tree_header)
        self.tree_search = QLineEdit()
        self.tree_search.setPlaceholderText("Tìm screen hoặc template...")
        self.tree_search.textChanged.connect(self._on_search_text_changed)
        left_layout.addWidget(self.tree_search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree_search.setText(str(self.settings.value("tree_search", "")))
        self.tree.itemSelectionChanged.connect(self._on_tree_selection)
        left_layout.addWidget(self.tree, 1)
        template_actions = QHBoxLayout()
        self.add_template_button = QPushButton("＋ Add Template")
        self.add_template_button.clicked.connect(self.add_template)
        self.import_template_button = QPushButton("Import Template")
        self.import_template_button.clicked.connect(self.import_template)
        template_actions.addWidget(self.add_template_button)
        template_actions.addWidget(self.import_template_button)
        left_layout.addLayout(template_actions)

        object_actions = QHBoxLayout()
        self.add_screen_button = QPushButton("＋ Screen")
        self.add_screen_button.clicked.connect(self.add_screen)
        self.add_object_button = QPushButton("＋ Add Key")
        self.add_object_button.setToolTip("Thêm một key template trống, chưa chọn RECT")
        self.add_object_button.clicked.connect(self.add_object)
        object_actions.addWidget(self.add_screen_button)
        object_actions.addWidget(self.add_object_button)
        left_layout.addLayout(object_actions)

        self.remove_object_button = QPushButton("－ Xóa object")
        self.remove_object_button.clicked.connect(self.remove_object)
        left_layout.addWidget(self.remove_object_button)
        splitter.addWidget(left_panel)

        center_panel = QWidget()
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(6, 0, 6, 0)
        center_layout.addWidget(QLabel("XEM TRƯỚC SOURCE IMAGE"))
        self.preview = ImagePreview()
        self.preview.region_selected.connect(self._on_preview_region_selected)
        center_layout.addWidget(self.preview, 1)
        legend = QHBoxLayout()
        legend.addWidget(QLabel("🟧 RECT: vùng template"))
        legend.addSpacing(16)
        legend.addWidget(QLabel("🟦 SEARCH: vùng tìm kiếm"))
        legend.addStretch(1)
        center_layout.addLayout(legend)
        self.image_path_label = QLabel("Source image: —")
        self.image_path_label.setWordWrap(True)
        center_layout.addWidget(self.image_path_label)
        splitter.addWidget(center_panel)

        right_panel = QWidget()
        right_panel.setMinimumWidth(300)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(6, 0, 0, 0)
        right_layout.addWidget(QLabel("PropertyControl"))
        self.derived_actions = QWidget()
        derived_actions_layout = QHBoxLayout(self.derived_actions)
        derived_actions_layout.setContentsMargins(0, 0, 0, 0)
        derived_actions_layout.setSpacing(6)
        self.pull_button = QPushButton("Pull")
        self.pull_button.setToolTip("Lấy tọa độ mới từ screen nguồn")
        self.pull_button.clicked.connect(lambda: self._sync_derived_screen("pull"))
        self.push_button = QPushButton("Push")
        self.push_button.setToolTip("Đẩy tọa độ đã chỉnh sửa về screen nguồn")
        self.push_button.clicked.connect(lambda: self._sync_derived_screen("push"))
        derived_actions_layout.addWidget(self.pull_button)
        derived_actions_layout.addWidget(self.push_button)
        right_layout.addWidget(self.derived_actions)
        self.derived_actions.hide()
        self.screen_group = QGroupBox("Screen")
        screen_form = QFormLayout(self.screen_group)
        screen_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.screen_name_edit = QLineEdit()
        self.screen_name_edit.setReadOnly(True)
        self.screen_description_edit = QLineEdit()
        self.screen_description_edit.setPlaceholderText("Screen description")
        screen_form.addRow("Name", self.screen_name_edit)
        screen_form.addRow("Description", self.screen_description_edit)
        right_layout.addWidget(self.screen_group)
        self.screen_group.hide()

        self.editor_group = QGroupBox("Template")
        form = QGridLayout(self.editor_group)
        form.setContentsMargins(0, 4, 0, 0)
        form.setColumnMinimumWidth(0, 14)
        form.setColumnStretch(2, 1)
        form.setHorizontalSpacing(4)
        form.setVerticalSpacing(6)

        row = 0
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("template_id")
        self.description_edit = QLineEdit()
        form.addWidget(QLabel("Template ID"), row, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.name_edit, row, 2)
        row += 1
        form.addWidget(QLabel("Description"), row, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.description_edit, row, 2)
        row += 1

        self.rect_spins = CoordinatePropertyControl(
            "Rect", lambda: self._start_rect_selection("rect")
        )
        self.source_rect_spins = CoordinatePropertyControl(
            "Source Rect", lambda: self._start_rect_selection("source_rect")
        )
        self.search_spins = CoordinatePropertyControl(
            "Search Rect", lambda: self._start_rect_selection("search_rect")
        )
        row = self.rect_spins.add_to_grid(form, row)
        row = self.source_rect_spins.add_to_grid(form, row)
        row = self.search_spins.add_to_grid(form, row)

        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0.0, 1.0)
        self.threshold_spin.setDecimals(3)
        self.threshold_spin.setSingleStep(0.01)
        self.threshold_spin.setKeyboardTracking(False)
        form.addWidget(QLabel("Threshold"), row, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.threshold_spin, row, 2)
        row += 1
        self.grayscale_check = QCheckBox("Grayscale matching")
        form.addWidget(QLabel("Grayscale"), row, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.grayscale_check, row, 2)
        row += 1
        self.method_combo = QComboBox()
        self.method_combo.addItems(MATCH_METHODS)
        form.addWidget(QLabel("Match method"), row, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.method_combo, row, 2)
        right_layout.addWidget(self.editor_group)
        self.editor_group.hide()
        right_layout.addStretch(1)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([240, 900, 320])
        content_layout.addWidget(splitter, 1)
        self.setCentralWidget(central)
        self.undo_shortcut = QShortcut(QKeySequence.StandardKey.Undo, self)
        self.undo_shortcut.activated.connect(self.undo)
        self.redo_shortcut = QShortcut(QKeySequence.StandardKey.Redo, self)
        self.redo_shortcut.activated.connect(self.redo)
        self.redo_shift_z_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Z"), self)
        self.redo_shift_z_shortcut.activated.connect(self.redo)
        self.redo_y_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        self.redo_y_shortcut.activated.connect(self.redo)

        dark = QApplication.instance().property("theme_mode") == "dark"
        if dark:
            window_bg, panel_bg = "#20242b", "#292f39"
            field_bg, border = "#171a20", "#414956"
            text, muted = "#e6e9ef", "#a3adba"
            hover, selected = "#343d49", "#244f7e"
        else:
            window_bg, panel_bg = "#f4f6f9", "#ffffff"
            field_bg, border = "#ffffff", "#d7dde5"
            text, muted = "#243247", "#667085"
            hover, selected = "#edf3fa", "#dcecff"

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {window_bg}; color: {text}; }}
            QGroupBox {{ background: {panel_bg}; border: 1px solid {border}; border-radius: 8px; margin-top: 8px; padding: 10px; font-weight: 600; }}
            QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
            QTreeWidget, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
                background: {field_bg}; color: {text}; border: 1px solid {border};
                border-radius: 5px; padding: 5px; selection-background-color: #2767b1;
                selection-color: #ffffff;
            }}
            QTreeWidget::item {{ padding: 4px; }}
            QTreeWidget::item:hover {{ background: {hover}; }}
            QTreeWidget::item:selected {{ background: {selected}; color: {text}; }}
            QComboBox QAbstractItemView {{ background: {field_bg}; color: {text}; selection-background-color: #2767b1; }}
            QPushButton {{ color: {text}; padding: 7px 12px; border: 1px solid {border}; border-radius: 6px; background: {panel_bg}; }}
            QPushButton:hover {{ background: {hover}; }}
            QPushButton:disabled {{ color: {muted}; background: {window_bg}; }}
            QLabel, QCheckBox {{ background: transparent; color: {text}; }}
            QPushButton#primaryButton {{ color: white; background: #2767b1; border-color: #2767b1; font-weight: 600; }}
            QPushButton#primaryButton:hover {{ background: #1e5594; }}
        """)
        self._set_editor_enabled(False)

        self.name_edit.textChanged.connect(self._on_template_name_changed)
        self.name_edit.editingFinished.connect(self._finish_template_name_edit)
        self.description_edit.textChanged.connect(self._on_field_changed)
        self.screen_description_edit.textChanged.connect(self._on_screen_description_changed)
        for spin in (
            *self.rect_spins.values(),
            *self.source_rect_spins.values(),
            *self.search_spins.values(),
        ):
            spin.valueChanged.connect(self._on_field_changed)
        self.threshold_spin.valueChanged.connect(self._on_field_changed)
        self.grayscale_check.toggled.connect(self._on_field_changed)
        self.method_combo.currentTextChanged.connect(self._on_field_changed)

    def _show_truncate_template_placeholder(self):
        QMessageBox.information(
            self,
            "Truncate Template",
            "Tính năng Truncate Template sẽ được triển khai sau.",
        )

    @staticmethod
    def _make_rect_inputs():
        inputs = {}
        for key in RECT_KEYS:
            spin = QSpinBox()
            spin.setRange(-1, 100000)
            spin.setKeyboardTracking(False)
            inputs[key] = spin
        return inputs

    @staticmethod
    def _make_pick_button(tooltip, callback):
        button = QPushButton("⌖")
        button.setFixedSize(28, 28)
        button.setToolTip(tooltip)
        button.setStyleSheet("font-size: 18px; padding: 0;")
        button.clicked.connect(callback)
        return button

    def _set_editor_enabled(self, enabled: bool):
        self.editor_group.setEnabled(enabled)
        self.screen_group.setEnabled(bool(self.current_screen and self.current_name is None))
        self.add_screen_button.setEnabled(bool(self.template_path))
        has_screen = bool(self.current_screen in self.document.get("screens", {}))
        self.add_template_button.setEnabled(has_screen)
        self.import_template_button.setEnabled(has_screen)
        self.add_object_button.setEnabled(bool(self.document.get("screens")))
        self.remove_object_button.setEnabled(enabled)
        self.title_bar.save_button.setEnabled(bool(self.template_path) and self._dirty)
        self.format_action.setEnabled(bool(self.template_path))
        self.close_template_action.setEnabled(bool(self.template_path))
        self.export_action.setEnabled(bool(self.document.get("screens")))
        self.export_derived_action.setEnabled(bool(self.document.get("screens")))
        is_derived = bool(
            self.current_screen
            and (self.document.get("screens", {}).get(self.current_screen, {}).get("parent") or self.document.get("screens", {}).get(self.current_screen, {}).get("parent_id"))
        )
        self.derived_actions.setVisible(is_derived)
        self.pull_button.setEnabled(is_derived and bool(self.template_path))
        self.push_button.setEnabled(is_derived and bool(self.template_path))
        self._update_history_controls()

    def _snapshot_document(self) -> str:
        return json.dumps(self.document, ensure_ascii=False, sort_keys=True)

    def _reset_history(self):
        self._history_timer.stop()
        snapshot = self._snapshot_document()
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._history_current = snapshot
        self._saved_document_snapshot = snapshot
        self._update_history_controls()

    def _update_history_controls(self):
        can_edit = bool(self.template_path)
        self.title_bar.undo_button.setEnabled(can_edit and bool(self._undo_stack))
        self.title_bar.redo_button.setEnabled(can_edit and bool(self._redo_stack))

    def _commit_history(self):
        if not self.template_path:
            return
        snapshot = self._snapshot_document()
        if snapshot == self._history_current:
            return
        if self._history_current is not None:
            self._undo_stack.append(self._history_current)
            if len(self._undo_stack) > self._history_limit:
                del self._undo_stack[0]
        self._redo_stack.clear()
        self._history_current = snapshot
        self._dirty = snapshot != self._saved_document_snapshot
        self._update_history_controls()

    def _schedule_history_commit(self):
        if self.template_path:
            self._history_timer.start()

    def _restore_history_snapshot(self, snapshot: str):
        self._history_timer.stop()
        self.document = json.loads(snapshot)
        self._history_current = snapshot
        self._dirty = snapshot != self._saved_document_snapshot
        screen_name, template_name = self.current_screen, self.current_name
        self._populate_tree()
        selected = None
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            data = parent.data(0, Qt.ItemDataRole.UserRole)
            if data and data[1] == screen_name:
                selected = parent
                if template_name:
                    for j in range(parent.childCount()):
                        child = parent.child(j)
                        child_data = child.data(0, Qt.ItemDataRole.UserRole)
                        if child_data and child_data[2] == template_name:
                            selected = child
                            break
                break
        if selected is None and self.tree.topLevelItemCount():
            selected = self.tree.topLevelItem(0)
            if selected.childCount():
                selected = selected.child(0)
        if selected is not None:
            self.tree.setCurrentItem(selected)
        else:
            self.current_screen = self.current_name = None
            self.preview.set_content(None)
            self._set_editor_enabled(False)
        self._update_history_controls()

    def undo(self):
        self._history_timer.stop()
        self._commit_history()
        if not self._undo_stack:
            return
        self._redo_stack.append(self._history_current)
        snapshot = self._undo_stack.pop()
        self._restore_history_snapshot(snapshot)

    def redo(self):
        self._history_timer.stop()
        self._commit_history()
        if not self._redo_stack:
            return
        self._undo_stack.append(self._history_current)
        snapshot = self._redo_stack.pop()
        self._restore_history_snapshot(snapshot)

    def _load_history(self):
        paths = self.settings.value("recent_files", [], type=list)
        valid_paths = [str(Path(value).resolve()) for value in paths if Path(value).is_file()]
        self.settings.setValue("recent_files", valid_paths[:20])
        self._refresh_recent_menu()
        last = str(self.settings.value("last_file", ""))
        if last and Path(last).is_file():
            self.load_file(Path(last))

    def _refresh_recent_menu(self):
        self.recent_menu.clear()
        paths = self.settings.value("recent_files", [], type=list)
        valid_paths = [str(Path(value).resolve()) for value in paths if Path(value).is_file()]
        if not valid_paths:
            empty_action = self.recent_menu.addAction("(No recent files)")
            empty_action.setEnabled(False)
            return
        for value in valid_paths[:20]:
            path = Path(value)
            absolute_path = str(path.resolve())
            action = self.recent_menu.addAction(absolute_path)
            action.setToolTip(absolute_path)
            action.triggered.connect(
                lambda checked=False, recent_path=path: self._open_recent(recent_path)
            )

    def _remember_file(self, path: Path):
        values = [str(path)]
        for value in self.settings.value("recent_files", [], type=list):
            if value != str(path) and Path(value).is_file():
                values.append(value)
        values = values[:20]
        self.settings.setValue("recent_files", values)
        self.settings.setValue("last_file", str(path))
        self._refresh_recent_menu()

    def _open_recent(self, path: Path):
        if path == self.template_path or not path.is_file():
            return
        if self._confirm_discard():
            self.load_file(path)

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        answer = QMessageBox.question(
            self, "Thay đổi chưa lưu",
            "Bạn có thay đổi chưa lưu. Tiếp tục và bỏ các thay đổi này?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def open_file(self):
        if not self._confirm_discard():
            return
        start = str(self.template_path.parent) if self.template_path else str(REPO_ROOT / "dctq_auto" / "config" / "templates")
        path, _ = QFileDialog.getOpenFileName(self, "Chọn template JSON", start, "JSON files (*.json)")
        if path:
            self.load_file(Path(path))

    def create_file(self):
        if not self._confirm_discard():
            return
        start = str(REPO_ROOT / "dctq_auto" / "config" / "templates")
        path, _ = QFileDialog.getSaveFileName(
            self, "Tạo file template", str(Path(start) / "new_template.json"), "JSON files (*.json)"
        )
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")
        if target.exists():
            QMessageBox.warning(self, "File đã tồn tại", "File này đã tồn tại, hãy chọn tên khác.")
            return
        document = json.loads(json.dumps(self.document)) if self.document.get("screens") else {"version": 1, "resolution": {"width": 640, "height": 360, "dpi": 120, "aspect_ratio": "16:9"}, "screens": {}}
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Không tạo được file", str(exc))
            return
        self.load_file(target)

    def load_file(self, path: Path):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(document, dict) or not isinstance(document.get("screens"), dict):
                raise ValueError("Cấu trúc JSON không hợp lệ: cần object gốc có thuộc tính screens.")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            QMessageBox.critical(self, "Không đọc được template", str(exc))
            return

        self.template_path = path.resolve()
        self.setWindowTitle(f"DCTQ Auto - Template Editor - {self.template_path}")
        self.title_bar.title_label.setText(f"DCTQ Auto - Template Editor - {self.template_path}")
        self.title_bar.title_label.setToolTip(str(self.template_path))
        self.document = document
        self.current_screen = self.current_name = None
        self._dirty = False
        self._reset_history()
        self._json_cache.clear()
        self._populate_tree()
        self._remember_file(self.template_path)
        self._set_editor_enabled(False)

        state_key = self._editor_state_key(self.template_path)
        saved_screen = str(self.settings.value(f"{state_key}/screen", ""))
        saved_template = str(self.settings.value(f"{state_key}/template", ""))
        restored = False
        for index in range(self.tree.topLevelItemCount()):
            screen_item = self.tree.topLevelItem(index)
            screen_name = screen_item.data(0, Qt.ItemDataRole.UserRole)[1]
            if screen_name != saved_screen:
                continue
            if saved_template:
                for child_index in range(screen_item.childCount()):
                    child = screen_item.child(child_index)
                    if child.data(0, Qt.ItemDataRole.UserRole)[2] == saved_template:
                        self.tree.setCurrentItem(child)
                        restored = True
                        break
            if not restored:
                self.tree.setCurrentItem(
                    screen_item.child(0) if screen_item.childCount() else screen_item
                )
                restored = True
            break

        if not restored and self.tree.topLevelItemCount():
            first = self.tree.topLevelItem(0)
            self.tree.setCurrentItem(first.child(0) if first.childCount() else first)

    def _populate_tree(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        for screen_name, screen in self.document.get("screens", {}).items():
            marker = " ↗" if (screen.get("parent") or screen.get("parent_id")) else ""
            screen_item = QTreeWidgetItem([f"▣  {screen_name}{marker}"])
            screen_item.setData(0, Qt.ItemDataRole.UserRole, ("screen", screen_name, None))
            self.tree.addTopLevelItem(screen_item)
            for name in screen.get("templates", {}):
                item = QTreeWidgetItem([f"◇  {name}"])
                item.setData(0, Qt.ItemDataRole.UserRole, ("template", screen_name, name))
                screen_item.addChild(item)
            screen_item.setExpanded(True)
        self.tree.blockSignals(False)
        self._filter_tree(self.tree_search.text())

    def _move_template_order(self, direction: int):
        if not self.current_screen or not self.current_name:
            return
        templates = self.document["screens"][self.current_screen].get("templates", {})
        names = list(templates)
        if self.current_name not in names:
            return
        old_index = names.index(self.current_name)
        new_index = old_index + direction
        if not 0 <= new_index < len(names):
            return

        names[old_index], names[new_index] = names[new_index], names[old_index]
        reordered = {name: templates[name] for name in names}
        self._history_timer.stop()
        self._commit_history()
        self.document["screens"][self.current_screen]["templates"] = reordered
        self._dirty = True
        self._populate_tree()

        for index in range(self.tree.topLevelItemCount()):
            screen_item = self.tree.topLevelItem(index)
            data = screen_item.data(0, Qt.ItemDataRole.UserRole)
            if data and data[1] == self.current_screen:
                for child_index in range(screen_item.childCount()):
                    child = screen_item.child(child_index)
                    child_data = child.data(0, Qt.ItemDataRole.UserRole)
                    if child_data and child_data[2] == self.current_name:
                        self.tree.setCurrentItem(child)
                        break
                break
        self._commit_history()

    @staticmethod
    def _editor_state_key(path: Path) -> str:
        digest = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()
        return f"editor_state/{digest}"

    def _save_editor_state(self):
        if not self.template_path:
            return
        key = self._editor_state_key(self.template_path)
        self.settings.setValue(f"{key}/screen", self.current_screen or "")
        self.settings.setValue(f"{key}/template", self.current_name or "")

    def _on_search_text_changed(self, text: str):
        self._filter_tree(text)
        self.settings.setValue("tree_search", text)

    def _filter_tree(self, text: str):
        query = text.strip().casefold()
        for index in range(self.tree.topLevelItemCount()):
            screen_item = self.tree.topLevelItem(index)
            screen_name = screen_item.data(0, Qt.ItemDataRole.UserRole)[1]
            screen_matches = not query or query in screen_name.casefold()
            visible_children = 0
            for child_index in range(screen_item.childCount()):
                child = screen_item.child(child_index)
                template_name = child.data(0, Qt.ItemDataRole.UserRole)[2]
                matches = screen_matches or not query or query in template_name.casefold()
                child.setHidden(not matches)
                if matches:
                    visible_children += 1
            screen_item.setHidden(not screen_matches and visible_children == 0)
            if query and visible_children:
                screen_item.setExpanded(True)

    def _on_tree_selection(self):
        if not self.template_path or not isinstance(self.document.get("screens"), dict):
            return
        item = self.tree.currentItem()
        if item is None:
            return
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return
        kind, screen_name, name = data
        self.move_template_up_button.setEnabled(kind == "template")
        self.move_template_down_button.setEnabled(kind == "template")
        if kind == "screen":
            self.current_screen, self.current_name = screen_name, None
            self._show_screen(screen_name)
        else:
            self.current_screen, self.current_name = screen_name, name
            self._show_template(screen_name, name)
        self._save_editor_state()

    def _resolve_image_path(self, source_image: str) -> Path | None:
        candidates = [
            REPO_ROOT / source_image,
            self.template_path.parent / source_image if self.template_path else Path(source_image),
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return candidates[0]

    def _show_screen(self, screen_name: str):
        self._selection_mode = None
        screen = self.document["screens"][screen_name]
        image_path = self._resolve_image_path(str(screen.get("source_image", "")))
        self.preview.set_selection_enabled(False)
        self.preview.set_content(image_path)
        self.image_path_label.setText(f"Source image: {screen.get('source_image', '—')}")
        self._loading = True
        self.screen_name_edit.setText(screen_name)
        self.screen_description_edit.setText(str(screen.get("description", "")))
        self.name_edit.clear()
        self.description_edit.clear()
        for spin in self.source_rect_spins.values():
            spin.setValue(-1)
        self._loading = False
        self.screen_group.show()
        self.editor_group.hide()
        self._set_editor_enabled(False)

    def _on_screen_description_changed(self, text: str):
        if self._loading or not self.current_screen or self.current_name is not None:
            return
        screen = self.document.get("screens", {}).get(self.current_screen)
        if screen is None:
            return
        screen["description"] = text
        self._dirty = True
        self._schedule_history_commit()

    def _show_template(self, screen_name: str, name: str):
        self._selection_mode = None
        self.screen_group.hide()
        self.editor_group.show()
        definition = self.document["screens"][screen_name]["templates"][name]
        screen = self.document["screens"][screen_name]
        image_path = self._resolve_image_path(str(screen.get("source_image", "")))
        self.preview.set_selection_enabled(False)
        self.preview.set_content(
            image_path,
            definition.get("rect"),
            definition.get("search_rect"),
            definition.get("source_rect"),
            preserve_view=True,
        )
        self.image_path_label.setText(f"Source image: {screen.get('source_image', '—')}")
        self._loading = True
        self.name_edit.setText(name)
        self.description_edit.setText(str(definition.get("description", "")))
        rect = definition.get("rect") or {}
        source_rect = definition.get("source_rect") or {}
        search_rect = definition.get("search_rect") or {}
        for key in RECT_KEYS:
            self.rect_spins[key].setValue(int(rect.get(key, -1)))
            self.source_rect_spins[key].setValue(int(source_rect.get(key, -1)))
            self.search_spins[key].setValue(int(search_rect.get(key, -1)))
        self.threshold_spin.setValue(float(definition.get("threshold", 0.85)))
        self.grayscale_check.setChecked(bool(definition.get("grayscale", True)))
        method = str(definition.get("match_method", MATCH_METHODS[0]))
        if self.method_combo.findText(method) < 0:
            self.method_combo.addItem(method)
        self.method_combo.setCurrentText(method)
        self._loading = False
        self._set_editor_enabled(True)

    def _on_template_name_changed(self, text: str):
        if self._loading or not self.current_screen or not self.current_name:
            return

        new_name = text.strip()
        templates = self.document["screens"][self.current_screen]["templates"]
        old_name = self.current_name
        duplicate = bool(new_name and new_name != old_name and new_name in templates)
        if not new_name or duplicate:
            self.name_edit.setStyleSheet("QLineEdit { border: 1px solid #d9534f; }")
            self.name_edit.setToolTip(
                "Template ID không được để trống."
                if not new_name else f"Template ID '{new_name}' đã tồn tại trong screen này."
            )
            return

        self.name_edit.setStyleSheet("")
        self.name_edit.setToolTip("")
        if new_name == old_name:
            return

        # Rename the dictionary key while preserving the template's position.
        renamed_templates = {}
        for key, value in templates.items():
            renamed_templates[new_name if key == old_name else key] = value
        self.document["screens"][self.current_screen]["templates"] = renamed_templates
        self.current_name = new_name

        item = self.tree.currentItem()
        if item is not None:
            item.setText(0, f"◇  {new_name}")
            item.setData(
                0, Qt.ItemDataRole.UserRole,
                ("template", self.current_screen, new_name),
            )

        self._dirty = True
        self._schedule_history_commit()
        self._filter_tree(self.tree_search.text())

    def _finish_template_name_edit(self):
        if self._loading or not self.current_screen or not self.current_name:
            return
        templates = self.document["screens"][self.current_screen]["templates"]
        if self.name_edit.text().strip() != self.current_name:
            self._loading = True
            self.name_edit.setText(self.current_name)
            self._loading = False
        self.name_edit.setStyleSheet("")
        self.name_edit.setToolTip("")

    def _on_field_changed(self, *args):
        if self._loading or not self.current_screen or not self.current_name:
            return
        definition = self.document["screens"][self.current_screen]["templates"][self.current_name]
        definition["description"] = self.description_edit.text()
        rect = {key: self.rect_spins[key].value() for key in RECT_KEYS}
        definition["rect"] = rect
        definition["source_rect"] = {
            key: self.source_rect_spins[key].value() for key in RECT_KEYS
        }
        definition["search_rect"] = {key: self.search_spins[key].value() for key in RECT_KEYS}
        definition["threshold"] = self.threshold_spin.value()
        definition["grayscale"] = self.grayscale_check.isChecked()
        definition["match_method"] = self.method_combo.currentText()
        self._dirty = True
        self._schedule_history_commit()
        screen = self.document["screens"][self.current_screen]
        image_path = self._resolve_image_path(str(screen.get("source_image", "")))
        self.preview.set_overlays(
            rect=definition["rect"],
            search_rect=definition["search_rect"],
            source_rect=definition["source_rect"],
        )

    @staticmethod
    def _compact_rect_json(content: str) -> str:
        """Keep the three coordinate objects compact and easy to scan."""
        import re

        pattern = re.compile(
            r'("(?:rect|search_rect|source_rect)": )\{\n'
            r'\s+"(top|left|right|bottom)": (-?\d+),\n'
            r'\s+"(top|left|right|bottom)": (-?\d+),\n'
            r'\s+"(top|left|right|bottom)": (-?\d+),\n'
            r'\s+"(top|left|right|bottom)": (-?\d+)\n'
            r'(\s*)\}'
        )

        def compact(match):
            values = dict(zip(
                (match.group(2), match.group(4), match.group(6), match.group(8)),
                (match.group(3), match.group(5), match.group(7), match.group(9)),
            ))
            ordered = ", ".join(
                f'"{key}": {values[key]}'
                for key in ("top", "left", "right", "bottom")
            )
            return f'{match.group(1)}{{ {ordered} }}'

        return pattern.sub(compact, content)

    def _document_for_save(self) -> dict:
        """Remove obsolete import metadata and keep coordinate fields adjacent."""
        import copy

        document = copy.deepcopy(self.document)

        def clean(value):
            if isinstance(value, dict):
                value.pop("_import_source_image", None)
                for child in value.values():
                    clean(child)
            elif isinstance(value, list):
                for child in value:
                    clean(child)

        clean(document)
        for screen in document.get("screens", {}).values():
            templates = screen.get("templates", {})
            for name, definition in list(templates.items()):
                if not isinstance(definition, dict):
                    continue
                ordered = {}
                for key in ("source_rect", "rect", "search_rect"):
                    if key in definition:
                        ordered[key] = definition[key]
                ordered.update(
                    (key, value)
                    for key, value in definition.items()
                    if key not in ordered
                )
                templates[name] = ordered
        return document

    def save_file(self):
        self._write_current_file("Đã lưu")

    def format_file(self):
        """Normalize the currently opened JSON file and write it back."""
        self._write_current_file("Đã format")

    def _write_current_file(self, success_message: str):
        if not self.template_path:
            return
        self._history_timer.stop()
        self._commit_history()
        try:
            document = self._document_for_save()
            content = json.dumps(document, ensure_ascii=False, indent=2)
            content = self._compact_rect_json(content) + "\n"
            temporary = self.template_path.with_suffix(self.template_path.suffix + ".tmp")
            temporary.write_text(content, encoding="utf-8")
            temporary.replace(self.template_path)
        except OSError as exc:
            QMessageBox.critical(self, "Không lưu được template", str(exc))
            return
        self._dirty = False
        self._saved_document_snapshot = self._snapshot_document()
        self._history_current = self._saved_document_snapshot
        self.settings.setValue("last_file", str(self.template_path))

    def add_screen(self):
        if not self.template_path:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Thêm Screen")
        dialog.setMinimumWidth(620)
        layout = QVBoxLayout(dialog)

        form = QFormLayout()
        name_edit = QLineEdit()
        name_edit.setPlaceholderText("ten_screen")
        form.addRow("Tên screen:", name_edit)

        path_row = QHBoxLayout()
        source_edit = QLineEdit()
        source_edit.setPlaceholderText("Nhập đường dẫn source image, kể cả file chưa tồn tại")
        browse_button = QPushButton("Chọn file...")
        path_row.addWidget(source_edit, 1)
        path_row.addWidget(browse_button)
        form.addRow("Source image:", path_row)
        layout.addLayout(form)

        def browse_source_image():
            start_dir = str(self.template_path.parent / "resources" / "screens")
            image, _ = QFileDialog.getOpenFileName(
                dialog, "Chọn source image", start_dir,
                "Images (*.png *.jpg *.jpeg *.bmp *.webp)",
            )
            if image:
                source_edit.setText(image)

        browse_button.clicked.connect(browse_source_image)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Tạo Screen")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        name = name_edit.text().strip()
        image = source_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Thiếu tên", "Hãy nhập tên screen.")
            return
        if name in self.document["screens"]:
            QMessageBox.warning(self, "Trùng tên", "Screen này đã tồn tại trong file.")
            return
        if not image:
            QMessageBox.warning(self, "Thiếu đường dẫn", "Hãy nhập hoặc chọn source image.")
            return

        image_path = Path(image).expanduser()
        if not image_path.is_absolute():
            image_path = (self.template_path.parent / image_path).resolve()
        else:
            image_path = image_path.resolve()
        try:
            source_image = image_path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            source_image = str(image_path)

        self._history_timer.stop()
        self._commit_history()
        self.document["screens"][name] = {"source_image": source_image, "templates": {}}
        self._dirty = True
        self._commit_history()
        self._populate_tree()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole)[1] == name:
                self.tree.setCurrentItem(item)
                break

    def _new_template_definition(self, rect=None, search_rect=None, source_rect=None):
        empty_rect = {"top": -1, "left": -1, "right": -1, "bottom": -1}
        definition = {
            "description": "",
            "rect": dict(rect or empty_rect),
            "source_rect": dict(source_rect or empty_rect),
            "search_rect": dict(search_rect or empty_rect),
            "anchor": {"x": -1, "y": -1},
            "threshold": 0.85,
            "grayscale": True,
            "match_method": "TM_CCOEFF_NORMED",
        }
        return definition

    def _insert_template(self, screen_name: str, name: str, definition: dict):
        templates = self.document["screens"][screen_name].setdefault("templates", {})
        if name in templates:
            QMessageBox.warning(self, "Trùng tên", f"Template '{name}' đã tồn tại trong screen '{screen_name}'.")
            return False
        self._history_timer.stop()
        self._commit_history()
        templates[name] = definition
        self._dirty = True
        self._commit_history()
        self._populate_tree()
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            if parent.data(0, Qt.ItemDataRole.UserRole)[1] == screen_name:
                for j in range(parent.childCount()):
                    child = parent.child(j)
                    if child.data(0, Qt.ItemDataRole.UserRole)[2] == name:
                        self.tree.setCurrentItem(child)
                        break
        return True

    def add_template(self):
        if not self.current_screen or self.current_screen not in self.document.get("screens", {}):
            QMessageBox.information(self, "Chưa chọn screen", "Hãy chọn screen cần thêm template trước.")
            return
        screen = self.document["screens"][self.current_screen]
        image_path = self._resolve_image_path(str(screen.get("source_image", "")))
        if not image_path or not image_path.is_file():
            QMessageBox.critical(self, "Không tìm thấy ảnh", "Không đọc được source_image của screen hiện tại.")
            return
        self._selection_mode = "add_template"
        self._set_editor_enabled(False)
        self.preview.set_selection_enabled(True)

    def _start_rect_selection(self, mode: str):
        if not self.current_screen or not self.current_name:
            return
        self._selection_mode = mode
        self.preview.set_selection_enabled(True)

    def _on_preview_region_selected(self, rect):
        if self._selection_mode in ("rect", "source_rect", "search_rect"):
            mode, self._selection_mode = self._selection_mode, None
            self.preview.set_selection_enabled(False)
            inputs = {
                "rect": self.rect_spins,
                "source_rect": self.source_rect_spins,
                "search_rect": self.search_spins,
            }[mode]
            self._loading = True
            for key in RECT_KEYS:
                inputs[key].setValue(int(rect[key]))
            self._loading = False
            self._on_field_changed()
            return

        if self._selection_mode != "add_template" or not self.current_screen:
            return
        self._selection_mode = None
        self.preview.set_selection_enabled(False)
        name, accepted = QInputDialog.getText(self, "Add Template", "Tên template key:")
        name = name.strip()
        if not accepted or not name:
            self._set_editor_enabled(bool(self.current_name))
            return
        if not self._insert_template(
            self.current_screen,
            name,
            self._new_template_definition(rect=rect, source_rect=rect),
        ):
            self._set_editor_enabled(bool(self.current_name))

    @staticmethod
    def _replace_image_region(source_path: Path, target_path: Path, source_rect: dict, target_rect: dict):
        """Paste the source crop into the destination image and replace it on disk."""
        left, top, right, bottom = (int(source_rect[key]) for key in ("left", "top", "right", "bottom"))
        target_left, target_top, target_right, target_bottom = (
            int(target_rect[key]) for key in ("left", "top", "right", "bottom")
        )
        width, height = right - left, bottom - top
        if width <= 0 or height <= 0:
            raise ValueError("RECT ảnh nguồn không hợp lệ.")
        if target_right - target_left != width or target_bottom - target_top != height:
            raise ValueError("Kích thước RECT đích không khớp RECT nguồn.")

        with Image.open(source_path) as source_file:
            source_image = source_file.convert("RGBA")
            if left < 0 or top < 0 or right > source_image.width or bottom > source_image.height:
                raise ValueError("RECT ảnh nguồn vượt ngoài kích thước ảnh.")
            crop = source_image.crop((left, top, right, bottom))

        with Image.open(target_path) as target_file:
            target_format = target_file.format
            target_info = target_file.info.copy()
            target_image = target_file.copy()
            if target_left < 0 or target_top < 0 or target_right > target_image.width or target_bottom > target_image.height:
                raise ValueError("RECT ảnh đích vượt ngoài kích thước ảnh.")
            if target_image.mode in ("RGBA", "LA"):
                replacement = crop.convert(target_image.mode)
            elif target_image.mode == "RGB":
                replacement = crop.convert("RGB")
            else:
                target_image = target_image.convert("RGBA")
                replacement = crop
            target_image.paste(replacement, (target_left, target_top))

        if target_format is None:
            target_format = Image.registered_extensions().get(target_path.suffix.lower())
        if not target_format:
            raise ValueError("Không xác định được định dạng ảnh đích.")

        temp_path = target_path.with_name(f".{target_path.stem}.import_tmp{target_path.suffix}")
        save_options = {}
        if target_format == "JPEG":
            if target_image.mode != "RGB":
                target_image = target_image.convert("RGB")
            save_options["quality"] = 95
        if target_info.get("exif"):
            save_options["exif"] = target_info["exif"]
        if target_info.get("icc_profile"):
            save_options["icc_profile"] = target_info["icc_profile"]
        try:
            target_image.save(temp_path, format=target_format, **save_options)
            os.replace(temp_path, target_path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    def import_template(self):
        if not self.current_screen or self.current_screen not in self.document.get("screens", {}):
            QMessageBox.information(self, "Chưa chọn screen", "Hãy chọn screen đích trước.")
            return
        source_file, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh template nguồn",
            str(self.template_path.parent if self.template_path else REPO_ROOT),
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if not source_file:
            return
        screen = self.document["screens"][self.current_screen]
        target_path = self._resolve_image_path(str(screen.get("source_image", "")))
        if not target_path or not target_path.is_file():
            QMessageBox.critical(self, "Không tìm thấy ảnh", "Không đọc được source_image của screen đích.")
            return
        dialog = TemplateImportDialog(Path(source_file), target_path, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = dialog.name_edit.text().strip()
        try:
            self._replace_image_region(
                Path(source_file),
                target_path,
                dialog.source_crop_rect,
                dialog.destination_crop_rect,
            )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(
                self, "Không cập nhật được ảnh đích",
                f"Không thể ghi vùng ảnh nguồn vào ảnh đích:\n{exc}",
            )
            return

        definition = self._new_template_definition(
            rect=dialog.target_rect,
            search_rect=dialog.search_rect,
            source_rect=dialog.source_rect,
        )
        definition["anchor"] = dict(dialog.anchor)
        self._insert_template(self.current_screen, name, definition)

    def add_object(self):
        if not self.document:
            return
        screen_names = list(self.document["screens"])
        if not screen_names:
            QMessageBox.information(self, "Chưa có screen", "File chưa có screen để thêm object.")
            return
        screen_name = self.current_screen
        if screen_name not in self.document["screens"]:
            screen_name, ok = QInputDialog.getItem(self, "Chọn screen", "Screen:", screen_names, 0, False)
            if not ok:
                return
        name, ok = QInputDialog.getText(self, "Thêm object", "Tên object:")
        name = name.strip()
        if not ok or not name:
            return
        templates = self.document["screens"][screen_name].setdefault("templates", {})
        if name in templates:
            QMessageBox.warning(self, "Trùng tên", "Object này đã tồn tại trong screen.")
            return
        self._history_timer.stop()
        self._commit_history()
        templates[name] = self._new_template_definition()
        self._dirty = True
        self._commit_history()
        self._populate_tree()
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            if parent.data(0, Qt.ItemDataRole.UserRole)[1] == screen_name:
                for j in range(parent.childCount()):
                    child = parent.child(j)
                    if child.data(0, Qt.ItemDataRole.UserRole)[2] == name:
                        self.tree.setCurrentItem(child)
                        break

    def remove_object(self):
        if not self.current_screen or not self.current_name:
            return
        answer = QMessageBox.question(
            self, "Xóa object",
            f"Bạn có chắc muốn xóa '{self.current_name}' khỏi screen '{self.current_screen}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._history_timer.stop()
        self._commit_history()
        del self.document["screens"][self.current_screen]["templates"][self.current_name]
        self.current_name = None
        self._dirty = True
        self._commit_history()
        self._populate_tree()
        self._set_editor_enabled(False)
        self.preview.set_content(None)
        self.name_edit.clear()
        self.description_edit.clear()

    def export_templates(self):
        if not self.document.get("screens"):
            return
        dialog = TemplateExportDialog(self.document["screens"], self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        target_name = dialog.target_combo.currentText()
        source_names = [
            name for name in dialog.selected_screens()
            if name != target_name
        ]
        if not source_names:
            QMessageBox.information(
                self, "Chưa chọn screen",
                "Hãy chọn ít nhất một screen nguồn khác với screen đích.",
            )
            return

        target_screen = self.document["screens"][target_name]
        target_source_image = str(target_screen.get("source_image", "")).strip()
        target_path = (
            self._resolve_image_path(target_source_image)
            if target_source_image else None
        )
        target_image_exists = bool(target_path and target_path.is_file())

        # The target is placed first. If its old image is missing, start with
        # the selected source screens and replace the target image with a new one.
        screen_names = (
            ([target_name] if target_image_exists else []) + source_names
        )
        screen_images = []
        definitions = {}
        used_names = set()
        y_offset = 0
        expected_width = None

        for screen_name in screen_names:
            screen = self.document["screens"][screen_name]
            source_value = str(screen.get("source_image", "")).strip()
            source_path = self._resolve_image_path(source_value) if source_value else None
            if not source_path or not source_path.is_file():
                QMessageBox.critical(
                    self, "Không tìm thấy ảnh",
                    f"Không tìm thấy ảnh nguồn của screen '{screen_name}':\n{source_value}",
                )
                return

            try:
                with Image.open(source_path) as image:
                    screen_image = image.convert("RGBA")
            except OSError as exc:
                QMessageBox.critical(
                    self, "Không thể đọc ảnh",
                    f"Không thể đọc ảnh của screen '{screen_name}':\n{exc}",
                )
                return

            if expected_width is None:
                expected_width = screen_image.width
            elif screen_image.width != expected_width:
                QMessageBox.critical(
                    self, "Kích thước ảnh không khớp",
                    f"Screen '{screen_name}' có chiều rộng {screen_image.width}px, "
                    f"trong khi các screen trước đó rộng {expected_width}px. "
                    "Các ảnh phải có cùng chiều rộng để ghép dọc.",
                )
                return

            screen_images.append((screen_name, screen_image, y_offset))
            for template_name, original_definition in screen.get("templates", {}).items():
                output_name = template_name
                suffix = 1
                while output_name in used_names:
                    output_name = f"{template_name}_{suffix}"
                    suffix += 1
                used_names.add(output_name)

                definition = copy.deepcopy(original_definition)
                for rect_key in ("rect", "source_rect"):
                    rect = definition.get(rect_key)
                    if isinstance(rect, dict) and "top" in rect and "bottom" in rect:
                        rect["top"] += y_offset
                        rect["bottom"] += y_offset
                definitions[output_name] = definition

            y_offset += screen_image.height

        if not screen_images:
            QMessageBox.information(
                self, "Không có ảnh",
                "Không có screen nào có ảnh nguồn để ghép.",
            )
            return

        if target_path is None:
            QMessageBox.critical(
                self, "Thiếu ảnh đích",
                f"Screen '{target_name}' chưa khai báo source_image. "
                "Không thể xác định file ảnh cần được thay thế.",
            )
            return
        output_path = target_path
        temporary_path = None

        try:
            merged_image = Image.new(
                "RGBA", (expected_width, y_offset), (0, 0, 0, 0)
            )
            for _screen_name, screen_image, top in screen_images:
                merged_image.paste(screen_image, (0, top))

            output_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                prefix=f".{output_path.stem}_",
                suffix=".tmp.png",
                dir=output_path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)

            merged_image.save(temporary_path, format="PNG")
            os.replace(temporary_path, output_path)
            temporary_path = None
        except OSError as exc:
            QMessageBox.critical(self, "Không thể ghép ảnh", str(exc))
            return
        finally:
            if temporary_path and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError:
                    pass

        self._history_timer.stop()
        self._commit_history()
        # Exporting templates must not change the screen's original source_image.
        target_screen["templates"] = definitions
        self._dirty = True
        self._commit_history()
        self._populate_tree()
        self.current_screen, self.current_name = target_name, None
        self._show_screen(target_name)
        QMessageBox.information(
            self, "Export hoàn tất",
            f"Đã ghép {len(screen_images)} screen theo chiều dọc vào '{target_name}'.\\n"
            f"Kích thước ảnh mới: {merged_image.width}x{merged_image.height}px.\\n"
            f"Đã chuyển {len(definitions)} template sang tọa độ mới.\\n"
            f"Ảnh đã ghép: {output_path}\\n"
            "Hãy lưu file JSON để hoàn tất.",
        )

    def _valid_coordinate_rect(rect):
        try:
            return (
                isinstance(rect, dict)
                and all(int(rect[key]) >= 0 for key in RECT_KEYS)
                and int(rect["right"]) > int(rect["left"])
                and int(rect["bottom"]) > int(rect["top"])
            )
        except (KeyError, TypeError, ValueError):
            return False

    @staticmethod
    def _translate_derived_rect(rect, offset_left, offset_top, reverse=False):
        try:
            valid = (
                isinstance(rect, dict)
                and all(key in rect for key in RECT_KEYS)
                and int(rect["right"]) > int(rect["left"])
                and int(rect["bottom"]) > int(rect["top"])
            )
        except (TypeError, ValueError):
            valid = False
        if not valid:
            return dict(rect) if isinstance(rect, dict) else rect
        direction = 1 if reverse else -1
        translated = dict(rect)
        translated["left"] = int(rect["left"]) + direction * offset_left
        translated["right"] = int(rect["right"]) + direction * offset_left
        translated["top"] = int(rect["top"]) + direction * offset_top
        translated["bottom"] = int(rect["bottom"]) + direction * offset_top
        return translated

    @classmethod
    def _derived_template_offset(cls, parent_definition, child_definition):
        """Return the parent-to-child translation using the matching RECT origin."""
        parent_rect = parent_definition.get("rect") or parent_definition.get("source_rect")
        child_rect = child_definition.get("rect") or child_definition.get("source_rect")
        if not cls._valid_coordinate_rect(parent_rect) or not cls._valid_coordinate_rect(child_rect):
            raise ValueError("Không thể xác định điểm neo RECT giữa screen nguồn và screen phụ.")
        return (
            int(parent_rect["left"]) - int(child_rect["left"]),
            int(parent_rect["top"]) - int(child_rect["top"]),
        )

    @staticmethod
    def _calculate_derived_checksum(templates):
        checksum_data = {}
        for name, definition in sorted(templates.items()):
            checksum_data[name] = {
                "rect": definition.get("rect"),
                "search_rect": definition.get("search_rect"),
                "source_rect": definition.get("source_rect") or definition.get("rect"),
            }
        normalized = json.dumps(
            checksum_data,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def _derived_template_names(self, screen):
        return list(screen.get("templates", {}))

    def _resolve_import_path(self, parent_id):
        imports = self.document.get("imports", {})
        value = imports.get(parent_id)
        if not value:
            raise ValueError(f"Không tìm thấy parent_id '{parent_id}' trong imports.")
        path = Path(str(value)).expanduser()
        if not path.is_absolute():
            path = (self.template_path.parent / path) if self.template_path else path
        return path.resolve()

    def _load_parent_document(self, parent_id):
        path = self._resolve_import_path(parent_id)
        if self.template_path and path == self.template_path.resolve():
            return path, self.document
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy file nguồn: {path}")
        modified = path.stat().st_mtime_ns
        cache_key = str(path)
        cached = self._json_cache.get(cache_key)
        if cached and cached["modified"] == modified:
            return path, cached["document"]
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or not isinstance(document.get("screens"), dict):
            raise ValueError(f"File nguồn không có cấu trúc screens hợp lệ: {path}")
        self._json_cache[cache_key] = {
            "modified": modified,
            "document": document,
        }
        return path, document

    def _save_external_document(self, path, document):
        content = json.dumps(document, ensure_ascii=False, indent=2)
        content = self._compact_rect_json(content) + "\n"
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
        self._json_cache.pop(str(path.resolve()), None)

    def _write_derived_image(self, parent_screen, templates, screen_name, parent_file_path=None):
        source_value = str(parent_screen.get("source_image", ""))
        candidates = [REPO_ROOT / source_value]
        if parent_file_path is not None:
            candidates.append(parent_file_path.parent / source_value)
        if self.template_path:
            candidates.append(self.template_path.parent / source_value)
        source_path = next((path for path in candidates if path.is_file()), candidates[0])
        if not source_path or not source_path.is_file():
            raise FileNotFoundError(
                f"Không tìm thấy source_image của screen nguồn: {parent_screen.get('source_image', '')}"
            )

        safe_name = "".join(
            char if char.isalnum() or char in "-_." else "_"
            for char in screen_name
        )
        output_path = source_path.with_name(f"{source_path.stem}_{safe_name}_derived.png")
        entries = [
            {
                "key": name,
                "name": name,
                "definition": definition,
                "source_path": source_path,
            }
            for name, definition in templates.items()
        ]
        crop_items, placements = _build_template_atlas(entries, output_path, padding=2)

        try:
            image_value = output_path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            image_value = str(output_path)
        return image_value, output_path, crop_items, placements

    def export_derived_screen(self):
        if not self.template_path or not self.document.get("screens"):
            return
        dialog = DerivedScreenExportDialog(self.document["screens"], self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        screen_name = dialog.screen_name_edit.text().strip()
        output_value = dialog.output_path_edit.text().strip()
        parent_name = dialog.parent_combo.currentText()
        selected_names = dialog.selected_templates()
        if not screen_name:
            QMessageBox.warning(self, "Thiếu tên", "Hãy nhập tên screen phụ.")
            return
        if not output_value:
            QMessageBox.warning(self, "Thiếu file JSON", "Hãy nhập hoặc chọn file JSON đích.")
            return
        output_path = Path(output_value).expanduser()
        if not output_path.is_absolute():
            output_path = (self.template_path.parent / output_path).resolve()
        else:
            output_path = output_path.resolve()
        if output_path.suffix.lower() != ".json":
            output_path = output_path.with_suffix(".json")
        if dialog.target_document_error:
            QMessageBox.critical(self, "File JSON đích không hợp lệ", dialog.target_document_error)
            return
        if not selected_names:
            QMessageBox.warning(self, "Chưa chọn template", "Hãy chọn ít nhất một template.")
            return
        parent_screen = self.document["screens"][parent_name]
        source_templates = {
            name: parent_screen.get("templates", {}).get(name, {})
            for name in selected_names
        }
        if any(not definition for definition in source_templates.values()):
            QMessageBox.critical(self, "Export thất bại", "Không tìm thấy template nguồn đã chọn.")
            return

        try:
            if output_path.exists():
                target_document = json.loads(output_path.read_text(encoding="utf-8"))
                if not isinstance(target_document, dict) or not isinstance(target_document.get("screens"), dict):
                    raise ValueError(f"File JSON đích không có cấu trúc screens hợp lệ: {output_path}")
            else:
                target_document = {"screens": {}}
            image_value, image_path, crop_items, placements = self._write_derived_image(
                parent_screen, source_templates, screen_name, self.template_path
            )
            child_templates = {}
            for name, definition in source_templates.items():
                copied = json.loads(json.dumps(definition))
                source_rect = _template_source_rect(definition, name)
                atlas_left, atlas_top = placements[name]
                delta_left = atlas_left - source_rect["left"]
                delta_top = atlas_top - source_rect["top"]
                translated_rects = {}
                for field in ("source_rect", "rect", "search_rect"):
                    value = source_rect if field == "source_rect" else copied.get(field)
                    translated_rects[field] = self._translate_derived_rect(
                        value, -delta_left, -delta_top
                    )
                ordered = {
                    "source_rect": translated_rects["source_rect"],
                    "rect": translated_rects["rect"],
                    "search_rect": translated_rects["search_rect"],
                }
                ordered.update(
                    (key, value)
                    for key, value in copied.items()
                    if key not in ("source_rect", "rect", "search_rect")
                )
                child_templates[name] = ordered

            source_file = str(self.template_path.resolve())
            imports = target_document.setdefault("imports", {})
            parent_id = next(
                (
                    key for key, value in imports.items()
                    if str(Path(str(value)).expanduser().resolve()) == source_file
                ),
                None,
            )
            if parent_id is None:
                parent_id = uuid.uuid4().hex
                imports[parent_id] = source_file
            target_document["screens"][screen_name] = {
                "source_image": image_value,
                "parent": {
                    "id": parent_id,
                    "screen": parent_name,
                },
                "checksum": self._calculate_derived_checksum(source_templates),
                "templates": child_templates,
            }

            if output_path == self.template_path.resolve():
                self._history_timer.stop()
                self._commit_history()
                self.document = target_document
                self._dirty = True
                self._commit_history()
                self._populate_tree()
                for index in range(self.tree.topLevelItemCount()):
                    item = self.tree.topLevelItem(index)
                    data = item.data(0, Qt.ItemDataRole.UserRole)
                    if data and data[1] == screen_name:
                        self.tree.setCurrentItem(item.child(0) if item.childCount() else item)
                        break
                save_message = "Hãy lưu file JSON hiện tại để hoàn tất."
            else:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                content = json.dumps(target_document, ensure_ascii=False, indent=2)
                content = self._compact_rect_json(content) + "\n"
                temporary = output_path.with_suffix(output_path.suffix + ".tmp")
                temporary.write_text(content, encoding="utf-8")
                temporary.replace(output_path)
                save_message = f"File JSON đích đã được tạo/cập nhật: {output_path}"

        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.critical(self, "Export Derived Screen thất bại", str(exc))
            return

        QMessageBox.information(
            self,
            "Export Derived Screen hoàn tất",
            f"Đã tạo '{screen_name}' từ '{parent_name}'.\\n"
            f"File JSON: {output_path}\\n"
            f"Ảnh crop: {image_path}\\n"
            f"Số template: {len(child_templates)}\\n\\n"
            f"{save_message}",
        )

    def _sync_derived_screen(self, direction):
        if not self.current_screen:
            return
        child_screen = self.document.get("screens", {}).get(self.current_screen, {})
        parent = child_screen.get("parent", {})
        parent_id = parent.get("id") or child_screen.get("parent_id")
        parent_name = parent.get("screen") or child_screen.get("parent_screen")
        if not parent_id or not parent_name:
            return
        if direction not in ("pull", "push"):
            return
        try:
            parent_path, parent_document = self._load_parent_document(parent_id)
            if parent_name not in parent_document.get("screens", {}):
                raise ValueError(f"Không tìm thấy screen nguồn '{parent_name}'.")
            parent_screen = parent_document["screens"][parent_name]
            child_templates = child_screen.get("templates", {})
            names = list(child_templates)
            parent_templates = parent_screen.get("templates", {})
            missing = [name for name in names if name not in parent_templates]
            if missing:
                raise ValueError(
                    "Các template sau không còn trong screen nguồn: " + ", ".join(missing)
                )
            source_subset = {name: parent_templates[name] for name in names}
            current_parent_checksum = self._calculate_derived_checksum(source_subset)
            saved_checksum = child_screen.get("checksum", "")

            if direction == "pull":
                if current_parent_checksum == saved_checksum:
                    QMessageBox.information(self, "Pull", "Screen phụ đã đồng bộ, không có thay đổi.")
                    return
                child_parent_view = {}
                for name, definition in child_templates.items():
                    offset_left, offset_top = self._derived_template_offset(
                        parent_templates[name], definition
                    )
                    restored = json.loads(json.dumps(definition))
                    for field in ("rect", "search_rect", "source_rect"):
                        restored[field] = self._translate_derived_rect(
                            restored.get(field), offset_left, offset_top, reverse=True
                        )
                    child_parent_view[name] = restored
                if self._calculate_derived_checksum(child_parent_view) != saved_checksum:
                    raise ValueError(
                        "Screen nguồn và screen phụ đều đã thay đổi. "
                        "Không thể Pull tự động vì sẽ mất chỉnh sửa trên screen phụ. "
                        "Hãy Push hoặc xử lý xung đột trước."
                    )
                image_value, image_path, crop_items, placements = self._write_derived_image(
                    parent_screen, source_subset, self.current_screen, parent_path
                )
                updated_templates = {}
                for name in names:
                    current = json.loads(json.dumps(child_templates[name]))
                    source = source_subset[name]
                    source_rect = _template_source_rect(source, name)
                    atlas_left, atlas_top = placements[name]
                    delta_left = atlas_left - source_rect["left"]
                    delta_top = atlas_top - source_rect["top"]
                    for field in ("rect", "search_rect", "source_rect"):
                        value = source_rect if field == "source_rect" else source.get(field)
                        current[field] = self._translate_derived_rect(
                            value, -delta_left, -delta_top
                        )
                    updated_templates[name] = current
                self._history_timer.stop()
                self._commit_history()
                child_screen["templates"] = updated_templates
                child_screen["source_image"] = image_value
                child_screen["checksum"] = current_parent_checksum
                self._dirty = True
                self._commit_history()
                self._populate_tree()
                self.current_screen, self.current_name = self.current_screen, None
                self._show_screen(self.current_screen)
                QMessageBox.information(
                    self, "Pull hoàn tất",
                    f"Đã cập nhật '{self.current_screen}' từ '{parent_name}'.\nẢnh crop: {image_path}",
                )
                return

            if current_parent_checksum != saved_checksum:
                raise ValueError(
                    "Screen nguồn đã thay đổi kể từ lần đồng bộ gần nhất. "
                    "Hãy Pull trước khi Push để tránh ghi đè thay đổi của screen nguồn."
                )
            self._history_timer.stop()
            self._commit_history()
            updated_parent_templates = json.loads(json.dumps(parent_screen.get("templates", {})))
            for name in names:
                offset_left, offset_top = self._derived_template_offset(
                    updated_parent_templates[name], child_templates[name]
                )
                updated = dict(updated_parent_templates[name])
                child = child_templates[name]
                for field in ("rect", "search_rect", "source_rect"):
                    updated[field] = self._translate_derived_rect(
                        child.get(field), offset_left, offset_top, reverse=True
                    )
                updated_parent_templates[name] = updated
            new_subset = {name: updated_parent_templates[name] for name in names}
            new_checksum = self._calculate_derived_checksum(new_subset)

            if parent_path == self.template_path.resolve():
                self._history_timer.stop()
                self._commit_history()
                parent_screen["templates"] = updated_parent_templates
                child_screen["checksum"] = new_checksum
                self._dirty = True
                self._commit_history()
            else:
                parent_document["screens"][parent_name]["templates"] = updated_parent_templates
                self._save_external_document(parent_path, parent_document)
                child_screen["checksum"] = new_checksum
                self._dirty = True
                self._commit_history()
            QMessageBox.information(
                self, "Push hoàn tất",
                f"Đã đẩy {len(names)} template từ '{self.current_screen}' về "
                f"'{parent_name}'.\n"
                + ("File nguồn đã được lưu ngay." if parent_path != self.template_path.resolve()
                   else "Hãy lưu file JSON hiện tại để hoàn tất."),
            )
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.critical(self, direction.capitalize() + " thất bại", str(exc))

    def close_template(self):
        if not self.template_path or not self._confirm_discard():
            return

        self._history_timer.stop()
        self.tree.blockSignals(True)
        self.tree.clear()
        self.tree.blockSignals(False)
        self.settings.remove("last_file")
        self.template_path = None
        self.document = {"screens": {}}
        self._json_cache.clear()
        self.current_screen = self.current_name = None
        self._dirty = False
        self._reset_history()
        self.preview.set_content(None)
        self.image_path_label.setText("Source image: —")
        self.setWindowTitle("DCTQ Auto - Template Editor")
        self.title_bar.title_label.setText("DCTQ Auto - Template Editor")
        self.title_bar.title_label.setToolTip("")
        self._set_editor_enabled(False)

    def closeEvent(self, event):
        if not self._dirty:
            self._save_window_settings()
            event.accept()
            return

        answer = QMessageBox.question(
            self,
            "Lưu thay đổi",
            "Bạn có muốn lưu các thay đổi trước khi thoát không?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.save_file()
            if not self._dirty:
                self._save_window_settings()
                event.accept()
            else:
                event.ignore()
        elif answer == QMessageBox.StandardButton.No:
            self._save_window_settings()
            event.accept()
        else:
            event.ignore()
