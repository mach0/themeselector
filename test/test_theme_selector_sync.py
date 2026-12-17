"""Regression tests for keeping the theme selector in sync with QGIS."""

import os
import sys
import unittest
from unittest.mock import patch

from qgis.testing import start_app

QGIS_APP = start_app()

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

from qgis.core import QgsMapThemeCollection, QgsProject
from qgis.PyQt.QtCore import QObject, pyqtSignal

from themeselector import selector as selector_module
from themeselector import selector_dockwidget as dockwidget_module


class ProjectProvider:
    project = None

    @classmethod
    def instance(cls):
        return cls.project


class TestCanvas(QObject):
    layersChanged = pyqtSignal()


class TestInterface:
    def __init__(self):
        self.canvas = TestCanvas()

    def mapCanvas(self):
        return self.canvas


class ThemeSelectorSyncTest(unittest.TestCase):
    def setUp(self):
        self.project = QgsProject()
        ProjectProvider.project = self.project
        self.patches = [
            patch.object(selector_module, 'QgsProject', ProjectProvider),
            patch.object(dockwidget_module, 'QgsProject', ProjectProvider),
        ]
        for patcher in self.patches:
            patcher.start()

        self.collection = self.project.mapThemeCollection()
        self.collection.insert('Existing theme', QgsMapThemeCollection.MapThemeRecord())

        self.selector = selector_module.Selector.__new__(selector_module.Selector)
        self.selector.dockwidget = dockwidget_module.SelectorDockWidget()
        self.selector.iface = TestInterface()
        self.applied_themes = []
        self.selector.apply_selected_theme = lambda: self.applied_themes.append(
            self.selector.dockwidget.PresetComboBox.currentText()
        )
        self.selector.populate()
        self.selector.connect_signals()

    def tearDown(self):
        self.selector.dockwidget.close()
        for patcher in reversed(self.patches):
            patcher.stop()
        ProjectProvider.project = None

    def test_collection_changes_refresh_without_applying_a_theme(self):
        combo = self.selector.dockwidget.PresetComboBox
        self.assertEqual('Existing theme', combo.currentText())

        self.collection.insert('Added theme', QgsMapThemeCollection.MapThemeRecord())
        self.assertCountEqual(['Existing theme', 'Added theme'], [
            combo.itemText(index) for index in range(combo.count())
        ])
        self.assertEqual('Existing theme', combo.currentText())
        self.assertEqual([], self.applied_themes)

        self.collection.renameMapTheme('Added theme', 'Renamed theme')
        self.assertCountEqual(['Existing theme', 'Renamed theme'], [
            combo.itemText(index) for index in range(combo.count())
        ])
        self.assertEqual('Existing theme', combo.currentText())
        self.assertEqual([], self.applied_themes)

        self.collection.removeMapTheme('Renamed theme')
        self.assertEqual(['Existing theme'], [
            combo.itemText(index) for index in range(combo.count())
        ])
        self.assertEqual('Existing theme', combo.currentText())
        self.assertEqual([], self.applied_themes)

        self.collection.insert('Selectable theme', QgsMapThemeCollection.MapThemeRecord())
        self.assertEqual([], self.applied_themes)
        combo.setCurrentIndex(combo.findText('Selectable theme'))
        self.assertEqual(['Selectable theme'], self.applied_themes)


if __name__ == '__main__':
    unittest.main()
