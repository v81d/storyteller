from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    Qt,
    QWidget,
)

from ..core.deck_reader import VocabularySortMode


class ExtraOptionsDialog(QDialog):
    def __init__(
        self, parent: QWidget | None = None, settings: dict[str, object] | None = None
    ):
        super().__init__(parent, Qt.WindowType.Dialog)
        self.setWindowTitle("Storyteller - Extras")
        self.setMinimumWidth(320)

        self.settings = settings or {}

        main_layout = QFormLayout(self)
        main_layout.setSpacing(10)

        self.temperature_spin = QDoubleSpinBox()
        self.temperature_spin.setRange(0, 2)
        self.temperature_spin.setDecimals(2)
        self.temperature_spin.setSingleStep(0.1)

        use_provider_default = self.settings.get("temperature") is None

        temperature_value = self._get_float_setting("temperature", None, 0, 2)
        self.temperature_spin.setValue(
            temperature_value if temperature_value is not None else 1
        )

        self.temperature_spin.setEnabled(not use_provider_default)

        self.temperature_default_checkbox = QCheckBox("Use provider default")
        self.temperature_default_checkbox.setChecked(use_provider_default)
        self.temperature_default_checkbox.toggled.connect(
            lambda checked: self.temperature_spin.setEnabled(not checked)
        )

        main_layout.addRow("Temperature:", self.temperature_spin)
        main_layout.addRow(None, self.temperature_default_checkbox)

        self.request_timeout_spin = QSpinBox()
        self.request_timeout_spin.setRange(5, 300)
        self.request_timeout_spin.setSuffix(" seconds")
        self.request_timeout_spin.setValue(
            self._get_integer_setting("request_timeout_seconds", 90, 5, 300)
        )
        main_layout.addRow("Request Timeout:", self.request_timeout_spin)

        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(512, 32768)
        self.max_tokens_spin.setSingleStep(512)
        self.max_tokens_spin.setSuffix(" tokens")
        self.max_tokens_spin.setValue(
            self._get_integer_setting("max_output_tokens", 16384, 512, 32768)
        )
        main_layout.addRow("Maximum Output Tokens:", self.max_tokens_spin)

        self.familiar_words_spin = QSpinBox()
        self.familiar_words_spin.setRange(0, 200)
        self.familiar_words_spin.setSuffix(" words")
        self.familiar_words_spin.setValue(
            self._get_integer_setting("max_familiar_words", 80, 0, 200)
        )
        main_layout.addRow("Maximum Familiar Words:", self.familiar_words_spin)

        self.learning_words_spin = QSpinBox()
        self.learning_words_spin.setRange(0, 200)
        self.learning_words_spin.setSuffix(" words")
        self.learning_words_spin.setValue(
            self._get_integer_setting("max_learning_words", 80, 0, 200)
        )
        main_layout.addRow("Maximum Learning Words:", self.learning_words_spin)

        self.vocabulary_sort_mode_combo = QComboBox()
        self.vocabulary_sort_mode_combo.addItems(
            [
                VocabularySortMode.RANDOM,
                VocabularySortMode.RECENCY_DESCENDING,
                VocabularySortMode.RECENCY_ASCENDING,
                VocabularySortMode.FAMILIARITY_DESCENDING,
                VocabularySortMode.FAMILIARITY_ASCENDING,
                VocabularySortMode.LENGTH_DESCENDING,
                VocabularySortMode.LENGTH_ASCENDING,
            ]
        )

        configured_vocabulary_sort_mode = str(
            self.settings.get("vocabulary_sort_mode", "")
        ).strip()
        if configured_vocabulary_sort_mode:
            vocabulary_sort_mode_index = self.vocabulary_sort_mode_combo.findText(
                configured_vocabulary_sort_mode
            )
            if vocabulary_sort_mode_index >= 0:
                self.vocabulary_sort_mode_combo.setCurrentIndex(
                    vocabulary_sort_mode_index
                )

        main_layout.addRow("Vocabulary Sort Mode:", self.vocabulary_sort_mode_combo)

        control_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        control_buttons.accepted.connect(self.accept)
        control_buttons.rejected.connect(self.reject)
        main_layout.addRow(control_buttons)

    def _get_float_setting(
        self,
        setting_name: str,
        default_value: float | None,
        minimum_value: float,
        maximum_value: float,
    ) -> float | None:
        configured_value = self.settings.get(setting_name, default_value)

        if isinstance(configured_value, bool):
            setting_value = default_value
        elif isinstance(configured_value, (int, float)):
            setting_value = configured_value
        elif isinstance(configured_value, str):
            try:
                setting_value = float(configured_value)
            except ValueError:
                setting_value = default_value
        else:
            setting_value = default_value

        if setting_value is None:
            return None

        return max(minimum_value, min(setting_value, maximum_value))

    def _get_integer_setting(
        self,
        setting_name: str,
        default_value: int,
        minimum_value: int,
        maximum_value: int,
    ) -> int:
        configured_value = self.settings.get(setting_name, default_value)

        if isinstance(configured_value, bool):
            setting_value = default_value
        elif isinstance(configured_value, int):
            setting_value = configured_value
        elif isinstance(configured_value, str):
            try:
                setting_value = int(configured_value)
            except ValueError:
                setting_value = default_value
        else:
            setting_value = default_value

        return max(minimum_value, min(setting_value, maximum_value))

    def accept(self):
        self.settings.update(
            {
                "temperature": (
                    None
                    if self.temperature_default_checkbox.isChecked()
                    else self.temperature_spin.value()
                ),
                "request_timeout_seconds": self.request_timeout_spin.value(),
                "max_output_tokens": self.max_tokens_spin.value(),
                "max_familiar_words": self.familiar_words_spin.value(),
                "max_learning_words": self.learning_words_spin.value(),
                "vocabulary_sort_mode": self.vocabulary_sort_mode_combo.currentText(),
            }
        )
        super().accept()
