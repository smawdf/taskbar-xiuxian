from __future__ import annotations

import ctypes
import json
import os
import sys
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSlider,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from game_engine import GameEngine, SECTS


if sys.platform != "win32":
    raise SystemExit("《任务栏修仙录》当前只支持 Windows")


def create_icon() -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#d6a84f"))
    painter.setPen(QColor("#f9e4a7"))
    painter.drawEllipse(3, 3, 26, 26)
    painter.setBrush(QColor("#193d38"))
    painter.drawEllipse(9, 9, 14, 14)
    painter.end()
    return QIcon(pixmap)


class GamePanel(QDialog):
    def __init__(self, engine: GameEngine, parent: QWidget | None = None):
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("任务栏修仙录")
        self.setWindowIcon(create_icon())
        self.setMinimumSize(530, 520)
        self.setModal(False)
        self.setStyleSheet(
            """
            QDialog { background: #111a1b; color: #eee8d5; }
            QLabel { color: #eee8d5; }
            QGroupBox { border: 1px solid #35514b; border-radius: 8px; margin-top: 10px; padding: 14px 8px 8px; color: #d6a84f; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
            QPushButton { background: #234b43; color: #f6e7bd; border: 1px solid #43766a; border-radius: 6px; padding: 7px 12px; }
            QPushButton:hover { background: #356c5d; }
            QPushButton:pressed { background: #17352f; }
            QProgressBar { border: 1px solid #35514b; border-radius: 5px; background: #0b1112; text-align: center; color: #eee8d5; }
            QProgressBar::chunk { background: #d6a84f; border-radius: 4px; }
            QTextEdit { background: #0b1112; color: #c9d4c6; border: 1px solid #35514b; }
            """
        )
        self.build_ui()
        self.refresh()

    def build_ui(self) -> None:
        root = QVBoxLayout(self)
        self.header = QLabel()
        self.header.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        root.addWidget(self.header)

        self.progress = QProgressBar()
        root.addWidget(self.progress)
        self.resources = QLabel()
        root.addWidget(self.resources)

        tabs = QTabWidget()
        tabs.addTab(self.build_practice_tab(), "修炼")
        tabs.addTab(self.build_growth_tab(), "养成")
        tabs.addTab(self.build_adventure_tab(), "江湖")
        tabs.addTab(self.build_log_tab(), "日志")
        root.addWidget(tabs, 1)

    def build_practice_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.practice_button = QPushButton("运功  ·  点击吸收天地灵气")
        self.practice_button.setMinimumHeight(54)
        self.practice_button.clicked.connect(self.practice)
        layout.addWidget(self.practice_button)
        self.breakthrough_button = QPushButton("突破境界")
        self.breakthrough_button.clicked.connect(self.breakthrough)
        layout.addWidget(self.breakthrough_button)
        self.elixir_button = QPushButton("服用丹药")
        self.elixir_button.clicked.connect(self.use_elixir)
        layout.addWidget(self.elixir_button)
        self.combo_label = QLabel()
        self.combo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.combo_label)
        layout.addStretch()
        return page

    def build_growth_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.growth_label = QLabel()
        layout.addWidget(self.growth_label)
        group = QGroupBox("消耗银两强化")
        grid = QGridLayout(group)
        for row, (key, label) in enumerate((("technique", "功法"), ("body", "炼体"), ("cave", "洞府"), ("weapon", "兵器"))):
            button = QPushButton(f"提升{label}")
            button.clicked.connect(lambda _checked=False, current=key: self.upgrade(current))
            grid.addWidget(button, row, 0)
            value = QLabel()
            setattr(self, f"{key}_value", value)
            grid.addWidget(value, row, 1)
        layout.addWidget(group)
        sect_group = QGroupBox("门派路线")
        sect_layout = QVBoxLayout(sect_group)
        self.sect_label = QLabel()
        sect_layout.addWidget(self.sect_label)
        self.sect_buttons: list[QPushButton] = []
        for sect, data in SECTS.items():
            button = QPushButton(f"加入{sect} · {data['description']}")
            button.clicked.connect(lambda _checked=False, current=sect: self.join_sect(current))
            sect_layout.addWidget(button)
            self.sect_buttons.append(button)
        layout.addWidget(sect_group)
        layout.addStretch()
        return page

    def build_adventure_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.expedition_label = QLabel()
        layout.addWidget(self.expedition_label)
        explore = QPushButton("派出队伍探索江湖")
        explore.clicked.connect(self.explore)
        layout.addWidget(explore)
        self.quest_label = QLabel("今日目标\n连续运功 10 次\n完成一次江湖探索")
        self.quest_label.setStyleSheet("color: #b8c6af; padding: 12px;")
        layout.addWidget(self.quest_label)
        layout.addStretch()
        return page

    def build_log_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        layout.addWidget(self.log_view)
        return page

    def practice(self) -> None:
        gain = self.engine.practice()
        self.engine.save()
        self.engine.log.insert(0, f"运功成功，吸收 {gain} 点灵气")
        self.refresh()

    def breakthrough(self) -> None:
        if self.engine.breakthrough():
            QMessageBox.information(self, "境界突破", self.engine.log[0])
        self.engine.save()
        self.refresh()

    def use_elixir(self) -> None:
        ok, message = self.engine.use_elixir()
        self.engine._add_log(message)
        self.engine.save()
        if not ok:
            QMessageBox.information(self, "丹药", message)
        self.refresh()

    def upgrade(self, key: str) -> None:
        ok, message = self.engine.upgrade(key)
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()

    def join_sect(self, sect: str) -> None:
        ok, message = self.engine.choose_sect(sect)
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()

    def explore(self) -> None:
        ok, message = self.engine.explore()
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()

    def refresh(self) -> None:
        state = self.engine.state
        self.header.setText(f"{state.name}  ·  {self.engine.realm_name}")
        self.progress.setMaximum(self.engine.max_cultivation)
        self.progress.setValue(min(self.engine.max_cultivation, int(state.cultivation)))
        self.resources.setText(f"灵气 {int(state.qi)}    银两 {state.silver}    灵石 {state.spirit_stones}    丹药 {state.elixir}    声望 {state.reputation}")
        self.combo_label.setText(f"当前连击 {state.combo}    最高连击 {state.best_combo}    自动修炼 +{self.engine.idle_rate:.1f}/秒")
        self.growth_label.setText(f"功法 {state.technique_level}  ·  炼体 {state.body_level}  ·  洞府 {state.cave_level}  ·  兵器 {state.weapon_level}")
        self.sect_label.setText(f"当前门派  {state.sect}\n{SECTS.get(state.sect, {}).get('description', '尚未选择门派')}")
        self.expedition_label.setText(f"探索次数 {state.exploration_count}\n{state.active_expedition_name or '当前没有进行中的探索'}")
        self.log_view.setPlainText("\n".join(self.engine.log[:20]))
        self.breakthrough_button.setEnabled(state.cultivation >= self.engine.max_cultivation)


