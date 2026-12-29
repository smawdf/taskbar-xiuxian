from __future__ import annotations

import ctypes
import json
import math
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QPoint, QRect, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QMenu, QSizePolicy, QSlider,
    QSpinBox, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from game_engine import GameEngine


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


USER32 = ctypes.WinDLL("user32", use_last_error=True)
USER32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
USER32.FindWindowW.restype = wintypes.HWND
USER32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
USER32.GetWindowRect.restype = wintypes.BOOL
USER32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
USER32.MonitorFromWindow.restype = wintypes.HMONITOR
USER32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
USER32.GetMonitorInfoW.restype = wintypes.BOOL


def taskbar_geometry() -> tuple[QRect, QRect]:
    """Convert native taskbar coordinates into Qt logical screen coordinates."""
    screen = QApplication.primaryScreen()
    handle = USER32.FindWindowW("Shell_TrayWnd", None)
    native = wintypes.RECT()
    monitor = MonitorInfo()
    monitor.cbSize = ctypes.sizeof(MonitorInfo)
    if (handle and USER32.GetWindowRect(handle, ctypes.byref(native))
            and USER32.GetMonitorInfoW(USER32.MonitorFromWindow(handle, 2), ctypes.byref(monitor))):
        screen = next((item for item in QApplication.screens() if item.name() == monitor.szDevice), screen)
        bounds = screen.geometry()
        scale = screen.devicePixelRatio()
        rect = QRect(
            bounds.left() + round((native.left - monitor.rcMonitor.left) / scale),
            bounds.top() + round((native.top - monitor.rcMonitor.top) / scale),
            round((native.right - native.left) / scale),
            round((native.bottom - native.top) / scale),
        )
        return rect, bounds
    bounds = screen.geometry()
    return QRect(bounds.left(), bounds.bottom() - 47, bounds.width(), 48), bounds


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class MeditatingSprite(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self.frame = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(700)
        self.setToolTip("盘腿打坐中")

    def advance(self) -> None:
        self.frame = (self.frame + 1) % 2
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        dark = QColor("#1e2930")
        skin = QColor("#d99b73")
        robe = QColor("#486b60")
        gold = QColor("#b78331")
        glow = QColor("#c7a24c")
        x = 10
        painter.fillRect(x + 8, 3, 12, 4, dark)
        painter.fillRect(x + 5, 7, 18, 11, skin)
        painter.fillRect(x + 5, 7, 18, 3, dark)
        painter.fillRect(x + 8, 12, 3, 2, QColor("#111111"))
        painter.fillRect(x + 17, 12, 3, 2, QColor("#111111"))
        painter.fillRect(x + 7, 18, 15, 11, robe)
        painter.fillRect(x + 4, 21, 5, 7, robe)
        painter.fillRect(x + 20, 21, 5, 7, robe)
        painter.fillRect(x + 3, 29, 11, 4, dark)
        painter.fillRect(x + 15, 29, 11, 4, dark)
        painter.fillRect(x + 6, 33, 20, 3, dark)
        painter.fillRect(x + 1, 34, 5, 2, gold)
        painter.fillRect(x + 26, 34, 5, 2, gold)
        if self.frame:
            painter.fillRect(x - 2, 18, 2, 4, glow)
            painter.fillRect(x + 31, 17, 2, 4, glow)
        else:
            painter.fillRect(x - 2, 24, 2, 4, glow)
            painter.fillRect(x + 31, 25, 2, 4, glow)


class PositionDialog(QDialog):
    def __init__(self, bar: TaskbarBar):
        super().__init__(bar)
        self.bar = bar
        self.original = bar.position_ratio
        self.setWindowTitle("修仙条位置")
        self.setMinimumWidth(460)
        self.setStyleSheet("""
            QDialog { background: #142723; color: #f5ead1; }
            QLabel { color: #f5ead1; }
            QSpinBox { background: #203e35; color: #f5ead1; padding: 5px; }
            QSlider::groove:horizontal { height: 5px; background: #426657; border-radius: 2px; }
            QSlider::handle:horizontal { width: 14px; margin: -5px 0; background: #e4b35c; border-radius: 7px; }
            QPushButton { background: #294e40; color: #f5ead1; padding: 7px 16px; border: 1px solid #5c7c65; border-radius: 5px; }
        """)
        root = QVBoxLayout(self)
        help_label = QLabel("滑动时立即预览。0% 贴左边，100% 贴右边。")
        help_label.setWordWrap(True)
        root.addWidget(help_label)
        form = QFormLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setValue(round(bar.position_ratio * 1000))
        self.slider.setAccessibleName("横向位置百分比")
        form.addRow("横向位置", self.slider)
        self.offset = QSpinBox()
        self.offset.setSuffix(" 像素")
        self.offset.setAccessibleName("距左边的像素")
        form.addRow("距左边", self.offset)
        self.value_label = QLabel()
        form.addRow(self.value_label)
        root.addLayout(form)
        self.note = QLabel("修仙条固定显示在任务栏上方。信息会自动换行，0% 对齐左边，100% 对齐右边。")
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        self.slider.valueChanged.connect(self.preview_slider)
        self.offset.valueChanged.connect(self.preview_offset)
        self.update_fields()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存位置")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def update_fields(self) -> None:
        span = self.bar.position_span()
        self.offset.blockSignals(True)
        self.offset.setRange(0, span)
        self.offset.setValue(round(self.bar.position_ratio * span))
        self.offset.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.bar.position_ratio * 1000))
        self.slider.blockSignals(False)
        self.value_label.setText(f"{self.bar.position_ratio * 100:.1f}%    ·    可移动范围 0–{span} 像素")

    def preview_slider(self, value: int) -> None:
        self.bar.position_ratio = value / 1000
        self.bar.reposition()
        self.update_fields()

    def preview_offset(self, value: int) -> None:
        span = self.bar.position_span()
        self.bar.position_ratio = value / span if span else 0.0
        self.bar.reposition()
        self.update_fields()

    def accept(self) -> None:
        self.bar.save_settings()
        super().accept()

    def reject(self) -> None:
        self.bar.position_ratio = self.original
        self.bar.reposition()
        super().reject()


