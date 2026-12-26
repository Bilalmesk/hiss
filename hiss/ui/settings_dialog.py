"""The settings window: the things a person can actually choose.

Bilal's complaint was that there was no model input and no configuration, and he
was right: everything was a command-line flag. This is the surface, split into
tabs so it stays readable: the senses, the models (with their real sizes, a
download that shows progress and a remove), and the optional remote provider
with the sentence that has to come with it.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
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
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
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


class DownloadWorker(QThread):
    """A model download, off the interface thread, with real megabytes."""

    progress = Signal(int, str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, choice, directory: Path):
        super().__init__()
        self.choice = choice
        self.directory = directory

    def run(self) -> None:
        try:
            path = engines.ensure_model(self.choice, self.directory, self.progress.emit)
            self.finished_ok.emit(str(path))
        except Exception as exc:
            self.failed.emit(str(exc))


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, store: SettingsStore, text, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.store = store
        self.text = text
        self.values = store.load()
        self._secrets = SecretStore(settings.home)
        self._worker: DownloadWorker | None = None

        self.setWindowTitle("Settings · الإعدادات")
        self.setMinimumWidth(760)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(12)

        title = QLabel("Settings")
        title.setFont(theme.latin_font(18, QFont.Weight.Bold))
        root.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._ears_tab(), "Ears")
        tabs.addTab(self._models_tab(), "Models")
        tabs.addTab(self._devices_tab(), "Devices")
        tabs.addTab(self._remote_tab(), "Remote")
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    # -- tabs -------------------------------------------------------------

    def _ears_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setVerticalSpacing(10)

        self.model = QComboBox()
        for name in engines.ORDER:
            self.model.addItem(f"{name}  ·  {engines.CATALOG[name].licence}", name)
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
            self.language.addItem(f"{label}{('  ·  ' + note) if note else ''}", value)
        self._select(self.language, self.values.language)
        form.addRow(self._label("Language"), self.language)

        self.wake = QCheckBox("Only answer sentences that start with حس")
        self.wake.setChecked(self.values.wake)
        form.addRow(self._label("Wake word"), self.wake)

        self.hotwords = QPlainTextEdit()
        self.hotwords.setPlainText("\n".join(load_hotwords(hotwords_path(self.settings))))
        self.hotwords.setMinimumHeight(150)
        form.addRow(self._label("Words it should hear"), self.hotwords)

        self.hotwords_count = QLabel("")
        self.hotwords_count.setObjectName("meta")
        self.hotwords_count.setWordWrap(True)
        form.addRow("", self.hotwords_count)
        self.hotwords.textChanged.connect(self._count_hotwords)
        self._count_hotwords()

        self._model_changed()
        return page

    def _models_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Model", "Size", "Licence", "On disk"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 200)
        self.table.setColumnWidth(1, 90)
        self.table.setColumnWidth(2, 110)
        layout.addWidget(self.table, 1)

        self._fill_table()

        row = QHBoxLayout()
        self.download_button = QPushButton("Download")
        self.download_button.clicked.connect(self._download_selected)
        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self._remove_selected)
        open_folder = QPushButton("Open folder")
        open_folder.clicked.connect(self._open_models_dir)
        row.addWidget(self.download_button)
        row.addWidget(self.remove_button)
        row.addWidget(open_folder)
        row.addStretch(1)
        layout.addLayout(row)

        self.download_note = QLabel("")
        self.download_note.setObjectName("meta")
        self.download_note.setWordWrap(True)
        layout.addWidget(self.download_note)

        note = QLabel(
            "Models are fetched from the addresses in hiss/engines.py and land in the folder above. "
            "Nothing is downloaded until you press Download or choose a model that is not there yet."
        )
        note.setObjectName("meta")
        note.setWordWrap(True)
        layout.addWidget(note)
        return page

    def _devices_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setVerticalSpacing(10)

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
        return page

    def _remote_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        notice = QLabel(NOTICE)
        notice.setWordWrap(True)
        notice.setStyleSheet(f"color: {theme.WARN.name()};")
        notice.setFont(theme.latin_font(11))
        layout.addWidget(notice)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        existing = self._secrets.get("openai")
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
        key_row = QWidget()
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.addWidget(self.api_key, 1)
        key_layout.addWidget(self.remote_test)
        form.addRow(self._label("Base URL"), self.base_url)
        form.addRow(self._label("Model"), self.remote_model)
        form.addRow(self._label("Key"), key_row)
        layout.addLayout(form)

        self.remote_ears = QCheckBox("Transcribe through this model instead of the local one")
        self.remote_ears.setChecked(self.values.remote_ears)
        self.remote_eyes = QCheckBox("Let this model look at a camera or screen frame when asked")
        self.remote_eyes.setChecked(self.values.remote_eyes)
        layout.addWidget(self.remote_ears)
        layout.addWidget(self.remote_eyes)

        self.remote_note = QLabel("No key means nothing is sent anywhere.")
        self.remote_note.setObjectName("meta")
        self.remote_note.setWordWrap(True)
        layout.addWidget(self.remote_note)
        layout.addStretch(1)
        return page

    # -- helpers ---------------------------------------------------------

    def _count_hotwords(self) -> None:
        lines = [line for line in self.hotwords.toPlainText().splitlines() if line.strip()]
        visible = 12
        more = "" if len(lines) <= visible else " The list scrolls: it is longer than the box."
        self.hotwords_count.setText(
            f"{len(lines)} words, one per line, each one biasing the transcription towards his names and projects."
            + more
        )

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

    def _model_dir(self) -> Path:
        # The Models tab is built before the Devices tab exists, so the folder
        # comes from the stored value until that field is on screen.
        field = getattr(self, "models_dir", None)
        chosen = field.text().strip() if field is not None else ""
        return Path(chosen or self.values.models_dir or self.settings.models_dir)

    def _model_present(self, choice) -> bool:
        return engines.model_present(choice, self._model_dir())

    def _fill_table(self) -> None:
        self.table.setRowCount(0)
        for row, name in enumerate(engines.ORDER):
            choice = engines.CATALOG[name]
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, QTableWidgetItem(f"{choice.size_mb} MB"))
            self.table.setItem(row, 2, QTableWidgetItem(choice.licence))
            present = self._model_present(choice)
            where = "ready" if present else "not downloaded"
            if present and choice.engine == "whisper" and not (self._model_dir() / choice.filename).exists():
                where = "ready (in the whisper cache)"
            state = QTableWidgetItem(where)
            if not present:
                state.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(row, 3, state)

    def _selected_model(self) -> str:
        row = self.table.currentRow()
        if row < 0:
            return engines.ORDER[0]
        item = self.table.item(row, 0)
        return item.text() if item else engines.ORDER[0]

    def _download_selected(self) -> None:
        name = self._selected_model()
        choice = engines.CATALOG[name]
        if self._model_present(choice):
            self.download_note.setText(f"{name} is already here: {self._model_dir() / choice.filename}")
            return
        if not choice.url:
            self.download_note.setText(f"{name} comes from the whisper package, not from a download: choose it and it fetches itself.")
            return
        self.download_note.setText(f"fetching {name}...")
        self._worker = DownloadWorker(choice, self._model_dir())
        self._worker.progress.connect(lambda pct, detail: self.download_note.setText(f"{name}: {pct}% · {detail}"))
        self._worker.finished_ok.connect(lambda path: (self.download_note.setText(f"{name} is here: {path}"), self._fill_table()))
        self._worker.failed.connect(lambda message: self.download_note.setText(f"{name}: {message}"))
        self._worker.start()

    def _remove_selected(self) -> None:
        name = self._selected_model()
        choice = engines.CATALOG[name]
        target = self._model_dir() / choice.filename
        if not target.exists():
            self.download_note.setText(f"{name} is not on this machine, so there is nothing to remove.")
            return
        try:
            target.unlink()
            self.download_note.setText(f"removed {target}")
        except Exception as exc:
            self.download_note.setText(f"could not remove {target}: {exc}")
        self._fill_table()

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
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._model_dir().expanduser())))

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
                remote_ears=self.remote_ears.isChecked(),
                remote_eyes=self.remote_eyes.isChecked(),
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