class PositionDialog(QDialog):
    def __init__(self, ratio: float, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("任务栏位置")
        self.setMinimumWidth(360)
        self.setStyleSheet(
            """
            QDialog { background: #111a1b; color: #eee8d5; }
            QLabel { color: #eee8d5; }
            QSlider::groove:horizontal { height: 6px; background: #35514b; border-radius: 3px; }
            QSlider::handle:horizontal { width: 16px; margin: -5px 0; background: #d6a84f; border-radius: 8px; }
            QDialogButtonBox QPushButton { background: #234b43; color: #f6e7bd; border: 1px solid #43766a; border-radius: 6px; padding: 6px 14px; }
            """
        )
        layout = QVBoxLayout(self)
        description = QLabel("拖动滑块选择横向位置，也可以直接拖动任务栏上的修仙条。")
        description.setWordWrap(True)
        layout.addWidget(description)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(round(max(0.0, min(1.0, ratio)) * 100))
        layout.addWidget(self.slider)

        labels = QHBoxLayout()
        labels.addWidget(QLabel("左侧"))
        labels.addStretch()
        self.value_label = QLabel()
        labels.addWidget(self.value_label)
        labels.addStretch()
        labels.addWidget(QLabel("右侧"))
        layout.addLayout(labels)
        self.slider.valueChanged.connect(lambda value: self.value_label.setText(f"{value}%"))
        self.value_label.setText(f"{self.slider.value()}%")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def ratio(self) -> float:
        return self.slider.value() / 100.0


class TaskbarBar(QWidget):
    def __init__(self, engine: GameEngine, settings_path: Path):
        super().__init__()
        self.engine = engine
        self.settings_path = settings_path
        self.position_ratio = self.load_position_ratio()
        self.drag_start_global: QPoint | None = None
        self.drag_origin = 0
        self.panel: GamePanel | None = None
        self.setWindowTitle("任务栏修仙录")
        self.setWindowIcon(create_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(420, 38)
        self.setStyleSheet("QWidget#bar { background: #102321; border: 1px solid #6f8c5b; border-radius: 7px; } QLabel { color: #f4e6bd; } QPushButton { background: #d6a84f; color: #152321; border: 0; border-radius: 5px; padding: 4px 10px; font-weight: bold; } QPushButton:hover { background: #f0c96c; }")
        self.setObjectName("bar")
        row = QHBoxLayout(self)
        row.setContentsMargins(9, 3, 5, 3)
        self.status = QLabel()
        self.status.setFont(QFont("Microsoft YaHei", 9))
        row.addWidget(self.status, 1)
        self.practice_button = QPushButton("运功")
        self.practice_button.clicked.connect(self.practice)
        row.addWidget(self.practice_button)
        self.detail_button = QPushButton("详情")
        self.detail_button.clicked.connect(self.show_panel)
        row.addWidget(self.detail_button)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_menu)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.reposition()
        self.show()

    def load_position_ratio(self) -> float:
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
            return max(0.0, min(1.0, float(data.get("position_ratio", 0.5))))
        except (OSError, ValueError, TypeError):
            return 0.5

    def save_position_ratio(self) -> None:
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(
            json.dumps({"position_ratio": round(self.position_ratio, 4)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def taskbar_rect(self) -> wintypes.RECT | None:
        user32 = ctypes.windll.user32
        taskbar = user32.FindWindowW("Shell_TrayWnd", None)
        rect = wintypes.RECT()
        if taskbar and user32.GetWindowRect(taskbar, ctypes.byref(rect)):
            return rect
        return None

    def reposition(self) -> None:
        rect = self.taskbar_rect()
        if not rect:
            return
        margin = 8
        taskbar_width, taskbar_height = rect.right - rect.left, rect.bottom - rect.top
        if taskbar_width >= taskbar_height:
            available = max(0, taskbar_width - self.width() - margin * 2)
            x = rect.left + margin + round(available * self.position_ratio)
            y = rect.top + max(0, (taskbar_height - self.height()) // 2)
        else:
            available = max(0, taskbar_height - self.height() - margin * 2)
            x = rect.left + max(0, (taskbar_width - self.width()) // 2)
            y = rect.top + margin + round(available * self.position_ratio)
        self.move(x, y)

    def set_position_ratio(self, ratio: float) -> None:
        self.position_ratio = max(0.0, min(1.0, ratio))
        self.save_position_ratio()
        self.reposition()

    def show_position_dialog(self) -> None:
        dialog = PositionDialog(self.position_ratio, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_position_ratio(dialog.ratio)

    def position_menu(self, menu: QMenu) -> None:
        submenu = menu.addMenu("任务栏位置")
        for label, ratio in (("靠左", 0.0), ("居中", 0.5), ("靠右", 1.0)):
            action = submenu.addAction(label)
            action.setCheckable(True)
            action.setChecked(abs(self.position_ratio - ratio) < 0.01)
            action.triggered.connect(lambda _checked=False, value=ratio: self.set_position_ratio(value))
        submenu.addSeparator()
        submenu.addAction("精确调整...", self.show_position_dialog)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_global = event.globalPosition().toPoint()
            rect = self.taskbar_rect()
            if rect:
                horizontal = rect.right - rect.left >= rect.bottom - rect.top
                self.drag_origin = self.x() if horizontal else self.y()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_start_global is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            return
        rect = self.taskbar_rect()
        if not rect:
            return
        current = event.globalPosition().toPoint()
        horizontal = rect.right - rect.left >= rect.bottom - rect.top
        delta = current.x() - self.drag_start_global.x() if horizontal else current.y() - self.drag_start_global.y()
        margin = 8
        if horizontal:
            available = max(0, rect.right - rect.left - self.width() - margin * 2)
            new_position = max(rect.left + margin, min(rect.right - self.width() - margin, self.drag_origin + delta))
            self.position_ratio = 0.0 if available == 0 else (new_position - rect.left - margin) / available
            self.move(new_position, self.y())
        else:
            available = max(0, rect.bottom - rect.top - self.height() - margin * 2)
            new_position = max(rect.top + margin, min(rect.bottom - self.height() - margin, self.drag_origin + delta))
            self.position_ratio = 0.0 if available == 0 else (new_position - rect.top - margin) / available
            self.move(self.x(), new_position)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.drag_start_global is not None:
            self.save_position_ratio()
        self.drag_start_global = None
        super().mouseReleaseEvent(event)

    def practice(self) -> None:
        gain = self.engine.practice()
        self.engine.save()
        self.engine._add_log(f"运功成功，吸收 {gain} 点灵气")
        self.refresh()

    def tick(self) -> None:
        self.engine.tick()
        event = self.engine.finish_expedition()
        if event:
            self.show_message("江湖奇遇", event)
        self.engine.save()
        self.refresh()

    def refresh(self) -> None:
        self.status.setText(f"{self.engine.realm_name}  ·  修为 {int(self.engine.state.cultivation)}/{self.engine.max_cultivation}  ·  灵气 {int(self.engine.state.qi)}")
        self.practice_button.setText(f"运功 +{self.engine.click_power}")
        self.practice_button.setEnabled(True)

    def show_panel(self) -> None:
        if self.panel is None:
            self.panel = GamePanel(self.engine, self)
        self.panel.refresh()
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def show_menu(self, position: QPoint) -> None:
        menu = QMenu(self)
        self.position_menu(menu)
        menu.addAction("重新定位到任务栏", self.reposition)
        menu.addAction("打开修炼面板", self.show_panel)
        menu.addAction("开始探索", self.start_explore)
        menu.addSeparator()
        menu.addAction("退出游戏", QApplication.quit)
        menu.exec(self.mapToGlobal(position))

    def start_explore(self) -> None:
        if self.panel is None:
            self.panel = GamePanel(self.engine, self)
        self.panel.explore()

    def show_message(self, title: str, message: str) -> None:
        tray = QApplication.instance().tray_icon
        if tray:
            tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 4000)


class XiuxianApplication(QApplication):
    def __init__(self, args: list[str]):
        super().__init__(args)
        self.setApplicationName("任务栏修仙录")
        self.setQuitOnLastWindowClosed(False)
        save_path = Path(os.environ.get("APPDATA", str(Path.home()))) / "TaskbarXiuxian" / "save.json"
        settings_path = save_path.with_name("settings.json")
        self.engine = GameEngine(save_path)
        self.bar = TaskbarBar(self.engine, settings_path)
        self.tray_icon = QSystemTrayIcon(create_icon(), self)
        tray_menu = QMenu()
        self.bar.position_menu(tray_menu)
        tray_menu.addAction("打开修炼面板", self.bar.show_panel)
        tray_menu.addAction("重新定位任务栏", self.bar.reposition)
        tray_menu.addSeparator()
        tray_menu.addAction("退出", self.quit)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.setToolTip("任务栏修仙录 · " + self.engine.realm_name)
        self.tray_icon.activated.connect(lambda reason: self.bar.show_panel() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray_icon.show()


if __name__ == "__main__":
    app = XiuxianApplication(sys.argv)
    sys.exit(app.exec())
