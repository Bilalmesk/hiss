"""The settings window: the things a person can actually choose.

Bilal's complaint was that there was no model input and no configuration, and
he was right: everything was a command-line flag. This is the surface. What it
shows is deliberately blunt: the real size of each model, what each one is good
at, and a label on the dialect rather than a promise.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import engines
from ..audio.asr import load_hotwords
from ..config import Settings
from ..remote import NOTICE, RemoteModel
from ..secrets import Secret, SecretStore, mask
from ..settings_store import SettingsStore, Stored
from . import theme


def hotwords_path(settings: Settings) -> Path:
    return Path(settings.hotwords_file or Path(__file__).resolve().parent.parent / "hotwords.txt")


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, store: SettingsStore, text, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.store = store
        self.text = text
        self.setWindowTitle("Settings · الإعدادات")
        self.setMinimumWidth(640)
        self.values = store.load()

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)

        title = QLabel("Settings")
        title.setFont(theme.latin_font(18, QFont.Weight.Bold))
        root.addWidget(title)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)

        self.model = QComboBox()
        for name in engines.ORDER:
            choice = engines.CATALOG[name]
            state = "downloaded" if self._model_present(choice) else f"{choice.size_mb} MB to fetch"
            self.model.addItem(f"{name}  ·  {choice.licence}  ·  {state}", name)
        self._select(self.model, self.values.model)
        self.model.currentIndexChanged.connect(self._model_changed)
        form.addRow(self._label("Model"), self.model)

        self.model_note = QLabel("")
        self.model_note.setObjectName("meta")
        self.model_note.setWordWrap(True)
        form.addRow("", self.model_note)

        self.engine = QComboBox()
        for value, label in (
            ("auto", "Automatic: the engine the model needs"),
            ("whisper", "Whisper, built in (faster-whisper)"),
            ("midad", "Midad's Arabic engine (transcribe-cli)"),
        ):
            self.engine.addItem(label, value)
        self._select(self.engine, self.values.engine)
        form.addRow(self._label("Engine"), self.engine)

        self.engine_note = QLabel("")
        self.engine_note.setObjectName("meta")
        self.engine_note.setWordWrap(True)
        form.addRow("", self.engine_note)

        self.language = QComboBox()
        for value, label, note in engines.LANGUAGES:
            suffix = f"  ·  {note}" if note else ""
            self.language.addItem(f"{label}{suffix}", value)
        self._select(self.language, self.values.language)
        form.addRow(self._label("Language"), self.language)

        self.mic = QComboBox()
        self.mic.setEditable(True)
        self.mic.addItem("System default", "default")
        for name in self._microphones():
            self.mic.addItem(name, name)
        self._select(self.mic, self.values.mic)
        form.addRow(self._label("Microphone"), self.mic)

        camera_row = QWidget()
        camera_layout = QHBoxLayout(camera_row)
        camera_layout.setContentsMargins(0, 0, 0, 0)
        self.camera = QComboBox()
        self.camera.setEditable(True)
        for index in range(4):
            self.camera.addItem(f"Camera {index}", str(index))
        self._select(self.camera, self.values.camera)
        browse = QPushButton("File...")
        browse.clicked.connect(self._pick_camera_file)
        camera_layout.addWidget(self.camera, 1)
        camera_layout.addWidget(browse)
        form.addRow(self._label("Camera"), camera_row)

        folder_row = QWidget()
        folder_layout = QHBoxLayout(folder_row)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        self.models_dir = QLineEdit(self.values.models_dir or str(self.settings.models_dir))
        open_folder = QPushButton("Open")
        open_folder.clicked.connect(self._open_models_dir)
        folder_layout.addWidget(self.models_dir, 1)
        folder_layout.addWidget(open_folder)
        form.addRow(self._label("Models folder"), folder_row)

        self.wake = QCheckBox("Only answer sentences that start with حس")
        self.wake.setChecked(self.values.wake)
        form.addRow(self._label("Wake word"), self.wake)

        self.hotwords = QPlainTextEdit()
        self.hotwords.setPlainText("\n".join(load_hotwords(hotwords_path(self.settings))))
        self.hotwords.setMinimumHeight(110)
        form.addRow(self._label("Words it should hear"), self.hotwords)

        hint = QLabel("One word or name per line. These bias the transcription towards his names and projects.")
        hint.setObjectName("meta")
        hint.setWordWrap(True)
        form.addRow("", hint)

        root.addLayout(form)

        # -- the remote model, and the sentence that has to come with it -----
        remote_title = QLabel("Remote model (optional)")
        remote_title.setFont(theme.latin_font(13, QFont.Weight.DemiBold))
        root.addWidget(remote_title)

        notice = QLabel(NOTICE)
        notice.setWordWrap(True)
        notice.setStyleSheet(f"color: {theme.WARN.name()};")
        notice.setFont(theme.latin_font(11))
        root.addWidget(notice)

        self._secrets = SecretStore(self.settings.home)
        existing = self._secrets.get("openai")
        remote_form = QFormLayout()
        remote_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.base_url = QLineEdit(existing.base_url if existing else "")
        self.base_url.setPlaceholderText("https://api.example.com/v1")
        self.remote_model = QLineEdit(existing.model if existing else "")
        self.remote_model.setPlaceholderText("the model name the provider uses")
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText(
            f"stored: {mask(existing.key)}" if existing and existing.key else "paste the key here"
        )
        self.remote_test = QPushButton("Test")
        self.remote_test.clicked.connect(self._test_remote)
        self.remote_note = QLabel("")
        self.remote_note.setObjectName("meta")
        self.remote_note.setWordWrap(True)
        key_row = QWidget()
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.addWidget(self.api_key, 1)
        key_layout.addWidget(self.remote_test)
        remote_form.addRow(self._label("Base URL"), self.base_url)
        remote_form.addRow(self._label("Model"), self.remote_model)
        remote_form.addRow(self._label("Key"), key_row)
        remote_form.addRow("", self.remote_note)
        root.addLayout(remote_form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._model_changed()

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(theme.latin_font(12, QFont.Weight.DemiBold))
        return label

    def _select(self, combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index < 0 and combo.isEditable():
            combo.setEditText(value)
            return
        combo.setCurrentIndex(max(0, index))

    def _model_present(self, choice) -> bool:
        directory = Path(self.values.models_dir or self.settings.models_dir)
        return (directory / choice.filename).exists()

    def _model_changed(self) -> None:
        choice = engines.CATALOG[self.model.currentData()]
        ok, detail = engines.engine_available(choice.engine)
        self.model_note.setText(
            f"{choice.note}  ·  {choice.size_mb} MB  ·  {choice.licence}"
            + ("" if self._model_present(choice) else "  ·  will be fetched on first use")
        )
        self.engine_note.setText(("Engine ready: " if ok else "Engine missing: ") + detail)
        if choice.engine == "midad":
            self._select(self.engine, "midad")
        elif self.engine.currentData() == "midad":
            self._select(self.engine, "auto")

    def _microphones(self) -> list[str]:
        try:
            import sounddevice as sd

            return [device["name"] for device in sd.query_devices() if device.get("max_input_channels", 0) > 0]
        except Exception:
            return []

    def _pick_camera_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Camera file", "", "Video (*.mp4 *.mkv *.mov *.avi)")
        if path:
            self.camera.setEditText(path)

    def _open_models_dir(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.models_dir.text()).expanduser())))

    def _remote_secret(self) -> Secret:
        typed = self.api_key.text().strip()
        existing = self._secrets.get("openai")
        key = typed or (existing.key if existing else "")
        return Secret(
            provider="openai",
            base_url=self.base_url.text().strip(),
            model=self.remote_model.text().strip(),
            key=key,
        )

    def _test_remote(self) -> None:
        secret = self._remote_secret()
        if not secret.key:
            self.remote_note.setText("no key yet: nothing is sent anywhere until one is saved")
            return
        self.remote_note.setText("sending one small request...")
        result = RemoteModel(secret).test()
        self.remote_note.setText(result.detail)

    def _save(self) -> None:
        self.store.save(
            Stored(
                model=self.model.currentData(),
                engine=self.engine.currentData(),
                language=self.language.currentData(),
                mic=self.mic.currentData() or self.mic.currentText(),
                camera=self.camera.currentData() or self.camera.currentText(),
                ui_lang=self.values.ui_lang,
                wake=self.wake.isChecked(),
                models_dir=self.models_dir.text().strip(),
                screen=self.values.screen,
            )
        )
        secret = self._remote_secret()
        if secret.key and secret.base_url:
            self._secrets.save(secret)
        path = hotwords_path(self.settings)
        words = [line.strip() for line in self.hotwords.toPlainText().splitlines() if line.strip()]
        try:
            path.write_text("\n".join(words) + "\n", encoding="utf-8")
        except Exception:
            pass
        self.accept()
