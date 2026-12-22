from threading import Event

from anki.collection import Collection
from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QDesktopServices,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QLocale,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    Qt,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..core.deck_reader import (
    VocabularySortMode,
    assess_deck_vocabulary,
    get_deck_dictionary_entries,
    get_deck_fields,
)
from ..core.difficulty import FamiliarityCategory, FamiliarityEstimate
from ..core.generator import generate_reading_passage
from ..providers import PROVIDERS, ProviderType
from ..providers.base import BaseProvider
from .custom_openai_provider import CustomOpenAiProviderDialog
from .dictionary_popup import DictionaryPopup
from .extra_options import ExtraOptionsDialog


class StorytellerWindow(QDialog):
    def __init__(
        self,
        parent: QWidget | None = None,
        settings: dict[str, object] | None = None,
    ):
        super().__init__(parent or mw)
        self.setWindowTitle("Storyteller")
        self.resize(980, 800)
        self.setMinimumSize(540, 420)

        self.settings = settings or {}
        self.provider_name = str(self.settings.get("provider", ""))
        self.configured_note_field = str(self.settings.get("note_field") or "").strip()
        self.temperature = self._get_float_setting("temperature", None, 0, 2)
        self.request_timeout_seconds = self._get_integer_setting(
            "request_timeout_seconds", 90, 1, 300
        )
        self.max_output_tokens = self._get_integer_setting(
            "max_output_tokens", 16384, 1, 16384
        )
        self.max_familiar_words = self._get_integer_setting(
            "max_familiar_words", 80, 0, 200
        )
        self.max_learning_words = self._get_integer_setting(
            "max_learning_words", 40, 0, 200
        )

        self._model_request_id = 0
        self._field_request_id = 0
        self._preview_request_id = 0
        self._preview_running = False
        self._generation_request_id = 0
        self._generation_running = False
        self._dictionary_request_id = 0
        self._dictionary_cancellation_event: Event | None = None
        self._vocabulary_assessments: dict[str, FamiliarityEstimate] | None = None
        self._assessed_deck_id: int | None = None
        self._assessed_field_name: str | None = None

        main_layout = QVBoxLayout(self)
        self.main_splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.main_splitter.setHandleWidth(8)
        self.main_splitter.setChildrenCollapsible(False)
        main_layout.addWidget(self.main_splitter)

        controls_panel = QWidget(self.main_splitter)
        controls_layout = QVBoxLayout(controls_panel)
        controls_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll_area = QScrollArea(controls_panel)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll_content = QWidget(self.scroll_area)
        self.scroll_area.setWidget(scroll_content)
        controls_layout.addWidget(self.scroll_area, 1)
        self.main_splitter.addWidget(controls_panel)

        settings_layout = QVBoxLayout(scroll_content)
        settings_layout.setSpacing(10)

        api_layout = QHBoxLayout()

        api_layout.addWidget(QLabel("Provider:"))

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(PROVIDERS.keys())  # names of providers

        configured_provider = str(self.settings.get("provider", "")).strip()
        if configured_provider:
            provider_index = self.provider_combo.findText(configured_provider)
            if provider_index >= 0:
                self.provider_combo.setCurrentIndex(provider_index)

        api_layout.addWidget(self.provider_combo, 1)

        self.provider_info_button = QPushButton("⋯")
        self.provider_info_button.setToolTip("Provider info")
        self.provider_info_button.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Preferred,
        )
        self.provider_info_button.setFixedSize(
            self.provider_info_button.sizeHint().height(),
            self.provider_info_button.sizeHint().height(),
        )
        self.provider_info_button.setStyleSheet("""
            padding-left: 0px;
            padding-right: 0px;
        """)
        api_layout.addWidget(self.provider_info_button)

        api_layout.addWidget(QLabel("Model:"))

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model_combo.addItem("Choose a model...", None)
        self.model_combo.setEnabled(False)

        model_completer = self.model_combo.completer()
        if model_completer is not None:
            model_completer.setFilterMode(Qt.MatchFlag.MatchContains)
            model_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        api_layout.addWidget(self.model_combo, 1)

        settings_layout.addLayout(api_layout)

        deck_field_layout = QHBoxLayout()

        deck_field_layout.addWidget(QLabel("Deck:"))
        self.deck_combo = QComboBox()
        deck_field_layout.addWidget(self.deck_combo, 1)

        deck_field_layout.addWidget(QLabel("Note Field:"))
        self.field_combo = QComboBox()
        self.field_combo.addItem("Choose a field...", None)
        self.field_combo.setEnabled(False)
        deck_field_layout.addWidget(self.field_combo, 1)

        settings_layout.addLayout(deck_field_layout)

        generation_layout = QHBoxLayout()

        generation_layout.addWidget(QLabel("Language:"))

        self.target_language_combo = QComboBox()
        self.target_language_combo.setEditable(True)
        self.target_language_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.target_language_combo.addItem("Auto-detect", "")

        target_language_completer = self.target_language_combo.completer()
        if target_language_completer is not None:
            target_language_completer.setFilterMode(Qt.MatchFlag.MatchContains)
            target_language_completer.setCaseSensitivity(
                Qt.CaseSensitivity.CaseInsensitive
            )

        for name, code in self._get_available_languages():
            self.target_language_combo.addItem(name, code)

        configured_language = str(self.settings.get("target_language", "")).strip()

        # auto-select the configured language
        if configured_language:
            language_index = -1

            for i in range(1, self.target_language_combo.count()):
                item_name = self.target_language_combo.itemText(i)
                item_code = str(self.target_language_combo.itemData(i))

                if configured_language.casefold() in (
                    item_name.casefold(),
                    item_code.casefold(),
                ):
                    language_index = i
                    break

            if language_index >= 0:
                self.target_language_combo.setCurrentIndex(language_index)
            else:
                self.target_language_combo.setEditText(configured_language)

        generation_layout.addWidget(self.target_language_combo, 1)

        generation_layout.addWidget(QLabel("CEFR Level:"))
        self.cefr_level_combo = QComboBox()
        self.cefr_level_combo.addItems(["A1", "A2", "B1", "B2", "C1", "C2"])
        configured_cefr_level = str(self.settings.get("cefr_level", "A2"))
        configured_cefr_index = self.cefr_level_combo.findText(configured_cefr_level)

        if configured_cefr_index >= 0:
            self.cefr_level_combo.setCurrentIndex(configured_cefr_index)

        generation_layout.addWidget(self.cefr_level_combo, 1)

        generation_layout.addWidget(QLabel("Length:"))
        self.passage_length_input = QSpinBox()
        self.passage_length_input.setRange(50, 1200)
        self.passage_length_input.setSuffix(" words")
        self.passage_length_input.setValue(
            self._get_integer_setting("passage_length_words", 200, 50, 1200)
        )
        generation_layout.addWidget(self.passage_length_input, 1)

        self.extras_button = QPushButton("⋯")
        self.extras_button.setToolTip("Extra options")
        self.extras_button.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Preferred,
        )
        self.extras_button.setFixedSize(
            self.extras_button.sizeHint().height(),
            self.extras_button.sizeHint().height(),
        )
        self.extras_button.setStyleSheet("""
            QPushButton {
                padding-left: 0px;
                padding-right: 0px;
            }
        """)
        generation_layout.addWidget(self.extras_button)

        settings_layout.addLayout(generation_layout)

        modifiers_form = QFormLayout()

        self.formality_combo = QComboBox()
        self.formality_combo.addItems(
            [
                "Neutral",
                "Very Informal",
                "Informal",
                "Polite",
                "Formal",
                "Very Formal",
                "Academic",
                "Literary",
                "Technical",
            ]
        )

        configured_formality = str(self.settings.get("formality", "")).strip()
        if configured_formality:
            formality_index = self.formality_combo.findText(configured_formality)
            if formality_index >= 0:
                self.formality_combo.setCurrentIndex(formality_index)

        modifiers_form.addRow("Formality:", self.formality_combo)

        self.style_combo = QComboBox()
        self.style_combo.addItems(
            [
                "Everyday Conversation",
                "Short Story",
                "Detective Fiction",
                "Mystery",
                "Adventure",
                "Mythology",
                "Slice of Life",
                "News Article",
                "Blog Post",
                "Diary Entry",
                "Dialogue",
                "Interview",
                "Debate",
                "Instructional",
                "Comedy",
                "Poetry",
                "Travel Journal",
                "Fantasy",
                "Science Fiction",
                "Historical Fiction",
                "Personal Essay",
                "Documentary",
                "Folktale",
            ]
        )

        configured_style = str(self.settings.get("style", "")).strip()
        if configured_style:
            style_index = self.style_combo.findText(configured_style)
            if style_index >= 0:
                self.style_combo.setCurrentIndex(style_index)

        modifiers_form.addRow("Style:", self.style_combo)

        self.theme_input = QLineEdit()
        self.theme_input.setPlaceholderText("The topic of the passage (optional)")

        configured_theme = str(self.settings.get("theme", "")).strip()
        self.theme_input.setText(configured_theme)

        modifiers_form.addRow("Theme:", self.theme_input)

        settings_layout.addLayout(modifiers_form)

        button_layout = QHBoxLayout()

        self.preview_button = QPushButton("Preview Vocabulary")
        self.preview_button.setEnabled(False)
        button_layout.addWidget(self.preview_button)

        self.generate_button = QPushButton("Create Passage")
        self.generate_button.setEnabled(False)
        button_layout.addWidget(self.generate_button)

        settings_layout.addLayout(button_layout)

        self.privacy_label = QLabel(
            "Free anonymous models may log prompts or store completion information. "
            "Do not include private information in any of your notes."
        )
        self.privacy_label.setWordWrap(True)
        settings_layout.addWidget(self.privacy_label, 0, Qt.AlignmentFlag.AlignTop)

        self.status_label = QLabel("Choose a deck to begin.", controls_panel)
        self.status_label.setWordWrap(True)
        controls_layout.addWidget(self.status_label)

        self.results_tabs = QTabWidget(self.main_splitter)

        analysis_tab = QWidget(self.results_tabs)
        analysis_layout = QVBoxLayout(analysis_tab)
        analysis_layout.setContentsMargins(8, 8, 8, 8)
        analysis_layout.setSpacing(8)

        self.category_counts_label = QLabel("", analysis_tab)
        self.category_counts_label.setWordWrap(True)

        analysis_layout.addWidget(self.category_counts_label)

        self.vocabulary_table = QTableWidget(0, 3, analysis_tab)
        self.vocabulary_table.setHorizontalHeaderLabels(
            ["Vocabulary", "Familiarity", "Score"]
        )
        self.vocabulary_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.vocabulary_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.vocabulary_table.setAlternatingRowColors(True)

        table_header = self.vocabulary_table.verticalHeader()
        assert table_header is not None
        table_header.setVisible(False)

        vocabulary_header = self.vocabulary_table.horizontalHeader()
        assert vocabulary_header is not None
        vocabulary_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        vocabulary_header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        vocabulary_header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        analysis_layout.addWidget(self.vocabulary_table, 1)
        self._analysis_tab_index = self.results_tabs.addTab(analysis_tab, "Preview")

        passage_tab = QWidget(self.results_tabs)
        passage_layout = QVBoxLayout(passage_tab)
        passage_layout.setContentsMargins(8, 8, 8, 8)
        passage_layout.setSpacing(8)
        passage_layout.addWidget(
            QLabel(
                "Select one or more words to look up matching deck entries.",
                passage_tab,
            )
        )

        self.passage_text = QPlainTextEdit(passage_tab)
        self.passage_text.setReadOnly(True)
        self.passage_text.setPlaceholderText("The generated passage will appear here.")
        passage_layout.addWidget(self.passage_text, 1)
        self._passage_tab_index = self.results_tabs.addTab(passage_tab, "Passage")

        self.main_splitter.addWidget(self.results_tabs)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([340, 460])

        self.dictionary_popup = DictionaryPopup(self)
        self.dictionary_lookup_timer = QTimer(self)
        self.dictionary_lookup_timer.setSingleShot(True)
        self.dictionary_lookup_timer.setInterval(180)

        self._populate_decks()
        self._on_provider_changed()  # get models once on init

        qconnect(self.provider_combo.currentIndexChanged, self._on_provider_changed)
        qconnect(self.provider_info_button.clicked, self._on_provider_info_clicked)
        qconnect(self.model_combo.currentTextChanged, self._update_generate_enabled)
        qconnect(self.deck_combo.currentIndexChanged, self._on_deck_changed)
        qconnect(self.field_combo.currentIndexChanged, self._on_field_changed)
        qconnect(self.extras_button.clicked, self._on_extra_options_clicked)
        qconnect(self.preview_button.clicked, self._on_preview_clicked)
        qconnect(self.generate_button.clicked, self._on_generate_clicked)
        qconnect(
            self.passage_text.selectionChanged,
            self._on_passage_selection_changed,
        )
        qconnect(
            self.dictionary_lookup_timer.timeout,
            self._on_dictionary_lookup_timeout,
        )
        qconnect(self.results_tabs.currentChanged, self._on_results_tab_changed)
        qconnect(
            self.target_language_combo.currentTextChanged, self._update_generate_enabled
        )

        if self.deck_combo.currentData() is not None:
            self._on_deck_changed(self.deck_combo.currentIndex())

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

    @staticmethod
    def _get_available_languages() -> list[tuple[str, str]]:
        locales = QLocale.matchingLocales(
            QLocale.Language.AnyLanguage,
            QLocale.Script.AnyScript,
            QLocale.Country.AnyTerritory,
        )

        languages: dict[str, tuple[str, str]] = {}

        for locale in locales:
            language = locale.language()

            # invalid languages
            if language in (QLocale.Language.C, QLocale.Language.AnyLanguage):
                continue

            name = QLocale.languageToString(language).strip()
            code = QLocale.languageToCode(language).strip()

            if name and code:
                languages.setdefault(
                    name.casefold(),
                    (name, code),
                )

        return sorted(languages.values(), key=lambda item: item[0].casefold())

    def _populate_decks(self):
        self.deck_combo.addItem("Choose a deck...", None)

        assert mw.col is not None

        # filtered decks = custom study sessions
        # should not be included here
        for deck in mw.col.decks.all_names_and_ids(include_filtered=False):
            self.deck_combo.addItem(deck.name, int(deck.id))

        configured_deck_id = self.settings.get("deck_id")
        if configured_deck_id is not None and isinstance(configured_deck_id, int):
            try:
                deck_index = self.deck_combo.findData(int(configured_deck_id))
            except (TypeError, ValueError):
                deck_index = -1

            if deck_index >= 0:
                self.deck_combo.setCurrentIndex(deck_index)

    def _get_selected_deck_id(self) -> int | None:
        deck_id = self.deck_combo.currentData()
        return int(deck_id) if deck_id is not None else None

    def _on_provider_changed(self, _index: int = 0):
        self._model_request_id += 1

        request_id = self._model_request_id
        selected_provider_name = self.provider_combo.currentText()
        self.provider_name = selected_provider_name

        self.model_combo.clear()
        self.model_combo.addItem("Choose a model...", None)
        self.model_combo.setEnabled(False)

        self._update_generate_enabled()

        self.status_label.setText("Getting available models...")

        def load_models(_collection: Collection) -> list[str]:
            provider_metadata = PROVIDERS[selected_provider_name]

            match provider_metadata["type"]:
                case ProviderType.BUILT_IN_PROVIDER:
                    provider: BaseProvider = provider_metadata["class"](
                        temperature=self.temperature,
                        timeout_seconds=self.request_timeout_seconds,
                    )
                case ProviderType.CUSTOM_OPENAI_PROVIDER:
                    api_base_url = self.settings.get("custom_openai_api_base_url")
                    if not api_base_url:
                        raise ValueError(
                            "No custom OpenAI-compatible provider has been configured yet."
                        )

                    provider: BaseProvider = provider_metadata["class"](
                        api_base_url,
                        api_key=self.settings.get("custom_openai_api_key"),
                        temperature=self.temperature,
                        timeout_seconds=self.request_timeout_seconds,
                    )

            return provider.get_models()

        def show_models(models: list[str]):
            if (
                request_id != self._model_request_id
                or selected_provider_name != self.provider_name
            ):
                return

            self.model_combo.clear()
            self.model_combo.addItems(models)
            self.model_combo.setEnabled(True)

            configured_model = str(self.settings.get("model", ""))
            if configured_model:
                model_index = self.model_combo.findText(configured_model)
                if model_index >= 0:
                    self.model_combo.setCurrentIndex(model_index)
                else:
                    self.model_combo.setCurrentText(configured_model)

            if models:
                self.status_label.setText("Choose the model used for generation.")
            else:
                self.status_label.setText("This provider reported no available models.")

            self._update_generate_enabled()

        def show_error(error: Exception):
            if request_id == self._model_request_id:
                self.status_label.setText(f"Failed to get provider models: {error}")

                self.model_combo.setEnabled(True)

                # since no models were loaded, fall back to the user's saved model text
                configured_model = str(self.settings.get("model", ""))
                self.model_combo.setCurrentText(configured_model)

            self._update_generate_enabled()

        (
            QueryOp(parent=self, op=load_models, success=show_models)
            .failure(show_error)
            .without_collection()
            .with_progress("Loading models...")
            .run_in_background()
        )

    def _on_provider_info_clicked(self):
        provider_metadata = PROVIDERS[self.provider_name]
        match provider_metadata["type"]:
            case ProviderType.BUILT_IN_PROVIDER:
                # built-in providers should just open the provider homepage
                url = provider_metadata["homepage"]
                if url:
                    QDesktopServices.openUrl(QUrl(url))
            case ProviderType.CUSTOM_OPENAI_PROVIDER:
                # custom providers should open provider config dialog
                custom_openai_provider_dialog = CustomOpenAiProviderDialog(
                    self, self.settings
                )
                if custom_openai_provider_dialog.exec() == QDialog.DialogCode.Accepted:
                    self._on_provider_changed()  # refresh

    def _on_deck_changed(self, _index: int = 0):
        self._field_request_id += 1
        self._preview_request_id += 1
        self._generation_request_id += 1
        self._preview_running = False
        self._generation_running = False
        self._vocabulary_assessments = None
        self._assessed_deck_id = None
        self._assessed_field_name = None

        request_id = self._field_request_id
        deck_id = self._get_selected_deck_id()

        self.field_combo.clear()
        self.field_combo.addItem("Choose a field...", None)
        self.field_combo.setEnabled(False)

        self.preview_button.setEnabled(False)
        self.vocabulary_table.setRowCount(0)
        self.category_counts_label.clear()
        self.passage_text.clear()
        self._clear_dictionary()
        self._update_generate_enabled()

        if deck_id is None:
            self.status_label.setText("Choose a deck to begin.")
            return

        self.status_label.setText("Getting note fields...")

        def load_fields(collection: Collection) -> list[str]:
            return get_deck_fields(collection, deck_id)

        def show_fields(fields: list[str]):
            if (
                request_id != self._field_request_id
                or deck_id != self._get_selected_deck_id()
            ):
                return

            for field_name in fields:
                self.field_combo.addItem(field_name, field_name)

            self.field_combo.setEnabled(bool(fields))

            if fields:
                # restore previously selected field
                if self.configured_note_field:
                    field_index = self.field_combo.findData(self.configured_note_field)
                    if field_index >= 0:
                        self.field_combo.setCurrentIndex(field_index)

                self.status_label.setText("Choose a field to preview its values.")
            else:
                self.status_label.setText("This deck has no notes with fields.")

        def show_error(error: Exception):
            if request_id == self._field_request_id:
                self.status_label.setText(f"Failed to get deck fields: {error}")

        (
            QueryOp(parent=self, op=load_fields, success=show_fields)
            .failure(show_error)
            .with_progress("Loading deck fields...")
            .run_in_background()
        )

    def _update_preview_enabled(self, _index: int = 0):
        can_preview = (
            self._get_selected_deck_id() is not None
            and self.field_combo.currentData() is not None
            and self.field_combo.isEnabled()
            and not self._preview_running
        )
        self.preview_button.setEnabled(can_preview)

    def _on_field_changed(self, _index: int = 0):
        self._preview_request_id += 1
        self._generation_request_id += 1
        self._preview_running = False
        self._generation_running = False
        self._vocabulary_assessments = None
        self._assessed_deck_id = None
        self._assessed_field_name = None

        self.category_counts_label.clear()
        self.vocabulary_table.setRowCount(0)
        self.passage_text.clear()
        self._clear_dictionary()

        self.status_label.setText("Choose a field to analyze its vocabulary.")

        self._update_preview_enabled()
        self._update_generate_enabled()

    def _on_extra_options_clicked(self):
        extra_options_dialog = ExtraOptionsDialog(self, self.settings)
        if extra_options_dialog.exec() == QDialog.DialogCode.Accepted:
            self.temperature = self._get_float_setting("temperature", None, 0, 2)
            self.request_timeout_seconds = self._get_integer_setting(
                "request_timeout_seconds", 90, 1, 300
            )
            self.max_output_tokens = self._get_integer_setting(
                "max_output_tokens", 16384, 1, 16384
            )
            self.max_familiar_words = self._get_integer_setting(
                "max_familiar_words", 80, 0, 200
            )
            self.max_learning_words = self._get_integer_setting(
                "max_learning_words", 40, 0, 200
            )
            self._save_settings()

    def _update_generate_enabled(self, _value: str = ""):
        can_generate = (
            bool(self._vocabulary_assessments)
            and self.provider_name in PROVIDERS.keys()
            and self.model_combo.isEnabled()
            and bool(self.model_combo.currentText())
            and not self._generation_running
        )
        self.generate_button.setEnabled(can_generate)

    def _render_vocabulary_table(
        self,
        assessments: dict[str, FamiliarityEstimate],
    ):
        self.vocabulary_table.setRowCount(len(assessments))

        for row_index, (vocabulary_word, estimate) in enumerate(assessments.items()):
            self.vocabulary_table.setItem(
                row_index, 0, QTableWidgetItem(vocabulary_word)
            )
            self.vocabulary_table.setItem(
                row_index, 1, QTableWidgetItem(estimate.category.value)
            )
            self.vocabulary_table.setItem(
                row_index, 2, QTableWidgetItem(f"{estimate.score:.3f}")
            )

    def _get_selected_passage_text(self) -> str:
        selected_text = self.passage_text.textCursor().selectedText()
        return selected_text.replace("\u2028", " ").replace("\u2029", " ").strip()

    def _cancel_dictionary_lookup(self):
        if self._dictionary_cancellation_event is not None:
            self._dictionary_cancellation_event.set()
            self._dictionary_cancellation_event = None

    def _clear_dictionary(self):
        self._dictionary_request_id += 1
        self.dictionary_lookup_timer.stop()
        self._cancel_dictionary_lookup()
        self.dictionary_popup.hide()

    def _on_results_tab_changed(self, tab_index: int):
        if tab_index == self._passage_tab_index:
            self._on_passage_selection_changed()
        else:
            self._clear_dictionary()

    def _on_passage_selection_changed(self):
        self._dictionary_request_id += 1
        self.dictionary_lookup_timer.stop()
        self._cancel_dictionary_lookup()
        self.dictionary_popup.hide()

        if (
            not self._get_selected_passage_text()
            or self._get_selected_deck_id() is None
            or self.field_combo.currentData() is None
        ):
            return

        self.dictionary_lookup_timer.start()

    def _on_dictionary_lookup_timeout(self):
        selected_text = self._get_selected_passage_text()

        deck_id = self._get_selected_deck_id()
        field_name = self.field_combo.currentData()

        if not selected_text or deck_id is None or field_name is None:
            return

        self._cancel_dictionary_lookup()
        cancellation_event = Event()
        self._dictionary_cancellation_event = cancellation_event
        request_id = self._dictionary_request_id

        def look_up_dictionary_entries(
            collection: Collection,
        ) -> dict[str, list[dict[str, str]]]:
            return get_deck_dictionary_entries(
                collection,
                deck_id,
                field_name,
                selected_text,
                cancellation_event,
            )

        def show_dictionary_entries(
            entries_by_word: dict[str, list[dict[str, str]]],
        ):
            if self._dictionary_cancellation_event is cancellation_event:
                self._dictionary_cancellation_event = None

            if (
                request_id != self._dictionary_request_id
                or selected_text != self._get_selected_passage_text()
            ):
                return

            recognized_entries = list(entries_by_word.items())
            self.dictionary_popup.set_entries(
                recognized_entries,
                search_text=selected_text,
            )
            if not self._position_dictionary_popup():
                return

            self.dictionary_popup.show()
            self.dictionary_popup.raise_()

        def show_dictionary_error(error: Exception):
            if self._dictionary_cancellation_event is cancellation_event:
                self._dictionary_cancellation_event = None

            if request_id == self._dictionary_request_id:
                self.dictionary_popup.hide()

        (
            QueryOp(
                parent=self,
                op=look_up_dictionary_entries,
                success=show_dictionary_entries,
            )
            .failure(show_dictionary_error)
            .run_in_background()
        )

    def _position_dictionary_popup(self) -> bool:
        screen = self.screen()
        assert screen is not None

        available_geometry = screen.availableGeometry()
        screen_width = available_geometry.width()
        screen_height = available_geometry.height()
        screen_margin = 16
        popup_gap = 8
        passage_top_left = self.passage_text.mapToGlobal(
            self.passage_text.rect().topLeft()
        )
        passage_width = self.passage_text.width()
        available_height = passage_top_left.y() - available_geometry.y() - popup_gap

        if available_height < 120:
            self.dictionary_popup.hide()
            return False

        maximum_width = min(
            int(screen_width * 0.88),
            screen_width - screen_margin * 2,
            passage_width,
        )
        maximum_height = min(
            int(screen_height * 0.88),
            screen_height - screen_margin * 2,
            available_height,
        )
        maximum_width = max(maximum_width, 1)
        maximum_height = max(maximum_height, 1)
        minimum_width = min(680, maximum_width)
        minimum_height = min(260, maximum_height)

        self.dictionary_popup.setMinimumSize(minimum_width, minimum_height)
        self.dictionary_popup.setMaximumSize(maximum_width, maximum_height)
        self.dictionary_popup.resize(minimum_width, minimum_height)
        self.dictionary_popup.adjustSize()

        popup_size = self.dictionary_popup.sizeHint()
        popup_width = min(max(popup_size.width(), minimum_width), maximum_width)

        self.dictionary_popup.resize(popup_width, maximum_height)
        self.dictionary_popup.popup_layout.activate()
        self.dictionary_popup.entries_table.resizeRowsToContents()

        popup_height = min(
            max(self.dictionary_popup.get_content_height(), minimum_height),
            maximum_height,
        )

        self.dictionary_popup.resize(popup_width, popup_height)

        maximum_x = available_geometry.x() + screen_width - popup_width
        popup_x = passage_top_left.x() + (passage_width - popup_width) // 2
        popup_x = min(max(popup_x, available_geometry.x()), maximum_x)
        popup_y = passage_top_left.y() - popup_height - popup_gap

        self.dictionary_popup.move(popup_x, popup_y)

        return True

    def _on_preview_clicked(self, _checked: bool = False):
        deck_id = self._get_selected_deck_id()
        field_name = self.field_combo.currentData()

        try:
            vocabulary_sort_mode = VocabularySortMode(
                str(
                    self.settings.get(
                        "vocabulary_sort_mode",
                        VocabularySortMode.RANDOM.value,
                    )
                ).strip()
            )
        except:
            vocabulary_sort_mode = VocabularySortMode.RANDOM

        if deck_id is None or field_name is None:
            return

        self._preview_request_id += 1
        request_id = self._preview_request_id

        self._preview_running = True
        self._update_preview_enabled()
        self._vocabulary_assessments = None
        self._assessed_deck_id = None
        self._assessed_field_name = None

        self.vocabulary_table.setRowCount(0)
        self.category_counts_label.clear()
        self.passage_text.clear()
        self._clear_dictionary()
        self._update_generate_enabled()
        self.status_label.setText("Calculating vocabulary familiarity...")

        def analyze_vocabulary(
            collection: Collection,
        ) -> dict[str, FamiliarityEstimate]:
            return assess_deck_vocabulary(
                collection, deck_id, field_name, vocabulary_sort_mode
            )

        def show_vocabulary(
            assessments: dict[str, FamiliarityEstimate],
        ):
            if (
                request_id != self._preview_request_id
                or deck_id != self._get_selected_deck_id()
            ):  # must be in a valid request state
                return

            self._preview_running = False
            self._update_preview_enabled()
            self._vocabulary_assessments = assessments
            self._assessed_deck_id = deck_id
            self._assessed_field_name = field_name
            self._update_generate_enabled()
            self.results_tabs.setCurrentIndex(self._analysis_tab_index)
            self._render_vocabulary_table(assessments)

            familiar_count = sum(
                estimate.category == FamiliarityCategory.FAMILIAR
                for estimate in assessments.values()
            )
            learning_count = sum(
                estimate.category == FamiliarityCategory.LEARNING
                for estimate in assessments.values()
            )
            unfamiliar_count = sum(
                estimate.category == FamiliarityCategory.UNFAMILIAR
                for estimate in assessments.values()
            )
            total_count = familiar_count + learning_count + unfamiliar_count

            self.category_counts_label.setText(
                f"Familiar: {familiar_count}    "
                f"Learning: {learning_count}    "
                f"Unfamiliar: {unfamiliar_count}"
            )
            self.status_label.setText(
                f"Calculated familiarity for {total_count} unique vocabulary values."
                if total_count
                else "No non-empty values found in that field."
            )

        def show_error(error: Exception):
            if request_id == self._preview_request_id:
                self._preview_running = False
                self._update_preview_enabled()
                self.status_label.setText(
                    f"Failed to calculate vocabulary familiarity: {error}"
                )

        (
            QueryOp(parent=self, op=analyze_vocabulary, success=show_vocabulary)
            .failure(show_error)
            .with_progress("Calculating vocabulary familiarity...")
            .run_in_background()
        )

    def _on_generate_clicked(self, _checked: bool = False):
        self._save_settings()

        assessments = self._vocabulary_assessments
        deck_id = self._get_selected_deck_id()
        field_name = self.field_combo.currentData()

        target_language = self.target_language_combo.currentText().strip()

        if target_language == "Auto-detect":
            target_language = ""

        if not assessments or deck_id is None or field_name is None:
            return

        if self.provider_name not in PROVIDERS.keys():
            self.status_label.setText(
                f"The provider '{self.provider_name}' is not available."
            )
            return

        # preserves order given by preview
        familiar_words = [
            vocabulary_word
            for vocabulary_word, estimate in assessments.items()
            if estimate.category == FamiliarityCategory.FAMILIAR
        ]
        learning_words = [
            vocabulary_word
            for vocabulary_word, estimate in assessments.items()
            if estimate.category == FamiliarityCategory.LEARNING
        ]

        selected_cefr_level = self.cefr_level_combo.currentText()
        selected_passage_length = self.passage_length_input.value()
        selected_formality = self.formality_combo.currentText()
        selected_style = self.style_combo.currentText()
        selected_theme = self.theme_input.text().strip()
        max_output_tokens = self.max_output_tokens
        max_familiar_words = self.max_familiar_words
        max_learning_words = self.max_learning_words

        self._generation_request_id += 1
        request_id = self._generation_request_id
        self._generation_running = True
        self._update_generate_enabled()
        self.results_tabs.setCurrentIndex(self._passage_tab_index)
        self.passage_text.clear()
        self._clear_dictionary()
        self.status_label.setText("Generating the reading passage...")

        provider_metadata = PROVIDERS[self.provider_name]

        match provider_metadata["type"]:
            case ProviderType.BUILT_IN_PROVIDER:
                provider: BaseProvider = provider_metadata["class"](
                    temperature=self.temperature,
                    timeout_seconds=self.request_timeout_seconds,
                )
            case ProviderType.CUSTOM_OPENAI_PROVIDER:
                provider: BaseProvider = provider_metadata["class"](
                    api_base_url=self.settings.get("custom_openai_api_base_url"),
                    api_key=self.settings.get("custom_openai_api_key"),
                    temperature=self.temperature,
                    timeout_seconds=self.request_timeout_seconds,
                )

        selected_model = self.model_combo.currentText()

        def request_passage(_collection: Collection) -> str:
            return generate_reading_passage(
                provider=provider,
                model=selected_model,
                familiar_words=familiar_words,
                learning_words=learning_words,
                target_language=target_language,
                cefr_level=selected_cefr_level,
                passage_length_words=selected_passage_length,
                formality=selected_formality,
                style=selected_style,
                theme=selected_theme,
                max_tokens=max_output_tokens,
                max_familiar_words=max_familiar_words,
                max_learning_words=max_learning_words,
            )

        def show_passage(passage_text: str):
            if (
                request_id != self._generation_request_id
                or deck_id != self._get_selected_deck_id()
                or field_name != self.field_combo.currentData()
            ):
                return

            self._generation_running = False
            self._update_generate_enabled()
            self.passage_text.setPlainText(passage_text)
            self.results_tabs.setCurrentIndex(self._passage_tab_index)
            self.status_label.setText("The reading passage is ready.")

        def show_generation_error(error: Exception):
            if request_id == self._generation_request_id:
                self._generation_running = False
                self._update_generate_enabled()
                self.status_label.setText(
                    f"Could not generate the reading passage: {error}"
                )

        (
            QueryOp(parent=self, op=request_passage, success=show_passage)
            .failure(show_generation_error)
            .without_collection()
            .run_in_background()
        )

    def _save_settings(self):
        self.settings.update(
            {
                "provider": self.provider_combo.currentText(),
                "model": self.model_combo.currentText() or "",
                "deck_id": self._get_selected_deck_id(),
                "note_field": self.field_combo.currentData(),
                "target_language": self.target_language_combo.currentText(),
                "cefr_level": self.cefr_level_combo.currentText(),
                "passage_length_words": self.passage_length_input.value(),
                "formality": self.formality_combo.currentText(),
                "style": self.style_combo.currentText(),
                "theme": self.theme_input.text(),
            }
        )
        mw.addonManager.writeConfig(__name__, self.settings)

    def closeEvent(self, event):
        self._save_settings()
        super().closeEvent(event)

    def reject(self):
        self._save_settings()
        super().reject()
