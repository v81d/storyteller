from aqt import mw
from aqt.qt import QAction, QDialog, QLabel, QVBoxLayout
from aqt.utils import qconnect


def open_reader():
    dialog = QDialog(mw)
    dialog.setWindowTitle("Storyteller")
    dialog.resize(600, 400)

    layout = QVBoxLayout(dialog)

    title = QLabel("Welcome to Storyteller!")
    layout.addWidget(title)

    description = QLabel("Generate reading passages from your vocabulary.")
    layout.addWidget(description)

    dialog.exec()


def initialize_menu():
    action = QAction("Storyteller", mw)
    qconnect(action.triggered, open_reader)
    mw.form.menuTools.addAction(action)


initialize_menu()
