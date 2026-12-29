"""Check that full game information remains readable as values and screen size change."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication

from game_engine import GameEngine
from main import GamePanel, create_icon
from taskbar_ui import PositionDialog, TaskbarBar


app = QApplication([])
app.setQuitOnLastWindowClosed(False)
reports = []
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    for width, height in ((2560, 1440), (1920, 1080), (1366, 768), (1024, 768)):
        for large in (False, True):
            engine = GameEngine(root / f"save-{width}-{large}.json")
            if large:
                state = engine.state
                state.realm = 8
                state.cultivation = 519999
                state.qi = 9876543210
                state.silver = 123456789
                state.spirit_stones = 123456
                state.elixir = 12345
                state.reputation = 1234567
                state.sect = "天机阁"
                state.manual_clicks = 1234567
                state.combo = state.best_combo = 2000
                state.active_expedition_name = "青竹林寻药"
                state.active_expedition_until = 9999999999
            dock = QRect(0, height - 48, width, 48)
            bounds = QRect(0, 0, width, height)
            with patch("taskbar_ui.taskbar_geometry", return_value=(dock, bounds)):
                bar = TaskbarBar(engine, root / f"settings-{width}-{large}.json", GamePanel, create_icon())
                bar.timer.stop()
                app.processEvents()
                bar.refresh()
                app.processEvents()
                for label in (bar.status, bar.activity):
                    expected = label.fontMetrics().boundingRect(
                        QRect(0, 0, label.width(), 100000), Qt.TextFlag.TextWordWrap, label.text()
                    ).height()
                    assert label.height() >= expected, (width, large, label.objectName(), label.size(), expected)
                    assert bar.rect().contains(label.geometry().translated(0, 0)), (width, label.geometry())
                for button in (bar.practice_button, bar.detail_button, bar.position_button):
                    assert bar.rect().contains(button.geometry()), (width, button.text(), button.geometry())
                    assert button.width() >= button.sizeHint().width(), (width, button.text())
                bar.set_position_ratio(0)
                assert bar.x() == dock.left()
                bar.set_position_ratio(1)
                assert bar.x() + bar.width() == dock.left() + dock.width()
                bar.set_position_ratio(.42)
                original = bar.settings_path.read_bytes()
                dialog = PositionDialog(bar)
                dialog.slider.setValue(0)
                assert bar.x() == 0
                dialog.slider.setValue(1000)
                assert bar.x() + bar.width() == width
                dialog.reject()
                assert bar.position_ratio == .42
                assert bar.settings_path.read_bytes() == original
                panel = GamePanel(engine, bar)
                panel.refresh()
                assert str(engine.state.silver) in panel.resources.text()
                assert str(engine.state.technique_level) in panel.technique_value.text()
                assert "修为" in panel.cultivation_summary.text()
                reports.append(dict(screen=width, large=large, widget=[bar.width(), bar.height()], no_clipping=True))
                panel.close()
                dialog.deleteLater()
                bar.close()
                bar.deleteLater()
                app.processEvents()
    engine = GameEngine(root / "click-check.json")
    with patch("game_engine.time.time", return_value=10000):
        expected = engine.next_practice_gain
        assert engine.practice() == expected
    with patch("game_engine.time.time", return_value=10000.5):
        expected = engine.next_practice_gain
        assert engine.practice() == expected and engine.state.combo == 2
    with patch("game_engine.time.time", return_value=10002):
        engine.save()
        expected = engine.next_practice_gain
        assert engine.practice() == expected and engine.state.combo == 1
print(json.dumps(dict(layouts=reports, position_preview=True, click_display=True), ensure_ascii=False, indent=2))
