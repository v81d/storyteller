from collections.abc import Sequence
from urllib.parse import urlencode

from aqt import QHBoxLayout, QPushButton
from aqt.qt import (
    QAbstractItemView,
    QDialog,
    QHeaderView,
    QLabel,
    Qt,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class DictionaryPopup(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setObjectName("storytellerDictionaryPopup")
        self.setWindowTitle("Dictionary")
        self.setMinimumSize(320, 180)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.popup_layout = QVBoxLayout(self)
        self.popup_layout.setContentsMargins(12, 10, 12, 12)
        self.popup_layout.setSpacing(6)

        self.header_layout = QHBoxLayout()
        self.header_layout.setSpacing(6)

        self.heading_label = QLabel("Dictionary", self)
        self.heading_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.header_layout.addWidget(self.heading_label)

        self.header_layout.addStretch()

        self.close_button = QPushButton("×", self)
        self.close_button.setFixedSize(24, 24)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_button.setStyleSheet("""
            QPushButton {
                padding-left: 0px;
                padding-right: 0px;
            }
        """)
        self.close_button.clicked.connect(self.close)
        self.header_layout.addWidget(self.close_button)

        self.popup_layout.addLayout(self.header_layout)

        self.description_label = QLabel()
        self.description_label.setWordWrap(True)
        self.description_label.setTextFormat(Qt.TextFormat.RichText)
        self.description_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.description_label.setOpenExternalLinks(True)
        self.popup_layout.addWidget(self.description_label)

        self.entries_table = QTableWidget(0, 3, self)
        self.entries_table.setHorizontalHeaderLabels(
            ["Word", "Deck Field", "Definition"]
        )
        self.entries_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.entries_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.entries_table.setAlternatingRowColors(True)
        self.entries_table.setWordWrap(True)
        self.entries_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.entries_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.entries_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        vertical_header = self.entries_table.verticalHeader()
        assert vertical_header is not None
        vertical_header.setVisible(False)

        table_header = self.entries_table.horizontalHeader()
        assert table_header is not None
        table_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        table_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.popup_layout.addWidget(self.entries_table, 1)

    def get_content_height(self) -> int:
        """
        Calculate the height to display the dictionary entries without scrolling.

        Returns:
            int: The popup height required by the current dictionary entries.
        """

        margins = self.popup_layout.contentsMargins()
        description_width = max(0, self.width() - margins.left() - margins.right())
        description_height = self.description_label.heightForWidth(description_width)
        if description_height < 0:
            description_height = self.description_label.sizeHint().height()

        table_header = self.entries_table.horizontalHeader()
        assert table_header is not None
        table_height = table_header.height()
        table_height += sum(
            self.entries_table.rowHeight(row_index)
            for row_index in range(self.entries_table.rowCount())
        )
        table_height += self.entries_table.frameWidth() * 2

        return (
            margins.top()
            + margins.bottom()
            + self.close_button.sizeHint().height()
            + description_height
            + table_height
            + max(self.popup_layout.spacing(), 0) * 2
        )

    def set_entries(
        self,
        dictionary_entries: Sequence[tuple[str, list[dict[str, str]]]],
        search_text: str = "",
    ):
        """
        Fill the popup with entries for the recognized selected words.

        Args:
            dictionary_entries (Sequence[tuple[str, list[dict[str, str]]]]): The selected words and their matching note fields.
        """

        # TODO: the popup is really buggy - not all entries show for some reason

        # update search link
        search_terms = search_text.strip() or " ".join(
            vocabulary_word for vocabulary_word, _ in dictionary_entries
        )

        search_url = "https://wiktionary.org/w/index.php?" + urlencode(
            {"search": search_terms}
        )
        self.description_label.setText(
            f'Search this selection on <a href="{search_url}">Wiktionary</a>.'
        )

        self.entries_table.clearContents()
        self.entries_table.setRowCount(0)

        if not dictionary_entries:
            self.entries_table.setRowCount(1)

            empty_message = QTableWidgetItem("No matching entries found in this deck.")
            empty_message.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.entries_table.setItem(0, 0, empty_message)
            self.entries_table.setSpan(0, 0, 1, 3)
            self.entries_table.resizeRowsToContents()

            return

        for vocabulary_word, note_entries in dictionary_entries:
            word_rows = [
                (field_name, field_value)
                for note_entry in note_entries
                for field_name, field_value in note_entry.items()
            ]
            if not word_rows:
                continue

            first_row = self.entries_table.rowCount()
            self.entries_table.setRowCount(first_row + len(word_rows))
            self.entries_table.setItem(first_row, 0, QTableWidgetItem(vocabulary_word))

            for row_offset, (field_name, field_value) in enumerate(word_rows):
                row_index = first_row + row_offset
                self.entries_table.setItem(row_index, 1, QTableWidgetItem(field_name))
                self.entries_table.setItem(row_index, 2, QTableWidgetItem(field_value))

            if len(word_rows) > 1:
                self.entries_table.setSpan(first_row, 0, len(word_rows), 1)

        self.entries_table.resizeRowsToContents()
        vertical_scroll_bar = self.entries_table.verticalScrollBar()
        horizontal_scroll_bar = self.entries_table.horizontalScrollBar()
        assert vertical_scroll_bar is not None
        assert horizontal_scroll_bar is not None
        vertical_scroll_bar.setValue(0)
        horizontal_scroll_bar.setValue(0)
