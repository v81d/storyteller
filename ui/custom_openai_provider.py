from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    Qt,
    QWidget,
)


class CustomOpenAiProviderDialog(QDialog):
    def __init__(
        self, parent: QWidget | None = None, settings: dict[str, object] | None = None
    ):
        super().__init__(parent, Qt.WindowType.Dialog)
        self.setWindowTitle("Storyteller - Configure Custom Provider")
        self.setMinimumWidth(640)

        self.settings = settings or {}

        main_layout = QFormLayout(self)
        main_layout.setSpacing(10)

        self.api_base_url_input = QLineEdit()
        self.api_base_url_input.setPlaceholderText("The OpenAI-compatible API base URL")

        configured_api_base_url = str(
            self.settings.get("custom_openai_api_base_url", "")
        ).strip()
        self.api_base_url_input.setText(configured_api_base_url)

        main_layout.addRow("API Base URL:", self.api_base_url_input)

        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText(
            "The API authentication key (if necessary)"
        )

        configured_api_key = str(self.settings.get("custom_openai_api_key", "")).strip()
        self.api_key_input.setText(configured_api_key)

        main_layout.addRow("API Key:", self.api_key_input)

        main_layout.addWidget(
            QLabel(
                "API keys are stored as plaintext in the configuration file. Please keep your configuration private."
            )
        )

        control_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        control_buttons.accepted.connect(self.accept)
        control_buttons.rejected.connect(self.reject)
        main_layout.addWidget(control_buttons)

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
                "custom_openai_api_base_url": self.api_base_url_input.text(),
                "custom_openai_api_key": self.api_key_input.text(),
            }
        )
        super().accept()