class TaskbarBar(QWidget):
    def __init__(self, engine: GameEngine, settings_path: Path, panel_factory: Callable, icon):
        super().__init__()
        self.engine = engine
        self.settings_path = settings_path
        self.panel_factory = panel_factory
        self.settings = self.load_settings()
        self.position_ratio = self.settings["position_ratio"]
        self.dock_mode = "above"
        self.panel = None
        self.drag_start_global = None
        self.drag_origin = QPoint()
        self._layout_widths = None
        self._last_dock = None
        self.setWindowTitle("任务栏修仙录")
        self.setWindowIcon(icon)
        window_type = Qt.WindowType.Window if "--inspect-ui" in sys.argv else Qt.WindowType.Tool
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | window_type | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(12)
        self.setFont(font)
        self.setObjectName("gameBar")
        self.setStyleSheet("""
            QLabel { background: transparent; color: #111111; border: 0; }
            QLabel#activity { color: #111111; }
            QLabel#dragHandle { color: #111111; font-size: 18px; }
            QLabel#actionLink { color: #111111; padding: 0 5px; }
            QLabel#actionLink:hover { color: #444444; }
        """)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(8, 4, 8, 6)
        self.row.setSpacing(8)
        self.sprite = MeditatingSprite(self)
        self.row.addWidget(self.sprite)
        self.drag_handle = QLabel("⠿")
        self.drag_handle.setObjectName("dragHandle")
        self.drag_handle.setFixedWidth(14)
        self.drag_handle.setCursor(Qt.CursorShape.SizeHorCursor)
        self.drag_handle.setToolTip("按住此处或文字区域拖动位置")
        self.row.addWidget(self.drag_handle)
        self.info_layout = QVBoxLayout()
        self.info_layout.setContentsMargins(0, 0, 0, 0)
        self.info_layout.setSpacing(0)
        self.status = QLabel()
        self.status.setObjectName("resources")
        self.activity = QLabel()
        self.activity.setObjectName("activity")
        for label in (self.status, self.activity):
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.info_layout.addWidget(label)
        self.row.addLayout(self.info_layout, 1)
        self.practice_button = ClickableLabel("运功")
        self.practice_button.setObjectName("actionLink")
        self.practice_button.clicked.connect(self.practice)
        self.row.addWidget(self.practice_button)
        self.detail_button = ClickableLabel("总览")
        self.detail_button.setObjectName("actionLink")
        self.detail_button.clicked.connect(self.show_panel)
        self.row.addWidget(self.detail_button)
        self.position_button = ClickableLabel("位置")
        self.position_button.setObjectName("actionLink")
        self.position_button.clicked.connect(self.show_position_dialog)
        self.row.addWidget(self.position_button)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_menu)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.refresh()
        self.show()

    def load_settings(self) -> dict:
        try:
            result = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
            if not isinstance(result, dict):
                result = {}
        except (OSError, ValueError, TypeError):
            result = {}
        try:
            ratio = float(result.get("position_ratio", 0.5))
            result["position_ratio"] = min(1.0, max(0.0, ratio)) if math.isfinite(ratio) else 0.5
        except (ValueError, TypeError):
            result["position_ratio"] = 0.5
        result["dock_mode"] = "above"
        return result

    def save_settings(self) -> None:
        self.settings.update(position_ratio=self.position_ratio, dock_mode=self.dock_mode)
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.settings_path)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 112))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        track = QRectF(8, self.height() - 4, self.width() - 16, 2)
        painter.fillRect(track, QColor("#365441"))
        ratio = min(1.0, max(0.0, self.engine.state.cultivation / self.engine.max_cultivation))
        painter.fillRect(QRectF(track.left(), track.top(), track.width() * ratio, track.height()), QColor("#e4b35c"))

    def fit_content(self) -> None:
        dock, bounds = taskbar_geometry()
        metrics = self.fontMetrics()
        links = (self.practice_button, self.detail_button, self.position_button)
        overhead = self.sprite.width() + self.drag_handle.width() + self.row.spacing() * 5 + sum(
            link.sizeHint().width() for link in links
        ) + self.row.contentsMargins().left() + self.row.contentsMargins().right()
        natural = max(metrics.horizontalAdvance(self.status.text()), metrics.horizontalAdvance(self.activity.text())) + 12
        maximum = dock.width() if dock.width() >= dock.height() else bounds.width()
        width = min(maximum, max(760, natural + overhead))
        available = max(1, width - overhead)
        for label in (self.status, self.activity):
            height = max(metrics.height(), label.heightForWidth(available))
            label.setFixedHeight(height)
        height = max(42, self.status.height() + self.activity.height() + 10)
        if self.size().width() != width or self.size().height() != height:
            self.setFixedSize(width, height)
            self.reposition()
        self.row.activate()

    def position_span(self) -> int:
        dock, bounds = taskbar_geometry()
        return max(0, (dock.width() if dock.width() >= dock.height() else bounds.width()) - self.width())

    def reposition(self) -> None:
        dock, bounds = taskbar_geometry()
        horizontal = dock.width() >= dock.height()
        span = self.position_span()
        x = (dock.left() if horizontal else bounds.left()) + round(span * self.position_ratio)
        if dock.center().y() > bounds.center().y():
            y = dock.top() - self.height() - 6
        else:
            y = dock.bottom() + 7
        y = max(bounds.top(), min(bounds.bottom() - self.height() + 1, y))
        self.move(x, y)
        self._last_dock = (dock, bounds)
        self.update()

    def set_position_ratio(self, ratio: float) -> None:
        self.position_ratio = max(0.0, min(1.0, ratio))
        self.reposition()
        self.save_settings()

    def show_position_dialog(self) -> None:
        dialog = PositionDialog(self)
        dialog.adjustSize()
        bounds = self.screen().availableGeometry()
        dialog.move(bounds.center() - QPoint(dialog.width() // 2, dialog.height() // 2))
        dialog.exec()

    def position_menu(self, menu: QMenu) -> None:
        submenu = menu.addMenu("修仙条位置")
        for label, ratio in (("靠左", 0.0), ("居中", 0.5), ("靠右", 1.0)):
            action = submenu.addAction(label)
            action.setCheckable(True)
            action.setChecked(abs(self.position_ratio - ratio) < 0.001)
            action.triggered.connect(lambda _checked=False, value=ratio: self.set_position_ratio(value))
        submenu.addSeparator()
        submenu.addAction("精确调整…", self.show_position_dialog)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_global = event.globalPosition().toPoint()
            self.drag_origin = self.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_start_global is not None and event.buttons() & Qt.MouseButton.LeftButton:
            dock, bounds = taskbar_geometry()
            left = dock.left() if dock.width() >= dock.height() else bounds.left()
            span = self.position_span()
            offset = self.drag_origin.x() + event.globalPosition().toPoint().x() - self.drag_start_global.x() - left
            self.position_ratio = max(0, min(span, offset)) / span if span else 0.0
            self.reposition()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.drag_start_global is not None:
            self.drag_start_global = None
            self.save_settings()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def practice(self) -> None:
        gain = self.engine.practice()
        self.engine._add_log(f"运功成功，吸收 {gain} 点灵气")
        self.engine.save()
        self.refresh()

    def tick(self) -> None:
        self.engine.tick()
        event = self.engine.finish_expedition()
        if event:
            tray = getattr(QApplication.instance(), "tray_icon", None)
            if tray:
                tray.showMessage("江湖奇遇", event, QSystemTrayIcon.MessageIcon.Information, 4000)
        self.engine.save()
        self.refresh()

    def refresh(self) -> None:
        state = self.engine.state
        percent = min(100.0, state.cultivation / self.engine.max_cultivation * 100)
        self.status.setText(
            f"{state.name} · {self.engine.realm_name} · {state.sect}   |   "
            f"修为 {int(state.cultivation):,}/{self.engine.max_cultivation:,} ({percent:.1f}%)   "
            f"灵气 {int(state.qi):,}   银两 {state.silver:,}   灵石 {state.spirit_stones:,}   "
            f"丹药 {state.elixir:,}   声望 {state.reputation:,}"
        )
        remain = max(0, math.ceil(state.active_expedition_until - time.time()))
        expedition = f"{state.active_expedition_name} {remain}秒" if state.active_expedition_until > 0 else "待命"
        self.activity.setText(
            f"功法 {state.technique_level}级 · 炼体 {state.body_level}级 · 洞府 {state.cave_level}级 · 兵器 {state.weapon_level}级   |   "
            f"挂机 灵气+{self.engine.idle_rate:.1f}/秒 修为+{self.engine.idle_rate * .72:.1f}/秒   "
            f"连击 {state.combo} (最高{state.best_combo})   运功 {state.manual_clicks:,}次   "
            f"探索 {expedition} (已完成{state.exploration_count}次)   突破 {state.breakthrough_count}次   "
            f"奇遇 {state.event_count}次   成就 {len(state.achievements)}项"
        )
        self.practice_button.setText(f"运功 +{self.engine.next_practice_gain}")
        self.practice_button.setToolTip("点击运功获得灵气和修为，连续点击可提高收益")
        widths = (self.fontMetrics().horizontalAdvance(self.status.text()),
                  self.fontMetrics().horizontalAdvance(self.activity.text()),
                  self.practice_button.sizeHint().width(), taskbar_geometry()[0].width())
        if widths != self._layout_widths:
            self._layout_widths = widths
            self.fit_content()
        if taskbar_geometry() != self._last_dock:
            self.reposition()
        if self.panel is not None and self.panel.isVisible():
            self.panel.refresh()
        tray = getattr(QApplication.instance(), "tray_icon", None)
        if tray:
            tray.setToolTip(f"任务栏修仙录 · {self.engine.realm_name} · 银两 {state.silver}")
        self.update()

    def show_panel(self) -> None:
        if self.panel is None:
            self.panel = self.panel_factory(self.engine, self)
            self.panel.changed.connect(self.refresh)
        self.panel.refresh()
        self.panel.adjustSize()
        bounds = self.screen().availableGeometry()
        x = max(bounds.left(), min(bounds.right() - self.panel.width() + 1, self.x() + self.width() - self.panel.width()))
        y = max(bounds.top(), min(bounds.bottom() - self.panel.height() + 1, self.y() - self.panel.height() - 10))
        self.panel.move(x, y)
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def start_explore(self) -> None:
        ok, message = self.engine.explore()
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()

    def show_menu(self, point: QPoint) -> None:
        menu = QMenu(self)
        menu.addAction("完整游戏总览", self.show_panel)
        menu.addAction("开始江湖探索", self.start_explore)
        self.position_menu(menu)
        menu.addSeparator()
        menu.addAction("退出游戏", QApplication.quit)
        menu.exec(self.mapToGlobal(point))
