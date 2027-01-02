"""One window, three senses, and nothing that needs the internet."""

from __future__ import annotations

import time

import sys

from PySide6.QtCore import QThread, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_NAME, APP_NAME_AR, Settings
from ..settings_store import SettingsStore
from ..screen import reader
from . import theme
from .panes import RoomPane, ScreenPane, TranscriptPane
from .strings import Text
from .workers import EarsWorker, FrameWorker, Mouth, RoomWorker, ScreenWorker


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings, text: Text, autostart: bool = True, store: SettingsStore | None = None):
        super().__init__()
        self.settings = settings
        self.text = text
        self.store = store
        self.setWindowTitle(f"{APP_NAME} · {APP_NAME_AR}")
        self.resize(1320, 820)
        self.setMinimumSize(980, 640)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 16, 18, 12)
        layout.setSpacing(12)
        layout.addLayout(self._build_header())

        self.transcript = TranscriptPane(text)
        self.screen = ScreenPane(text)
        self.room = RoomPane(text)

        right = QSplitter(Qt.Orientation.Vertical)
        right.setChildrenCollapsible(False)
        right.setHandleWidth(12)
        right.addWidget(self.screen)
        right.addWidget(self.room)
        right.setSizes([380, 380])

        columns = QSplitter(Qt.Orientation.Horizontal)
        columns.setChildrenCollapsible(False)
        columns.setHandleWidth(12)
        columns.addWidget(self.transcript)
        columns.addWidget(right)
        columns.setSizes([560, 700])
        layout.addWidget(columns, 1)
        layout.addLayout(self._build_actions())
        layout.addLayout(self._build_footer())
        self.setCentralWidget(root)

        self.room.ask.clicked.connect(self.describe_frame)
        self.room.ask.setVisible(bool(self.settings.remote_eyes))

        self._threads: list[QThread] = []
        self._workers = []
        self._mouth = None
        if autostart:
            self._start_senses()

    # -- chrome -----------------------------------------------------------

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(10)
        name = QLabel(APP_NAME)
        name.setFont(theme.latin_font(24, QFont.Weight.Bold))
        arabic = QLabel(APP_NAME_AR)
        arabic.setFont(theme.arabic_font(24, QFont.Weight.DemiBold))
        arabic.setStyleSheet(f"color: {theme.ACCENT.name()};")
        tagline = QLabel("ears · eyes · your machine")
        tagline.setObjectName("meta")
        tagline.setFont(theme.latin_font(12))
        header.addWidget(name)
        header.addWidget(arabic)
        header.addSpacing(6)
        header.addWidget(tagline)
        header.addStretch(1)
        self._settings_button = QPushButton(self.text["settings"])
        self._settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_button.clicked.connect(self.open_settings)
        self._settings_button.setFont(theme.content_font(self.text["settings"], 12))
        self._settings_button.setStyleSheet(
            f"QPushButton {{ background: #141a22; color: {theme.TEXT.name()}; border: 1px solid {theme.LINE.name()};"
            " border-radius: 8px; padding: 5px 12px; }"
            f"QPushButton:hover {{ border-color: {theme.ACCENT.name()}; }}"
        )
        header.addWidget(self._settings_button)
        local = QLabel(f"● {self.text['local']}")
        local.setFont(theme.content_font(self.text["local"], 11, QFont.Weight.DemiBold))
        local.setStyleSheet(f"color: {theme.ACCENT.name()};")
        header.addWidget(local)
        return header

    def _build_actions(self) -> QHBoxLayout:
        """The five things it can do, typed in his words, with approval in front."""
        row = QHBoxLayout()
        row.setSpacing(8)
        self._action_input = QLineEdit()
        # The verbs themselves stay English, because that is what the parser
        # understands; the hint around them is in his language.
        self._action_input.setPlaceholderText(self.text["action_placeholder"])
        self._action_input.setFont(theme.latin_font(12))
        self._action_input.setStyleSheet(
            f"QLineEdit {{ background: #0f141c; border: 1px solid {theme.LINE.name()}; border-radius: 8px;"
            " padding: 7px 10px; }"
            f"QLineEdit:focus {{ border-color: {theme.ACCENT.name()}; }}"
        )
        self._action_input.returnPressed.connect(self.run_action)
        self._action_button = QPushButton(self.text["do_it"])
        self._action_button.setFont(theme.content_font(self.text["do_it"], 12, QFont.Weight.DemiBold))
        self._action_button.clicked.connect(self.run_action)
        self._action_button.setStyleSheet(
            f"QPushButton {{ background: #0d2b28; color: {theme.ACCENT.name()}; border: 1px solid {theme.ACCENT_DIM.name()};"
            " border-radius: 8px; padding: 7px 16px; }"
        )
        self._action_note = QLabel("")
        self._action_note.setObjectName("meta")
        self._action_note.setFont(theme.text_font(self.text.lang, 11))
        row.addWidget(self._action_input, 1)
        row.addWidget(self._action_button)
        row.addWidget(self._action_note, 2)
        return row

    def _ask_approval(self, plan) -> bool:
        from .approval_dialog import ApprovalDialog

        dialog = ApprovalDialog(plan, self, self.text.lang)
        return bool(dialog.exec())

    def run_action(self) -> None:
        """One action at a time, checked afterwards, never guessed."""
        from ..actions import Actor, Approval, WindowsDriver, parse

        from . import approval_text

        action = parse(self._action_input.text())
        if action is None:
            self._action_note.setText(
                "I understand five things: focus <window>, open <app>, read, click <control>, type <text>."
            )
            return
        if sys.platform != "win32":
            self._action_note.setText("Acting on the PC needs Windows; this machine can only watch.")
            return
        actor = Actor(WindowsDriver(), Approval(self._ask_approval))
        result = actor.run(action)
        sentence = approval_text.outcome(self.text.lang, result, actor.last_plan)
        self._action_note.setText(sentence)
        # The voice says the same sentence it shows: a done, or a could-not-find
        # that names the window it looked in. A safe action runs without asking
        # and still gets said, because silence would leave him wondering.
        spoken = approval_text.speakable(self.text.lang, result, actor.last_plan)
        if spoken and self._mouth is not None:
            self._mouth.say(spoken)

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        self._footer = QLabel(
            f"{self.settings.mic} · {self.settings.camera} · whisper-{self.settings.asr_model} · "
            f"screen: {reader.backend_name()}"
        )
        self._footer.setObjectName("meta")
        self._footer.setFont(theme.latin_font(11))
        footer.addWidget(self._footer)
        footer.addStretch(1)
        self._clock = QLabel("")
        self._clock.setObjectName("meta")
        self._clock.setFont(theme.mono_font(11))
        footer.addWidget(self._clock)
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(1000)
        self._t0 = __import__("time").monotonic()
        return footer

    def open_settings(self) -> None:
        """Change the model, the language, the devices or the words it hears."""
        from .settings_dialog import SettingsDialog

        if self.store is None:
            return
        dialog = SettingsDialog(self.settings, self.store, self.text, self)
        if dialog.exec():
            self.store.load().apply_to(self.settings)
            self.settings.ensure_dirs()
            self._footer.setText(
                f"{self.settings.mic} · {self.settings.camera} · {self.settings.asr_model} · "
                f"screen: {reader.backend_name()}"
            )
            self._restart_ears()

    def _restart_ears(self) -> None:
        """A new model or language needs new ears, not a relaunch."""
        for index, worker in enumerate(self._workers):
            if isinstance(worker, EarsWorker):
                worker.stop()
                thread = self._threads[index]
                thread.quit()
                thread.wait(4000)
                self._threads.pop(index)
                self._workers.pop(index)
                break
        self.transcript.set_state("listening")
        self._start_ears()

    def _tick(self) -> None:
        import time

        elapsed = int(time.monotonic() - self._t0)
        self._clock.setText(f"{elapsed // 60:02d}:{elapsed % 60:02d}")

    # -- the senses -------------------------------------------------------

    def _spawn(self, worker) -> None:
        thread = QThread(self)

        def start_and_finish() -> None:
            """Run the worker, then end its thread when it returns.

            Without this the thread's event loop starts *after* run() returns,
            and a quit() asked for while run() was still going is dropped - so
            closing the window left a thread running and the process aborted on
            exit with "QThread: Destroyed while thread is still running".
            """
            try:
                worker.run()
            finally:
                thread.quit()

        worker.moveToThread(thread)
        thread.started.connect(start_and_finish)
        thread.start()
        self._threads.append(thread)
        self._workers.append(worker)

    def _start_senses(self) -> None:
        self._start_mouth()
        self._start_ears()

        room = RoomWorker(self.settings)
        room.frame.connect(self.room.set_frame)
        room.stats.connect(self.room.set_stats)
        room.failed.connect(self._on_room_failed)
        self._spawn(room)

        if self.settings.screen != "off":
            screen = ScreenWorker(self.settings)
            screen.snapshot.connect(self.screen.set_snapshot)
            screen.failed.connect(lambda message: self.screen.set_snapshot(_error_snapshot(message)))
            self._spawn(screen)

    def describe_frame(self) -> None:
        """One frame, one question, through the configured vision model."""
        from PySide6.QtCore import QBuffer, QByteArray

        from ..remote import RemoteModel
        from ..secrets import SecretStore

        image = self.room.view._image
        if image is None:
            self.room.answer.setText("no frame yet")
            return
        secret = SecretStore(self.settings.home).get("openai")
        if secret is None or not RemoteModel(secret).configured:
            self.room.answer.setText("no remote model is configured: the frame stays here")
            return
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        data = bytes(QByteArray(buffer.data()))
        self.room.answer.setText("sending one frame to the model...")
        self._frame = FrameWorker(secret, data)
        self._frame.answered.connect(lambda text: self.room.answer.setText(text[:400]))
        self._frame.failed.connect(lambda message: self.room.answer.setText(message[:400]))
        self._frame.start()

    def speak_acknowledgement(self) -> None:
        """It heard its name: say نعم؟ out loud, and show that it did."""
        from ..voice import ACKNOWLEDGEMENT

        language = "ar" if (self.settings.asr_language or "ar").startswith("ar") else "en"
        if self._mouth is not None:
            self._mouth.say(ACKNOWLEDGEMENT[language])

    def _start_mouth(self) -> None:
        """Load the voice in the background, so the first نعم؟ has nothing to wait for."""
        language = "ar" if (self.settings.asr_language or "ar").startswith("ar") else "en"
        mouth = Mouth(self.settings.models_dir, language)
        mouth.ready.connect(lambda seconds: self.transcript.set_state("listening"))
        mouth.spoke.connect(lambda text: self.transcript.set_state("listening"))
        mouth.failed.connect(lambda message: self.transcript.set_state("error"))
        self._mouth = mouth
        self._spawn(mouth)

    def _start_ears(self) -> None:
        ears = EarsWorker(self.settings)
        ears.level.connect(self.transcript.set_level)
        ears.state.connect(self.transcript.set_state)
        ears.partial.connect(self.transcript.set_partial)
        ears.final.connect(self.transcript.add_final)
        ears.revised.connect(self.transcript.replace_last)
        ears.woke.connect(self.speak_acknowledgement)
        ears.failed.connect(self._on_ears_failed)
        self._spawn(ears)

    def _on_ears_failed(self, message: str) -> None:
        self.transcript.set_state("error")
        self.transcript.partial.setText(message)

    def _on_room_failed(self, message: str) -> None:
        self.room.set_note(message)

    def closeEvent(self, event) -> None:  # noqa: N802
        for worker in self._workers:
            try:
                worker.stop()
            except Exception:
                pass
        # A bounded wait, not a generous one: a screen backend call can sit in a
        # D-Bus timeout for twenty seconds, and a window that takes twenty
        # seconds to close reads as a crash. Whatever has not stopped in a
        # second and a half is left to the process exit, which main() handles.
        deadline = time.monotonic() + 1.5
        for thread in self._threads:
            thread.quit()
            left = max(0.0, deadline - time.monotonic())
            thread.wait(int(left * 1000))
        super().closeEvent(event)

    def threads_running(self) -> list[str]:
        """Which worker threads are still alive, by name. For the exit path."""
        return [
            type(worker).__name__
            for worker, thread in zip(self._workers, self._threads)
            if thread.isRunning()
        ]


def _error_snapshot(message: str):
    from ..screen.tree import Snapshot

    return Snapshot(backend="error", note=message)
