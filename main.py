from __future__ import annotations

import os
import sys
import math
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from game_engine import GameEngine, SECTS
from taskbar_ui import TaskbarBar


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
    changed = Signal()

    def __init__(self, engine: GameEngine, parent: QWidget | None = None):
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("任务栏修仙录")
        self.setWindowIcon(create_icon())
        self.setMinimumSize(590, 520)
        self.resize(720, 650)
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
            QTabWidget::pane { background: #111a1b; border: 1px solid #35514b; }
            QTabBar::tab { background: #1b332d; color: #d1decb; padding: 8px 14px; }
            QTabBar::tab:selected { background: #315944; color: #fff0bf; }
            QScrollArea, QScrollArea > QWidget > QWidget { background: #111a1b; border: 0; }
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
        self.resources.setWordWrap(True)
        root.addWidget(self.resources)

        tabs = QTabWidget()
        tabs.addTab(self.build_overview_tab(), "总览")
        tabs.addTab(self.build_practice_tab(), "修炼")
        tabs.addTab(self.build_growth_tab(), "养成")
        tabs.addTab(self.build_adventure_tab(), "江湖")
        tabs.addTab(self.build_log_tab(), "日志")
        root.addWidget(tabs, 1)

    def build_overview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        for attribute, title in (("identity_summary", "人物与门派"),
                                 ("cultivation_summary", "修炼与收益"),
                                 ("growth_summary", "养成等级"),
                                 ("record_summary", "江湖与历程")):
            group = QGroupBox(title)
            group_layout = QVBoxLayout(group)
            label = QLabel()
            label.setWordWrap(True)
            group_layout.addWidget(label)
            setattr(self, attribute, label)
            layout.addWidget(group)
        layout.addStretch()
        scroll.setWidget(body)
        return scroll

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
        self.combo_label.setWordWrap(True)
        self.combo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.combo_label)
        layout.addStretch()
        return page

    def build_growth_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.growth_label = QLabel()
        self.growth_label.setWordWrap(True)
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
        self.sect_label.setWordWrap(True)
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
        self.expedition_label.setWordWrap(True)
        layout.addWidget(self.expedition_label)
        self.explore_button = QPushButton("派出队伍探索江湖")
        self.explore_button.clicked.connect(self.explore)
        layout.addWidget(self.explore_button)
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
        self.engine._add_log(f"运功成功，吸收 {gain} 点灵气")
        self.refresh()
        self.changed.emit()

    def breakthrough(self) -> None:
        if self.engine.breakthrough():
            QMessageBox.information(self, "境界突破", self.engine.log[0])
        self.engine.save()
        self.refresh()
        self.changed.emit()

    def use_elixir(self) -> None:
        ok, message = self.engine.use_elixir()
        self.engine._add_log(message)
        self.engine.save()
        if not ok:
            QMessageBox.information(self, "丹药", message)
        self.refresh()
        self.changed.emit()

    def upgrade(self, key: str) -> None:
        ok, message = self.engine.upgrade(key)
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()
        self.changed.emit()

    def join_sect(self, sect: str) -> None:
        ok, message = self.engine.choose_sect(sect)
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()
        self.changed.emit()

    def explore(self) -> None:
        ok, message = self.engine.explore()
        self.engine._add_log(message)
        self.engine.save()
        self.refresh()
        self.changed.emit()

    def refresh(self) -> None:
        state = self.engine.state
        self.header.setText(f"{state.name}  ·  {self.engine.realm_name}")
        self.progress.setMaximum(self.engine.max_cultivation)
        self.progress.setValue(min(self.engine.max_cultivation, int(state.cultivation)))
        self.resources.setText(f"灵气 {int(state.qi)}    银两 {state.silver}    灵石 {state.spirit_stones}    丹药 {state.elixir}    声望 {state.reputation}")
        self.combo_label.setText(f"当前连击 {state.combo}    最高连击 {state.best_combo}    自动修炼 +{self.engine.idle_rate:.1f}/秒")
        self.growth_label.setText(f"功法 {state.technique_level}  ·  炼体 {state.body_level}  ·  洞府 {state.cave_level}  ·  兵器 {state.weapon_level}")
        self.sect_label.setText(f"当前门派  {state.sect}\n{SECTS.get(state.sect, {}).get('description', '尚未选择门派')}")
        remain = max(0, math.ceil(state.active_expedition_until - time.time()))
        expedition = f"{state.active_expedition_name}，剩余 {remain} 秒" if state.active_expedition_until > 0 else "当前没有进行中的探索"
        self.expedition_label.setText(f"探索次数 {state.exploration_count}\n{expedition}")
        self.explore_button.setEnabled(state.active_expedition_until <= 0)
        self.practice_button.setText(f"运功 +{self.engine.next_practice_gain} 灵气 · 点击吸收天地灵气")
        self.elixir_button.setText(f"服用丹药 · 剩余 {state.elixir} 枚")
        self.elixir_button.setEnabled(state.elixir > 0)
        self.identity_summary.setText(f"道号 {state.name}    境界 {self.engine.realm_name}\n门派 {state.sect}    门派等阶 {state.sect_rank}")
        self.cultivation_summary.setText(
            f"修为 {int(state.cultivation):,} / {self.engine.max_cultivation:,}    灵气 {int(state.qi):,}\n"
            f"挂机每秒获得 {self.engine.idle_rate:.1f} 灵气、{self.engine.idle_rate * .72:.1f} 修为\n"
            f"下次运功获得 {self.engine.next_practice_gain} 灵气    当前连击 {state.combo}    最高连击 {state.best_combo}\n"
            f"累计运功 {state.manual_clicks:,} 次    累计突破 {state.breakthrough_count} 次"
        )
        self.growth_summary.setText(
            f"功法 {state.technique_level} 级    炼体 {state.body_level} 级    洞府 {state.cave_level} 级    兵器 {state.weapon_level} 级\n"
            f"银两 {state.silver:,}    灵石 {state.spirit_stones:,}    丹药 {state.elixir:,}    声望 {state.reputation:,}"
        )
        self.record_summary.setText(
            f"{expedition}\n已完成探索 {state.exploration_count} 次    奇遇 {state.event_count} 次\n"
            f"成就 {len(state.achievements)} 项    {'、'.join(state.achievements) or '尚未获得成就'}"
        )
        for key, level, cost in (("technique", state.technique_level, state.technique_level * 110),
                                 ("body", state.body_level, state.body_level * 150),
                                 ("cave", state.cave_level, (state.cave_level + 1) * 240),
                                 ("weapon", state.weapon_level, (state.weapon_level + 1) * 180)):
            getattr(self, f"{key}_value").setText(f"{level} 级    下一级需要 {cost:,} 银两")
        for button in self.sect_buttons:
            button.setEnabled(state.sect == "未入门")
        self.quest_label.setText(
            f"今日目标\n连续运功 10 次    {min(10, state.best_combo)}/10\n"
            f"完成一次江湖探索    {min(1, state.exploration_count)}/1"
        )
        log_text = "\n".join(self.engine.log[:20])
        if self.log_view.toPlainText() != log_text:
            self.log_view.setPlainText(log_text)
        self.breakthrough_button.setEnabled(state.cultivation >= self.engine.max_cultivation)


class XiuxianApplication(QApplication):
    def __init__(self, args: list[str]):
        super().__init__(args)
        self.setApplicationName("任务栏修仙录")
        self.setApplicationVersion("0.1.4")
        self.setQuitOnLastWindowClosed(False)
        save_path = Path(os.environ.get("APPDATA", str(Path.home()))) / "TaskbarXiuxian" / "save.json"
        settings_path = save_path.with_name("settings.json")
        self.engine = GameEngine(save_path)
        self.bar = TaskbarBar(self.engine, settings_path, GamePanel, create_icon())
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
