from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    Qt,
    QWidget,
)


class CustomOpenAiProviderDialog(QDialog):
    def __init__(
        self, parent: QWidget | None = None, settings: dict[str, object] | None = None
    ):
        super().__init__(parent, Qt.WindowType.Dialog)
        self.setWindowTitle("Storyteller - Configure Custom Provider")
        self.setMinimumWidth(320)

        self.settings = settings or {}

        main_layout = QFormLayout(self)

        # TODO: add the config options here

        control_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        control_buttons.accepted.connect(self.accept)
        control_buttons.rejected.connect(self.reject)
        main_layout.addRow(control_buttons)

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
                "custom_openai_api_base_url": None,  # TODO: implement this stuff
                "custom_openai_api_key": None,
            }
        )
        super().accept()
