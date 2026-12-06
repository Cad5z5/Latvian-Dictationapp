"""Settings, vocabulary and history dialogs (Latvian UI)."""
from __future__ import annotations

import datetime as dt
import json
import threading
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from latvian_dictationapp import config


class SettingsDialog(QDialog):
    def __init__(self, settings: config.Settings, devices: list[str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Iestatījumi")
        self.s = settings
        form = QFormLayout()

        self.model = QComboBox()
        for key, label in (("q8_0", "Precīzs (q8_0, ~2.5 GB VRAM) – ieteicams"),
                           ("q5_0", "Mazāk atmiņas (q5_0, ~2 GB VRAM)")):
            avail = config.find_model(key) is not None
            self.model.addItem(label + ("" if avail else "  [nav instalēts]"), key)
        self.model.setCurrentIndex(max(0, self.model.findData(settings.model)))
        form.addRow("Runas modelis:", self.model)

        self.gpu = QCheckBox("Izmantot videokarti (GPU), ja pieejama")
        self.gpu.setChecked(settings.use_gpu)
        form.addRow("", self.gpu)

        self.threads = QSpinBox()
        self.threads.setRange(0, 32)
        self.threads.setSpecialValueText("automātiski")
        self.threads.setValue(settings.threads)
        form.addRow("CPU pavedieni:", self.threads)

        self.mic = QComboBox()
        self.mic.addItem("Noklusējuma mikrofons", "")
        for d in devices:
            self.mic.addItem(d, d)
        self.mic.setCurrentIndex(max(0, self.mic.findData(settings.input_device)))
        form.addRow("Mikrofons:", self.mic)

        self.punct = QComboBox()
        self.punct.addItem("Automātiskas pieturzīmes + izrunātās", "auto")
        self.punct.addItem("Tikai izrunātās pieturzīmes (\"punkts\", \"komats\")", "spoken")
        self.punct.setCurrentIndex(max(0, self.punct.findData(settings.punctuation_mode)))
        form.addRow("Pieturzīmes:", self.punct)

        self.commands = QCheckBox("Balss komandas ieslēgtas")
        self.commands.setChecked(settings.voice_commands)
        form.addRow("", self.commands)
        self.numbers = QCheckBox("Skaitļus un mērvienības rakstīt ciparos („trīs komats pieci centimetri” → „3,5 cm”)")
        self.numbers.setChecked(settings.numbers_to_digits)
        form.addRow("", self.numbers)

        self.hotkey = QLineEdit(settings.hotkey)
        self.hotkey.setToolTip("pynput formāts, piem. <ctrl>+<alt>+<space> vai <f9>")
        form.addRow("Globālais īsinājumtaustiņš:", self.hotkey)
        self.ptt = QLineEdit(settings.push_to_talk_key)
        self.ptt.setPlaceholderText("izslēgts; piem. <f8> vai kājas pedālis")
        self.ptt.setToolTip("Turiet taustiņu nospiestu, lai diktētu; atlaižot teksts tiek ievietots.")
        form.addRow("Runāt, turot taustiņu:", self.ptt)
        note = QLabel("Piezīme: latviešu tastatūrā Ctrl+Alt = AltGr. Ja AltGr+atstarpe traucē, izvēlieties, "
                      "piem., <f9>. Izmaiņas stāsies spēkā pēc restartēšanas.")
        note.setWordWrap(True)
        form.addRow("", note)

        self.insert = QCheckBox("Pēc diktēšanas ar īsinājumtaustiņu ievietot tekstu aktīvajā programmā")
        self.insert.setChecked(settings.insert_on_hotkey_stop)
        form.addRow("", self.insert)
        self.restore = QCheckBox("Pēc ievietošanas atjaunot iepriekšējo starpliktuves saturu")
        self.restore.setChecked(settings.restore_clipboard)
        form.addRow("", self.restore)

        self.packs: list[tuple[str, QCheckBox]] = []
        for name, path in config.vocab_packs().items():
            cb = QCheckBox(config.pack_title(path))
            cb.setChecked(name in settings.vocab_packs)
            self.packs.append((name, cb))
            form.addRow("Vārdnīcas:" if len(self.packs) == 1 else "", cb)

        self.silence = QSpinBox()
        self.silence.setRange(300, 3000)
        self.silence.setSingleStep(100)
        self.silence.setSuffix(" ms")
        self.silence.setValue(settings.silence_ms)
        form.addRow("Pauze teksta izvadei:", self.silence)
        self.preview = QCheckBox("Rādīt vārdus jau runāšanas laikā (tikai ar GPU)")
        self.preview.setChecked(settings.live_preview)
        form.addRow("", self.preview)
        self.agc = QCheckBox("Automātiski pastiprināt klusu mikrofonu")
        self.agc.setChecked(settings.auto_gain)
        form.addRow("", self.agc)
        self.short = QCheckBox("Garās frāzēs izvadīt tekstu arī pie īsām pauzēm")
        self.short.setToolTip("Ja vārdi tiek pārgriezti uz pusēm, izslēdziet: teksts tiks izvadīts tikai pie "
                              "garākām pauzēm vai ik pēc 20 s.")
        self.short.setChecked(settings.short_pauses)
        form.addRow("", self.short)
        self.keep = QCheckBox("Atcerēties pēdējo ierakstu diagnostikai (tikai šajā datorā)")
        self.keep.setChecked(settings.save_last_recording)
        form.addRow("", self.keep)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(buttons)

    def apply(self) -> tuple[bool, bool]:
        """Write values into settings. Returns (engine_restart_needed, rules_reload_needed)."""
        s = self.s
        old = (s.model, s.use_gpu, s.threads)
        s.model = self.model.currentData()
        s.use_gpu = self.gpu.isChecked()
        s.threads = self.threads.value()
        s.input_device = self.mic.currentData()
        rules_old = (s.punctuation_mode, s.voice_commands, list(s.vocab_packs), s.numbers_to_digits)
        s.numbers_to_digits = self.numbers.isChecked()
        s.punctuation_mode = self.punct.currentData()
        s.voice_commands = self.commands.isChecked()
        s.vocab_packs = [n for n, cb in self.packs if cb.isChecked()]
        s.hotkey = self.hotkey.text().strip() or s.hotkey
        s.push_to_talk_key = self.ptt.text().strip()
        s.insert_on_hotkey_stop = self.insert.isChecked()
        s.restore_clipboard = self.restore.isChecked()
        s.silence_ms = self.silence.value()
        s.live_preview = self.preview.isChecked()
        s.short_pauses = self.short.isChecked()
        s.auto_gain = self.agc.isChecked()
        s.save_last_recording = self.keep.isChecked()
        s.save()
        return old != (s.model, s.use_gpu, s.threads), rules_old != (s.punctuation_mode, s.voice_commands,
                                                                       s.vocab_packs, s.numbers_to_digits)


class VocabularyDialog(QDialog):
    """Edit the medical vocabulary and the correction table."""

    def __init__(self, vocab_path, corr_path, cmd_path, templates_path=None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Medicīniskā vārdnīca")
        self.resize(720, 640)
        self.paths = (vocab_path, corr_path, templates_path)
        mono = QFont("Consolas" if QGuiApplication.platformName() == "windows" else "Monospace")
        tabs = QTabWidget()

        self.vocab = QPlainTextEdit(vocab_path.read_text(encoding="utf-8") if vocab_path.exists() else "")
        self.vocab.setFont(mono)
        w1 = QWidget()
        l1 = QVBoxLayout(w1)
        l1.addWidget(QLabel("Jūsu personīgie termini (papildus iestatījumos izvēlētajām vārdnīcām). Viens termins rindā. Ar * atzīmētie termini tiek doti modelim kā priekšroka "
                            "(vieta ierobežota). Visi termini palīdz atjaunot garumzīmes un mīkstinājumus."))
        l1.addWidget(self.vocab)
        tabs.addTab(w1, "Termini")

        self.corr = QPlainTextEdit(corr_path.read_text(encoding="utf-8") if corr_path.exists() else "")
        self.corr.setFont(mono)
        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        l2.addWidget(QLabel("Formāts:  nepareizi => pareizi   (piem.  medi astinums => mediastinums)"))
        l2.addWidget(self.corr)
        tabs.addTab(w2, "Labojumi")

        self.tpl = None
        if templates_path is not None:
            self.tpl = QPlainTextEdit(templates_path.read_text(encoding="utf-8") if templates_path.exists() else "")
            self.tpl.setFont(mono)
            w3 = QWidget()
            l3 = QVBoxLayout(w3)
            hint = QLabel("Katra veidne sākas ar rindu „## frāze”. Kad diktējot pasakāt šo frāzi "
                          "(piem., „veidne krūškurvis norma”), tiek ievietots zem tās esošais teksts.")
            hint.setWordWrap(True)
            l3.addWidget(hint)
            l3.addWidget(self.tpl)
            tabs.addTab(w3, "Veidnes")

        cmds = QPlainTextEdit()
        cmds.setReadOnly(True)
        try:
            data = json.loads(cmd_path.read_text(encoding="utf-8"))
            lines = [f"„{k}“  →  {v!r}" for k, v in data.get("punctuation", {}).items()]
            lines += [f"„{k}“  →  {v}" for k, v in data.get("actions", {}).items()]
            cmds.setPlainText("\n".join(lines) + f"\n\nRediģējams fails:\n{cmd_path}")
        except (OSError, ValueError) as e:
            cmds.setPlainText(str(e))
        tabs.addTab(cmds, "Balss komandas")

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        lay.addWidget(buttons)

    def _save(self) -> None:
        self.paths[0].write_text(self.vocab.toPlainText(), encoding="utf-8")
        self.paths[1].write_text(self.corr.toPlainText(), encoding="utf-8")
        if self.tpl is not None:
            self.paths[2].write_text(self.tpl.toPlainText(), encoding="utf-8")
        self.accept()


class HistoryDialog(QDialog):
    def __init__(self, items: list[tuple[float, str]], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Iepriekšējie diktāti")
        self.resize(720, 480)
        self.list = QListWidget()
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        for ts, text in items:
            when = dt.datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")
            it = QListWidgetItem(f"{when}  –  {text[:70].replace(chr(10), ' ')}")
            it.setData(256, text)
            self.list.addItem(it)
        self.list.currentItemChanged.connect(lambda cur, _p: self.view.setPlainText(cur.data(256) if cur else ""))
        copy = QPushButton("Kopēt")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.view.toPlainText()))
        close = QPushButton("Aizvērt")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(copy)
        row.addWidget(close)
        lay = QVBoxLayout(self)
        split = QHBoxLayout()
        split.addWidget(self.list, 1)
        split.addWidget(self.view, 1)
        lay.addLayout(split)
        lay.addLayout(row)
        if self.list.count():
            self.list.setCurrentRow(0)


SAMPLE_TEXT = ("Plaušu lauki bez svaigām infiltratīvām izmaiņām punkts Pleiras izsvīdums netiek konstatēts "
               "punkts Pneimotorakss netiek konstatēts punkts Secinājums kols akūtas radioloģiskas patoloģijas "
               "pazīmes nekonstatē punkts")


class _Bridge(QObject):
    status = Signal(str)
    done = Signal(bool, str)


class SelfTestDialog(QDialog):
    """Palīdzība → Sistēmas pārbaude: measures speed, GPU memory and RAM without a terminal."""

    RECORD_SECONDS = 20

    def __init__(self, ctl, parent=None) -> None:
        super().__init__(parent)
        self.ctl = ctl
        self.setWindowTitle("Sistēmas pārbaude")
        self.resize(760, 560)
        intro = QLabel(
            "Pārbaude ielādē runas modeli, atpazīst runu un izmēra ātrumu, videokartes atmiņu (VRAM) un "
            "operatīvo atmiņu (RAM). Tā aizņem apmēram 1 minūti.<br><br>"
            f"<b>Ar balsi:</b> nospiediet pogu un {self.RECORD_SECONDS} sekundes skaļi un skaidri lasiet:<br>"
            f"<i>{SAMPLE_TEXT}</i>")
        intro.setWordWrap(True)
        self.voice_btn = QPushButton(f"Pārbaudīt ar manu balsi ({self.RECORD_SECONDS} s)")
        self.quick_btn = QPushButton("Ātrā pārbaude (bez runas)")
        self.copy_btn = QPushButton("Kopēt rezultātu")
        self.copy_btn.setEnabled(False)
        self.status = QLabel("")
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setFont(QFont("Consolas" if QGuiApplication.platformName() == "windows" else "Monospace"))
        row = QHBoxLayout()
        row.addWidget(self.voice_btn)
        row.addWidget(self.quick_btn)
        row.addStretch(1)
        row.addWidget(self.copy_btn)
        lay = QVBoxLayout(self)
        lay.addWidget(intro)
        lay.addLayout(row)
        lay.addWidget(self.status)
        lay.addWidget(self.out, 1)
        self.bridge = _Bridge()
        self.bridge.status.connect(self.status.setText)
        self.bridge.done.connect(self._done)
        self.voice_btn.clicked.connect(lambda: self._start(voice=True))
        self.quick_btn.clicked.connect(lambda: self._start(voice=False))
        self.copy_btn.clicked.connect(self._copy)
        self._running = False

    def _start(self, voice: bool) -> None:
        if self._running:
            return
        self._running = True
        self.voice_btn.setEnabled(False)
        self.quick_btn.setEnabled(False)
        self.copy_btn.setEnabled(False)
        self.out.clear()
        if self.ctl.recording:
            self.ctl.stop("system check")
        # free the GPU so the measurement sees only the test engine
        self.ctl.engine_ready = False
        if self.ctl.engine:
            self.ctl.engine.stop()
        threading.Thread(target=self._work, args=(voice,), daemon=True).start()

    def _work(self, voice: bool) -> None:
        from latvian_dictationapp import selftest
        try:
            if voice:
                import numpy as np
                import sounddevice as sd
                n = self.RECORD_SECONDS
                rec = sd.rec(n * 16000, samplerate=16000, channels=1, dtype="int16",
                             device=self.ctl.settings.input_device or None)
                for left in range(n, 0, -1):
                    self.bridge.status.emit(f"🔴 Ieraksta… lasiet tekstu skaļi ({left} s)")
                    time.sleep(1)
                sd.wait()
                pcm = np.ascontiguousarray(rec[:, 0]).astype("<i2").tobytes()
                seconds = float(n)
            else:
                pcm, seconds = selftest.synthetic_audio()
            s = self.ctl.settings
            ok, report = selftest.measure(s.model, s.use_gpu, pcm, seconds, log=self.bridge.status.emit)
        except Exception as e:  # noqa: BLE001
            ok, report = False, f"ERROR: {e}"
        self.bridge.done.emit(ok, report)

    def _done(self, ok: bool, report: str) -> None:
        self._running = False
        self.out.setPlainText(report)
        self.status.setText("✅ Pārbaude izdevās. Nospiediet „Kopēt rezultātu”." if ok else
                            "⚠️ Pārbaude atrada problēmu. Nospiediet „Kopēt rezultātu” un nosūtiet to.")
        self.voice_btn.setEnabled(True)
        self.quick_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)
        self.ctl.start_engine()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.out.toPlainText())
        self.status.setText("Rezultāts nokopēts. Ielīmējiet to sarunā ar Ctrl+V.")

    def closeEvent(self, e) -> None:  # noqa: N802
        if self._running:
            e.ignore()
            return
        super().closeEvent(e)
