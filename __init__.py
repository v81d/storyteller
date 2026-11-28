from aqt import mw
from aqt.qt import QAction
from aqt.utils import qconnect

from .ui.main_window import StorytellerWindow


def open_reader():
    addon_config = mw.addonManager.getConfig(__name__) or {}
    StorytellerWindow(mw, addon_config).exec()


def initialize_menu():
    action = QAction("Storyteller", mw)
    qconnect(action.triggered, open_reader)
    mw.form.menuTools.addAction(action)


initialize_menu()
