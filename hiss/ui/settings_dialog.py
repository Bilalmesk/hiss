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
from ..remote import RemoteModel
from ..secrets import Secret, SecretStore, mask
from ..settings_store import SettingsStore, Stored
from . import settings_text, theme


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


class CalibrateWorker(QThread):
    """Measure a recording of his name, off the interface thread.

    It reads the file, cuts it with the app's own detector, builds the templates
    and writes the calibration into his data folder. The recording itself is
    never copied anywhere and never kept: what stays is a threshold and some
    coefficient frames.
    """

    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, path: Path, models_dir: Path, home: Path, language: str = "ar"):
        super().__init__()
        self.path = Path(path)
        self.models_dir = Path(models_dir)
        self.home = Path(home)
        self.language = language

    def run(self) -> None:
        try:
            from faster_whisper.audio import decode_audio

            from ..audio.vad import SileroVad
            from ..models import ensure
            from ..wake_acoustic import calibrate_recording, save

            audio = decode_audio(str(self.path), sampling_rate=16000)
            vad = SileroVad(ensure("vad", self.models_dir))
            wake, report = calibrate_recording(audio, vad)
            save(self.home, wake)
            self.finished_ok.emit(report)
        except Exception as exc:
            self.failed.emit(str(exc))


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, store: SettingsStore, text, parent=None):
        super().__init__(parent)
        self.t = settings_text.SettingsText(getattr(text, "lang", "en"))
        if self.t.rtl:
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        # 13 px rather than 12, and 15 in Arabic. Three times in one evening a
        # reader at this size took a complete Arabic word for a truncated one -
        # the hamza in سأكتب, the final ه in أعلاه, the تلقائي in this very combo -
        # and each time the string was right and the size was not. Controls
        # inherit this font unless they set their own.
        self.setFont(theme.text_font(self.t.lang, 13))
        self.settings = settings
        self.store = store
        self.text = text
        self.values = store.load()
        self._secrets = SecretStore(settings.home)
        self._worker: DownloadWorker | None = None

        self.setWindowTitle(self.t["window"])
        self.setMinimumWidth(760)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(12)

        title = QLabel(self.t["title"])
        title.setFont(theme.content_font(self.t["title"], 18, QFont.Weight.Bold))
        root.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._ears_tab(), self.t["tab_ears"])
        tabs.addTab(self._models_tab(), self.t["tab_models"])
        tabs.addTab(self._devices_tab(), self.t["tab_devices"])
        tabs.addTab(self._remote_tab(), self.t["tab_remote"])
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.t["save"])
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t["cancel"])
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        # One pass at the end: every widget's font follows the script of its own
        # text, with the Arabic size bonus, so no label has to be told twice.
        self._dress()

    def _dress(self) -> None:
        for widget in self.findChildren(QWidget):
            text = getattr(widget, "text", None)
            if not callable(text):
                continue
            value = text()
            if not value or widget.property("dressed"):
                continue
            size = widget.font().pixelSize()
            if size <= 0:
                continue
            widget.setFont(theme.content_font(value, size, widget.font().weight()))
            widget.setProperty("dressed", True)

    def _note(self, widget, value: str) -> None:
        """A note whose text arrives later: the font has to follow it too."""
        widget.setText(value)
        size = widget.font().pixelSize()
        if size <= 0:
            # A note styled by the stylesheet has no pixel size of its own, and
            # asking for a font at size -1 draws a line one pixel tall.
            size = 12
        widget.setFont(theme.content_font(value, size, widget.font().weight()))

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
        form.addRow(self._label(self.t["model"]), self.model)

        self.model_note = QLabel("")
        self.model_note.setObjectName("meta")
        self.model_note.setWordWrap(True)
        form.addRow("", self.model_note)

        self.engine = QComboBox()
        # A combo is a place to choose, not a place to explain: the long form of
        # each engine lives in the status line under the box, where it has room
        # to be read as a sentence.
        for value, label in (
            ("auto", self.t["engine_auto_short"]),
            ("whisper", self.t["engine_whisper_short"]),
            ("midad", self.t["engine_midad_short"]),
        ):
            self.engine.addItem(label, value)
        self._select(self.engine, self.values.engine)
        form.addRow(self._label(self.t["engine"]), self.engine)

        self.engine_note = QLabel("")
        self.engine_note.setObjectName("meta")
        self.engine_note.setWordWrap(True)
        form.addRow("", self.engine_note)

        self.language = QComboBox()
        arabic = self.t.lang == "ar"
        for value, label, note in engines.LANGUAGES:
            if arabic:
                label = engines.language_label_ar(value)
                note = engines.language_note_ar(value)
            self.language.addItem(f"{label}{('  ·  ' + note) if note else ''}", value)
        self._select(self.language, self.values.language)
        form.addRow(self._label(self.t["language"]), self.language)

        self.wake = QCheckBox(self.t["wake_box"])
        self.wake.setChecked(self.values.wake)
        form.addRow(self._label(self.t["wake"]), self.wake)

        self.hotwords = QPlainTextEdit()
        self.hotwords.setPlainText("\n".join(load_hotwords(hotwords_path(self.settings))))
        self.hotwords.setMinimumHeight(150)
        form.addRow(self._label(self.t["hotwords"]), self.hotwords)

        self.hotwords_count = QLabel("")
        self.hotwords_count.setObjectName("meta")
        self.hotwords_count.setWordWrap(True)
        form.addRow("", self.hotwords_count)
        self.hotwords.textChanged.connect(self._count_hotwords)
        self._count_hotwords()

        self.calibrate = QPushButton(self.t["calibrate"])
        self.calibrate.clicked.connect(self._calibrate_wake)
        self.calibrate_note = QLabel(self.t["calibrate_hint"])
        self.calibrate_note.setObjectName("meta")
        self.calibrate_note.setWordWrap(True)
        form.addRow(self.calibrate, self.calibrate_note)

        self._model_changed()
        return page

    def _models_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [self.t["col_model"], self.t["col_size"], self.t["col_licence"], self.t["col_disk"]]
        )
        self.table.horizontalHeader().setFont(
            theme.content_font(self.t["col_model"], 11, QFont.Weight.DemiBold)
        )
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
        self.download_button = QPushButton(self.t["download"])
        self.download_button.clicked.connect(self._download_selected)
        self.remove_button = QPushButton(self.t["remove"])
        self.remove_button.clicked.connect(self._remove_selected)
        open_folder = QPushButton(self.t["open_folder"])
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

        note = QLabel(self.t["models_note"])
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
        self.mic.addItem(self.t["system_default"], "default")
        for name in self._microphones():
            self.mic.addItem(name, name)
        self._select(self.mic, self.values.mic)
        form.addRow(self._label(self.t["microphone"]), self.mic)

        camera_row = QWidget()
        camera_layout = QHBoxLayout(camera_row)
        camera_layout.setContentsMargins(0, 0, 0, 0)
        self.camera = QComboBox()
        self.camera.setEditable(True)
        for index in range(4):
            self.camera.addItem(self.t.fill("camera_n", index=index), str(index))
        self._select(self.camera, self.values.camera)
        browse = QPushButton(self.t["file"])
        browse.clicked.connect(self._pick_camera_file)
        camera_layout.addWidget(self.camera, 1)
        camera_layout.addWidget(browse)
        form.addRow(self._label(self.t["camera"]), camera_row)

        folder_row = QWidget()
        folder_layout = QHBoxLayout(folder_row)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        self.models_dir = QLineEdit(self.values.models_dir or str(self.settings.models_dir))
        open_folder = QPushButton(self.t["open"])
        open_folder.clicked.connect(self._open_models_dir)
        folder_layout.addWidget(self.models_dir, 1)
        folder_layout.addWidget(open_folder)
        form.addRow(self._label(self.t["models_folder"]), folder_row)
        return page

    def _remote_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        notice = QLabel(self.t.notice)
        notice.setWordWrap(True)
        notice.setStyleSheet(f"color: {theme.WARN.name()};")
        notice.setFont(theme.content_font(self.t.notice, 11))
        layout.addWidget(notice)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        existing = self._secrets.get("openai")
        self.base_url = QLineEdit(existing.base_url if existing else "")
        self.base_url.setPlaceholderText("https://api.example.com/v1")
        self.remote_model = QLineEdit(existing.model if existing else "")
        self.remote_model.setPlaceholderText(self.t["model_placeholder"])
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText(
            self.t.fill("stored", mask=mask(existing.key))
            if existing and existing.key
            else self.t["paste_key"]
        )
        self.remote_test = QPushButton(self.t["test"])
        self.remote_test.clicked.connect(self._test_remote)
        key_row = QWidget()
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.addWidget(self.api_key, 1)
        key_layout.addWidget(self.remote_test)
        form.addRow(self._label(self.t["base_url"]), self.base_url)
        form.addRow(self._label(self.t["model"]), self.remote_model)
        form.addRow(self._label(self.t["key"]), key_row)
        layout.addLayout(form)

        self.remote_ears = QCheckBox(self.t["remote_ears"])
        self.remote_ears.setChecked(self.values.remote_ears)
        self.remote_eyes = QCheckBox(self.t["remote_eyes"])
        self.remote_eyes.setChecked(self.values.remote_eyes)
        layout.addWidget(self.remote_ears)
        layout.addWidget(self.remote_eyes)

        self.remote_note = QLabel(self.t["no_key"])
        self.remote_note.setObjectName("meta")
        self.remote_note.setWordWrap(True)
        layout.addWidget(self.remote_note)
        layout.addStretch(1)
        return page

    # -- helpers ---------------------------------------------------------

    def _count_hotwords(self) -> None:
        lines = [line for line in self.hotwords.toPlainText().splitlines() if line.strip()]
        visible = 12
        more = "" if len(lines) <= visible else self.t["hotwords_scrolls"]
        self._note(self.hotwords_count, self.t.fill("hotwords_count", count=len(lines)) + more)

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(theme.content_font(text, 13, QFont.Weight.DemiBold))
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
            where = self.t["ready"] if present else self.t["not_downloaded"]
            if present and choice.engine == "whisper" and not (self._model_dir() / choice.filename).exists():
                where = self.t["ready_in_cache"]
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
            self._note(
                self.download_note,
                self.t.fill("already_here", name=name, path=self._model_dir() / choice.filename),
            )
            return
        if not choice.url:
            self._note(self.download_note, self.t.fill("from_whisper", name=name))
            return
        self._note(self.download_note, self.t.fill("fetching", name=name))
        self._worker = DownloadWorker(choice, self._model_dir())
        self._worker.progress.connect(
            lambda pct, detail: self._note(
                self.download_note, self.t.fill("fetching_pct", name=name, pct=pct, detail=detail)
            )
        )
        self._worker.finished_ok.connect(
            lambda path: (
                self._note(self.download_note, self.t.fill("is_here", name=name, path=path)),
                self._fill_table(),
            )
        )
        self._worker.failed.connect(
            lambda message: self._note(
                self.download_note, self.t.fill("fetching_pct", name=name, pct="!", detail=message)
            )
        )
        self._worker.start()

    def _remove_selected(self) -> None:
        name = self._selected_model()
        choice = engines.CATALOG[name]
        target = self._model_dir() / choice.filename
        if not target.exists():
            self._note(self.download_note, self.t.fill("not_on_machine", name=name))
            return
        try:
            target.unlink()
            self._note(self.download_note, self.t.fill("removed", path=target))
        except Exception as exc:
            self._note(self.download_note, self.t.fill("could_not_remove", path=target, error=exc))
        self._fill_table()

    def _model_changed(self) -> None:
        choice = engines.CATALOG[self.model.currentData()]
        ok, detail = engines.engine_available(choice.engine)
        # The catalogue's own note stays in the catalogue's words: it is a fact
        # about the model, not a sentence the interface is saying.
        self._note(
            self.model_note,
            f"{engines.model_note(choice, self.t.lang)}  ·  {choice.size_mb} MB  ·  {choice.licence}"
            + ("" if self._model_present(choice) else f"  ·  {self.t['fetched_on_first_use']}"),
        )
        about = {
            "auto": self.t["engine_auto"],
            "whisper": self.t["engine_whisper"],
            "midad": self.t["engine_midad"],
        }.get(self.engine.currentData() or "", "")
        status = (self.t["engine_ready"] if ok else self.t["engine_missing"]) + detail
        self._note(self.engine_note, f"{about}  ·  {status}" if about else status)
        if choice.engine == "midad":
            self._select(self.engine, "midad")
        elif self.engine.currentData() == "midad":
            self._select(self.engine, "auto")

    def _calibrate_wake(self) -> None:
        """His own recording, measured in the app, so a recalibration needs nobody."""
        path, _ = QFileDialog.getOpenFileName(
            self, self.t["calibrate_audio"], "", self.t["calibrate_audio_filter"]
        )
        if not path:
            return
        self._note(self.calibrate_note, self.t["calibrating"])
        self._calibrate_worker = CalibrateWorker(
            Path(path), self.settings.models_dir, self.settings.home, self.t.lang
        )
        self._calibrate_worker.finished_ok.connect(self._calibrated)
        self._calibrate_worker.failed.connect(
            lambda message: self._note(self.calibrate_note, self.t.fill("calibrate_failed", error=message))
        )
        self._calibrate_worker.start()

    def _calibrated(self, report) -> None:
        key = "calibrated" if report.clean else "calibrated_badly"
        self._note(
            self.calibrate_note,
            self.t.fill(
                key,
                caught=report.caught,
                total=report.total_names,
                false=report.false_wakes,
                others=report.total_others,
                threshold=report.threshold,
                worst=round(report.worst_name, 2),
                nearest=round(report.nearest_other, 2),
            ),
        )

    def _microphones(self) -> list[str]:
        try:
            import sounddevice as sd

            return [device["name"] for device in sd.query_devices() if device.get("max_input_channels", 0) > 0]
        except Exception:
            return []

    def _pick_camera_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self.t["camera_file"], "", self.t["video_files"])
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
            self._note(self.remote_note, self.t["no_key_yet"])
            return
        self._note(self.remote_note, self.t["sending"])
        result = RemoteModel(secret).test()
        # The provider's own answer stays in the provider's words: a translation
        # of an error he might paste into a support thread helps nobody.
        self._note(self.remote_note, result.detail)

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
