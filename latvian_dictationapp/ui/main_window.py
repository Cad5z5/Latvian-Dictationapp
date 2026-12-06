"""Main window and tray icon."""
from __future__ import annotations

import datetime as dt
import logging
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QFont, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from latvian_dictationapp import APP_NAME, __version__, config, wordlist
from latvian_dictationapp.audio import Recorder
from latvian_dictationapp.controller import Controller
from latvian_dictationapp.desktop import GlobalHotkey, PushToTalk, is_wayland, send_paste
from latvian_dictationapp.ui.dialogs import SelfTestDialog, SettingsDialog, VocabularyDialog
from latvian_dictationapp.ui.editor import DictationEditor
from latvian_dictationapp.ui.icons import mic_icon
from latvian_dictationapp.ui.widgets import LevelMeter, RecentPanel, RememberBar

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    hotkey_pressed = Signal()
    ptt_down = Signal()
    ptt_up = Signal()

    def __init__(self, ctl: Controller) -> None:
        super().__init__()
        self.ctl = ctl
        self.s = ctl.settings
        self._quitting = False
        self._tray_hint_shown = False
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setWindowIcon(mic_icon())
        self.resize(820, 560)

        # ---------------------------------------------------------- widgets
        self.rec_btn = QPushButton()
        self.rec_btn.setMinimumHeight(44)
        self.rec_btn.setCheckable(True)
        self.rec_btn.clicked.connect(lambda: self.ctl.toggle(external=False, source="button"))
        self.copy_btn = QPushButton("Kopēt")
        self.copy_btn.setToolTip("Kopēt visu tekstu (vai iezīmēto) starpliktuvē  (Ctrl+Shift+C)")
        self.copy_btn.clicked.connect(self.copy_text)
        self.insert_btn = QPushButton("Ievietot")
        self.insert_btn.setToolTip("Ievietot tekstu iepriekš aktīvajā programmā  (Ctrl+Enter)")
        self.insert_btn.clicked.connect(self.insert_text)
        self.clear_btn = QPushButton("Jauns diktāts")
        self.clear_btn.setToolTip("Saglabāt pašreizējo tekstu vēsturē un sākt no jauna")
        self.clear_btn.clicked.connect(self.new_dictation)
        self.recent_btn = QPushButton("Pēdējie")
        self.recent_btn.setCheckable(True)
        self.recent_btn.setToolTip("Rādīt pēdējos un saglabātos diktātus")
        for b in (self.copy_btn, self.insert_btn, self.clear_btn, self.recent_btn):
            b.setMinimumHeight(44)

        top = QHBoxLayout()
        top.addWidget(self.rec_btn, 2)
        top.addWidget(self.copy_btn, 1)
        top.addWidget(self.insert_btn, 1)
        top.addWidget(self.clear_btn, 1)
        top.addWidget(self.recent_btn, 1)

        self.meter = LevelMeter()
        self.meter.setVisible(self.s.show_level_meter)
        self.meter.too_noisy.connect(lambda: self.statusBar().showMessage(
            "Telpā daudz fona trokšņa – aizveriet logu/durvis vai ieslēdziet stiprāku trokšņu slāpēšanu "
            "(Iestatījumi).", 8000))
        self.meter.too_quiet.connect(lambda: self.statusBar().showMessage(
            "Mikrofons par klusu – runājiet tuvāk mikrofonam vai palieliniet tā skaļumu.", 8000))

        self.remember = RememberBar()
        self.remember.remember_correction.connect(self._remember_correction)
        self.remember.add_word.connect(self._remember_word)

        self.editor = DictationEditor()
        self.editor.set_marks_visible(self.s.confidence_highlight)
        self.editor.replaced_by_typing.connect(self._offer_remember)
        f = QFont()
        f.setPointSize(13)
        self.editor.setFont(f)
        self.editor.setPlaceholderText(
            "Spiediet „Ierakstīt” vai Ctrl+Alt+Space un diktējiet.\n\n"
            "Balss komandas: „punkts”, „komats”, „jauna rindiņa”, „jauna rindkopa”, „kols”,\n"
            "„jautājuma zīme”, „dzēst pēdējo vārdu”, „dzēst pēdējo teikumu”, „atsaukt”.\n\n"
            "Lai diktētu teksta vidū, noklikšķiniet tur un spiediet „Ierakstīt”. "
            "Lai aizstātu vārdu, iezīmējiet to un diktējiet vai ierakstiet pareizo.")
        self.editor.textChanged.connect(self._editor_changed)
        self._updating = False

        self.recent = RecentPanel()
        self.recent.open_item.connect(self._open_recent)
        self.recent.pin_item.connect(self._pin_recent)
        self.recent.delete_item.connect(self._delete_recent)
        self.recent.clear_all.connect(self._clear_recent)
        self.recent.setVisible(self.s.show_recent_panel)
        self.recent_btn.setChecked(self.s.show_recent_panel)
        self.recent_btn.toggled.connect(self.set_recent_visible)

        left = QWidget()
        llay = QVBoxLayout(left)
        llay.setContentsMargins(0, 0, 0, 0)
        llay.addWidget(self.remember)
        llay.addWidget(self.editor, 1)
        self.split = QSplitter(Qt.Horizontal)
        self.split.addWidget(left)
        self.split.addWidget(self.recent)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 1)
        self.split.setChildrenCollapsible(False)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addLayout(top)
        lay.addWidget(self.meter)
        lay.addWidget(self.split, 1)
        self.setCentralWidget(central)

        self.engine_lbl = QLabel("Startē…")
        self.busy_lbl = QLabel("")
        self.statusBar().addWidget(self.engine_lbl, 1)
        self.statusBar().addPermanentWidget(self.busy_lbl)
        self.quality_lbl = QLabel("")
        self.quality_lbl.setToolTip("Mikrofona skaņas kvalitāte ierakstot")
        self.statusBar().addPermanentWidget(self.quality_lbl)
        self.meter.quality.connect(self.quality_lbl.setText)

        # ---------------------------------------------------------- menus
        m = self.menuBar().addMenu("&Fails")
        self._act(m, "Pēdējie diktāti", self.show_history)
        m.addSeparator()
        self._act(m, "Iziet", self.quit, QKeySequence.Quit)
        m = self.menuBar().addMenu("&Skats")
        self.view_meter = self._toggle(m, "Mikrofona skaļuma josla", self.s.show_level_meter, self.set_meter_visible)
        self.view_marks = self._toggle(m, "Iezīmēt neskaidros vārdus (dzeltens / sarkans)",
                                       self.s.confidence_highlight, self.set_marks_visible)
        self.view_recent = self._toggle(m, "Pēdējie diktāti", self.s.show_recent_panel, self.set_recent_visible)
        m = self.menuBar().addMenu("&Rīki")
        self._act(m, "Medicīniskā vārdnīca (mani vārdi un labojumi)…", self.edit_vocabulary)
        self._act(m, "Iestatījumi…", self.edit_settings)
        m = self.menuBar().addMenu("&Palīdzība")
        self._act(m, "Sistēmas pārbaude (ātrums un atmiņa)…", self.run_selftest)
        self._act(m, "Saglabāt diagnostiku (pēdējais ieraksts un žurnāls)…", self.save_diagnostics)
        self._act(m, "Par programmu", self.about)
        self._act(self, "", self.copy_text, "Ctrl+Shift+C")
        self._act(self, "", self.insert_text, "Ctrl+Return")
        self._act(self, "", lambda: self.ctl.toggle(False, source="F9"), "F9")

        # ---------------------------------------------------------- tray
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(mic_icon(), self)
            menu = QMenu()
            self.tray_rec = menu.addAction("Ierakstīt", lambda: self.ctl.toggle(external=False, source="tray"))
            menu.addAction("Rādīt logu", self.show_normal)
            menu.addSeparator()
            menu.addAction("Iziet", self.quit)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(
                lambda r: self.show_normal() if r == QSystemTrayIcon.Trigger else None)
            self.tray.setToolTip(APP_NAME)
            self.tray.show()

        # ---------------------------------------------------------- wiring
        ctl.engine_state.connect(self._engine_state)
        ctl.model_missing.connect(self._ask_for_model)
        ctl.recording_changed.connect(self._recording_changed)
        ctl.text_changed.connect(self._set_text)
        ctl.busy_changed.connect(self._busy)
        ctl.level.connect(self.meter.set_level)
        ctl.marks_added.connect(self.editor.add_marks)
        ctl.correction_offer.connect(self._offer_remember)
        ctl.history_changed.connect(self._refresh_recent)
        ctl.selection_provider = lambda: (self.editor.textCursor().selectionStart(),
                                          self.editor.textCursor().selectionEnd())
        self._refresh_recent()
        ctl.error.connect(self._error)
        ctl.session_done.connect(self._session_done)
        self.hotkey_pressed.connect(self._on_hotkey)
        self._recording_changed(False)

        self.hotkey = GlobalHotkey(self.s.hotkey, self.hotkey_pressed.emit)
        if not self.hotkey.start():
            log.info("hotkey: %s", self.hotkey.error)
        self.ptt_down.connect(self._on_ptt_down)
        self.ptt_up.connect(self._on_ptt_up)
        self.ptt = PushToTalk(self.s.push_to_talk_key, self.ptt_down.emit, self.ptt_up.emit)
        if self.s.push_to_talk_key and not self.ptt.start():
            log.info("push-to-talk: %s", self.ptt.error)
        if self.s.window_geometry:
            self.restoreGeometry(QByteArray.fromBase64(self.s.window_geometry.encode()))

    def _toggle(self, menu, text, on, slot) -> QAction:
        a = QAction(text, self)
        a.setCheckable(True)
        a.setChecked(on)
        a.toggled.connect(slot)
        menu.addAction(a)
        return a

    def _act(self, parent, text, slot, shortcut=None) -> QAction:
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.triggered.connect(slot)
        if hasattr(parent, "addAction"):
            parent.addAction(a)
        return a

    # ---------------------------------------------------------- engine/recording state
    def _engine_state(self, msg: str, ready: bool) -> None:
        self.engine_lbl.setText(msg)
        self.engine_lbl.setStyleSheet("" if ready or "Ielādē" in msg else "color:#c62828;")

    def _ask_for_model(self) -> None:
        r = QMessageBox.question(
            self, "Runas modelis nav atrasts",
            "Runas modeļa fails nav atrasts.\n\nJa esat to lejupielādējis (ggml-model-q8_0.bin, apmēram 1,7 GB), "
            "nospiediet „Jā” un izvēlieties to. Programma to nokopēs un turpmāk izmantos.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            return
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "Izvēlieties runas modeli", "",
                                              "Whisper modelis (ggml-model-*.bin);;Visi faili (*)")
        if not path:
            return
        from pathlib import Path
        src = Path(path)
        if src.stat().st_size < 500 * 2**20:
            QMessageBox.warning(self, "Nepareizs fails", "Šis fails ir par mazu, lai būtu runas modelis.")
            return
        self.engine_lbl.setText("Kopē modeli…")
        QApplication.processEvents()
        try:
            self.ctl.import_model(src)
        except OSError as e:
            QMessageBox.warning(self, "Kļūda", f"Neizdevās nokopēt modeli: {e}")
            return
        self.ctl.start_engine()

    def _recording_changed(self, on: bool) -> None:
        self.meter.reset()
        if on:
            self.remember.hide()
        self.rec_btn.setChecked(on)
        self.rec_btn.setText("■  Apturēt" if on else "●  Ierakstīt")
        self.rec_btn.setStyleSheet("background:#c62828;color:white;font-weight:bold;" if on
                                   else "font-weight:bold;")
        icon = mic_icon(on)
        self.setWindowIcon(icon)
        if self.tray:
            self.tray.setIcon(icon)
            self.tray_rec.setText("Apturēt" if on else "Ierakstīt")
            self.tray.setToolTip(f"{APP_NAME} – {'ieraksta' if on else 'gatavs'}")

    def _busy(self, n: int) -> None:
        self.busy_lbl.setText(f"Apstrādā… ({n})" if n else "")

    def _error(self, msg: str) -> None:
        self.statusBar().showMessage(msg, 8000)
        if self.tray and not self.isVisible():
            self.tray.showMessage(APP_NAME, msg, QSystemTrayIcon.Warning, 5000)

    # ---------------------------------------------------------- text
    def _set_text(self, text: str) -> None:
        if not text:
            self.editor.clear_marks()
        if self.editor.toPlainText() == text:
            return
        self._updating = True
        try:
            # only the changed part is replaced: cursor, scroll position and tints stay
            self.editor.apply_text(text, self.ctl.cursor)
        finally:
            self._updating = False

    def _editor_changed(self) -> None:
        if not self._updating:
            self.ctl.user_edited(self.editor.toPlainText(), self.editor.textCursor().position())

    def _selected_or_all(self) -> str:
        cur = self.editor.textCursor()
        return cur.selectedText().replace(" ", "\n") if cur.hasSelection() else self.editor.toPlainText()

    def copy_text(self) -> None:
        QGuiApplication.clipboard().setText(self._selected_or_all())
        self.statusBar().showMessage("Teksts nokopēts starpliktuvē.", 3000)

    def insert_text(self) -> None:
        """Hide our window so the previous app gets focus again, then paste."""
        text = self._selected_or_all()
        if not text.strip():
            return
        self._paste_into_focused(text, hide_first=True)

    def _paste_into_focused(self, text: str, hide_first: bool) -> None:
        cb = QGuiApplication.clipboard()
        old = cb.text() if self.s.restore_clipboard else None
        cb.setText(text)
        if hide_first:
            self.showMinimized()

        def do_paste() -> None:
            ok = send_paste()
            if not ok:
                msg = "Teksts ir starpliktuvē – ielīmējiet ar Ctrl+V."
                if self.tray:
                    self.tray.showMessage(APP_NAME, msg, QSystemTrayIcon.Information, 4000)
                self.statusBar().showMessage(msg, 6000)
                return
            if old is not None:
                QTimer.singleShot(800, lambda: cb.setText(old))

        QTimer.singleShot(450 if hide_first else 150, do_paste)

    def new_dictation(self) -> None:
        if self.ctl.recording:
            self.ctl.stop("new dictation")
        self.ctl.clear()
        self.editor.clear_marks()
        self.remember.hide()
        self.editor.setFocus()

    # ---------------------------------------------------------- view switches
    def set_meter_visible(self, on: bool) -> None:
        self.s.show_level_meter = on
        self.meter.setVisible(on)
        self.view_meter.setChecked(on)
        self.s.save()

    def set_marks_visible(self, on: bool) -> None:
        self.s.confidence_highlight = on
        self.editor.set_marks_visible(on)
        self.view_marks.setChecked(on)
        self.s.save()

    def set_recent_visible(self, on: bool) -> None:
        self.s.show_recent_panel = on
        self.recent.setVisible(on)
        self.recent_btn.setChecked(on)
        self.view_recent.setChecked(on)
        self.s.save()

    # ---------------------------------------------------------- recent dictations
    def _refresh_recent(self) -> None:
        j = self.ctl.journal
        self.recent.set_items(j.items(pinned=False), j.items(pinned=True))

    def _open_recent(self, item_id: int) -> None:
        self.remember.hide()
        self.editor.clear_marks()
        if self.ctl.open_item(item_id):
            self.statusBar().showMessage("Diktāts atvērts – varat turpināt diktēt.", 4000)
            self.editor.setFocus()

    def _pin_recent(self, item_id: int, pinned: bool) -> None:
        self.ctl.journal.set_pinned(item_id, pinned)
        self._refresh_recent()

    def _delete_recent(self, item_id: int) -> None:
        item = self.ctl.journal.get(item_id)
        if item and item.pinned and QMessageBox.question(
                self, "Dzēst diktātu?", "Dzēst šo saglabāto diktātu? To nevarēs atjaunot.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.ctl.journal.delete_item(item_id)
        self._refresh_recent()

    def _clear_recent(self) -> None:
        if QMessageBox.question(
                self, "Dzēst visus diktātus?",
                "Neatgriezeniski dzēst visus pēdējos un saglabātos diktātus no šī datora?\n\n"
                "Pašreizējais teksts redaktorā netiek dzēsts.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.ctl.journal.clear_history()
        self._refresh_recent()
        self.statusBar().showMessage("Visi diktāti izdzēsti.", 4000)

    # ---------------------------------------------------------- "Remember this?"
    def _offer_remember(self, old: str, new: str) -> None:
        known = {t.lower() for _, t in self.ctl.vocab}
        offer = wordlist.correction_offer(old, new, known)
        if offer is not None and not self.ctl.recording:
            self.remember.offer(offer.wrong, offer.right, offer.correction)

    def _remember_correction(self, wrong: str, right: str) -> None:
        wordlist.add_correction(self.ctl.corr_path, wrong, right)
        self.ctl.reload_text_rules()
        self.statusBar().showMessage(f"Labojums saglabāts: „{wrong}” → „{right}”.", 5000)

    def _remember_word(self, word: str) -> None:
        added = wordlist.add_term(self.ctl.vocab_path, word)
        self.ctl.reload_text_rules()
        self.statusBar().showMessage(f"„{word}” pievienots jūsu vārdnīcai." if added else
                                     f"„{word}” jau ir jūsu vārdnīcā.", 5000)

    # ---------------------------------------------------------- hotkey
    def _on_hotkey(self) -> None:
        external = not self.isActiveWindow()
        if self.ctl.recording:
            self.ctl.stop("hotkey")
        else:
            self.ctl.start(external=external, source="hotkey")
            if external and self.tray:
                self.tray.showMessage(APP_NAME, "Ieraksta… (Ctrl+Alt+Space – apturēt)",
                                      QSystemTrayIcon.Information, 1500)

    def _on_ptt_down(self) -> None:
        if not self.ctl.recording:
            self.ctl.start(external=not self.isActiveWindow(), source="push-to-talk")

    def _on_ptt_up(self) -> None:
        if self.ctl.recording:
            self.ctl.stop("push-to-talk")

    def toggle_from_cli(self) -> None:
        self._on_hotkey()

    def _session_done(self, added: str, external: bool) -> None:
        if external and added and self.s.insert_on_hotkey_stop:
            self._paste_into_focused(added, hide_first=False)

    # ---------------------------------------------------------- dialogs
    def edit_vocabulary(self) -> None:
        d = VocabularyDialog(self.ctl.vocab_path, self.ctl.corr_path, self.ctl.cmd_path,
                             self.ctl.templates_path, self)
        if d.exec():
            self.ctl.reload_text_rules()
            self.statusBar().showMessage("Vārdnīca saglabāta.", 3000)

    def edit_settings(self) -> None:
        try:
            devices = Recorder.input_devices()
        except Exception:  # noqa: BLE001
            devices = []
        d = SettingsDialog(self.s, devices, self, open_words=self.edit_vocabulary)
        if d.exec():
            restart, rules = d.apply()
            self.set_meter_visible(self.s.show_level_meter)
            self.set_marks_visible(self.s.confidence_highlight)
            self.ctl.apply_history_settings()
            if rules:
                self.ctl.reload_text_rules()
            self.ctl.apply_audio_settings()
            if restart:
                if self.ctl.recording:
                    self.ctl.stop("settings changed")
                self.ctl.start_engine()

    def run_selftest(self) -> None:
        SelfTestDialog(self.ctl, self).exec()
        if not self.ctl.engine_ready and not (self.ctl.engine and self.ctl.engine.running):
            self.ctl.start_engine()  # the check stopped the app's engine to measure on its own

    def save_diagnostics(self) -> None:
        import time

        from PySide6.QtCore import QStandardPaths
        desk = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation) or str(config.user_dir())
        dest = Path(desk) / f"{APP_NAME}-diagnostika-{time.strftime('%Y%m%d-%H%M')}.zip"
        if self.ctl.recording:
            self.ctl.stop("diagnostics")
        try:
            self.ctl.save_diagnostics(dest)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Neizdevās saglabāt diagnostiku: {e}")
            return
        QMessageBox.information(
            self, APP_NAME,
            f"Diagnostika saglabāta uz darbvirsmas:\n{dest.name}\n\nTajā ir pēdējais ieraksts (balss), tā teksts un "
            "programmas žurnāls. Nosūtiet šo failu programmas nodevējam. Ja ierakstā bija pacienta dati, "
            "sūtiet tikai drošā veidā vai ierakstiet testa tekstu no jauna.")

    def show_history(self) -> None:
        self.set_recent_visible(True)

    def about(self) -> None:
        QMessageBox.about(self, APP_NAME, (
            f"<b>{APP_NAME}</b> {__version__}<br>Bezsaistes latviešu valodas diktēšana mediķiem.<br><br>"
            "Runas modelis: AiLab (LU MII) whisper-large-v3-lv-late-cv19, Apache 2.0.<br>"
            "Atpazīšana: whisper.cpp (MIT). Saskarne: Qt for Python (LGPLv3).<br>"
            "Programma nesūta datus internetā.<br><br>"
            f"Lietotāja dati: {config.user_dir()}"))

    # ---------------------------------------------------------- recovery
    def offer_recovery(self) -> None:
        items = self.ctl.unfinished()
        for item in items:
            when = dt.datetime.fromtimestamp(item.started).strftime("%d.%m.%Y %H:%M")
            extra = f"\n\n{len(item.pending_audio)} neapstrādāti audio fragmenti tiks atpazīti." \
                if item.pending_audio else ""
            preview = item.text[:300] + ("…" if len(item.text) > 300 else "")
            r = QMessageBox.question(
                self, "Atjaunot diktātu?",
                f"Atrasts nepabeigts diktāts ({when}), iespējams pēc avārijas.{extra}\n\n{preview}\n\nAtjaunot?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                if self.ctl.session_id is not None and self.ctl.session_id != item.id:
                    self.ctl.clear()
                self.ctl.recover(item)
            else:
                self.ctl.discard(item)

    # ---------------------------------------------------------- window
    def show_normal(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e) -> None:
        if self.tray and not self._quitting:
            e.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                hint = "Programma darbojas fonā. Ctrl+Alt+Space – diktēt." if not is_wayland() else \
                    "Programma darbojas fonā."
                self.tray.showMessage(APP_NAME, hint, QSystemTrayIcon.Information, 3000)
            return
        self._shutdown()
        e.accept()

    def quit(self) -> None:
        self._quitting = True
        self._shutdown()
        QApplication.quit()

    def _shutdown(self) -> None:
        if getattr(self, "_shut", False):
            return
        self._shut = True
        self.s.window_geometry = bytes(self.saveGeometry().toBase64()).decode()
        self.s.save()
        self.hotkey.stop()
        self.ptt.stop()
        self.ctl.shutdown()
        if self.tray:
            self.tray.hide()
