"""Settings, vocabulary and history dialogs (Latvian UI)."""
from __future__ import annotations

import json
import threading
import time

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from latvian_dictationapp import config, wordlist


class SettingsDialog(QDialog):
    def __init__(self, settings: config.Settings, devices: list[str], parent=None, open_words=None) -> None:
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

        if open_words is not None:
            words_btn = QPushButton("Mani vārdi un labojumi…")
            words_btn.setToolTip("Pievienot savus terminus un labojumus bez failu rediģēšanas")
            words_btn.clicked.connect(open_words)
            form.addRow("", words_btn)

        self.meter = QCheckBox("Rādīt mikrofona skaļuma joslu")
        self.meter.setChecked(settings.show_level_meter)
        form.addRow("Ekrāns:", self.meter)
        self.marks = QCheckBox("Iezīmēt neskaidros vārdus (gaiši dzeltens – nedrošs, gaiši sarkans – iespējama kļūda)")
        self.marks.setChecked(settings.confidence_highlight)
        form.addRow("", self.marks)

        self.recent_keep = QSpinBox()
        self.recent_keep.setRange(1, 50)
        self.recent_keep.setValue(settings.recent_keep)
        form.addRow("Pēdējo diktātu skaits:", self.recent_keep)
        self.recent_days = QComboBox()
        for days, label in ((1, "pēc 1 dienas"), (7, "pēc 7 dienām"), (30, "pēc 30 dienām"), (0, "nekad")):
            self.recent_days.addItem(label, days)
        idx = self.recent_days.findData(settings.recent_max_days)
        if idx < 0:
            self.recent_days.addItem(f"pēc {settings.recent_max_days} dienām", settings.recent_max_days)
            idx = self.recent_days.count() - 1
        self.recent_days.setCurrentIndex(idx)
        self.recent_days.setToolTip("Pēdējie diktāti tiek glabāti tikai šajā datorā. "
                                    "Saglabātie diktāti netiek dzēsti automātiski.")
        form.addRow("Automātiski dzēst pēdējos diktātus:", self.recent_days)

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
        self.noise = QComboBox()
        for key, label in (("off", "Izslēgta (ieteicams)"), ("gentle", "Viegla (pastāvīgs fona troksnis)"),
                           ("strong", "Stipra (trokšņainā telpā)")):
            self.noise.addItem(label, key)
        self.noise.setCurrentIndex(max(0, self.noise.findData(settings.noise_filter)))
        self.noise.setToolTip("Noņem dūkoņu un pastāvīgu fona troksni (ventilators, kondicionieris). "
                              "Runu nemaina. Ja atpazīšana kļūst sliktāka, izslēdziet.")
        form.addRow("Trokšņu slāpēšana:", self.noise)
        self.keep = QCheckBox("Atcerēties pēdējo ierakstu diagnostikai (tikai šajā datorā)")
        self.keep.setChecked(settings.save_last_recording)
        form.addRow("", self.keep)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        # many options: scroll on small screens instead of growing taller than the screen
        inner = QWidget()
        inner.setLayout(form)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(inner)
        lay = QVBoxLayout(self)
        lay.addWidget(scroll)
        lay.addWidget(buttons)
        avail = self.screen().availableGeometry().height() if self.screen() else 800
        self.resize(760, min(inner.sizeHint().height() + 70, int(avail * 0.85)))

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
        s.show_level_meter = self.meter.isChecked()
        s.confidence_highlight = self.marks.isChecked()
        s.recent_keep = self.recent_keep.value()
        s.recent_max_days = self.recent_days.currentData()
        s.live_preview = self.preview.isChecked()
        s.short_pauses = self.short.isChecked()
        s.auto_gain = self.agc.isChecked()
        s.save_last_recording = self.keep.isChecked()
        s.noise_filter = self.noise.currentData()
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

        self.terms = TermsEditor(wordlist.read_terms(vocab_path))
        tabs.addTab(self.terms, "Mani vārdi")
        self.corr = CorrectionsEditor(wordlist.read_corrections(corr_path))
        tabs.addTab(self.corr, "Labojumi")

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
        wordlist.write_terms(self.paths[0], self.terms.items())
        wordlist.write_corrections(self.paths[1], self.corr.items())
        if self.tpl is not None:
            self.paths[2].write_text(self.tpl.toPlainText(), encoding="utf-8")
        self.accept()


class TermsEditor(QWidget):
    """The doctor's own terms as a list: type a term, press Add. A tick = important
    (given to the speech model first)."""

    def __init__(self, terms: list[tuple[bool, str]], parent=None) -> None:
        super().__init__(parent)
        info = QLabel("Jūsu termini papildus iestatījumos izvēlētajām vārdnīcām. Tie palīdz modelim un atjauno "
                      "garumzīmes. Atzīmējiet ķeksīti svarīgākajiem – tie modelim tiek doti pirmie.")
        info.setWordWrap(True)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Jauns termins, piem. „processus uncinatus”")
        self.entry.returnPressed.connect(self.add)
        add = QPushButton("Pievienot")
        add.clicked.connect(self.add)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Meklēt…")
        self.filter.textChanged.connect(self._filter)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for star, term in terms:
            self._add_item(term, star)
        delete = QPushButton("Dzēst iezīmēto")
        delete.clicked.connect(self.delete_selected)
        row = QHBoxLayout()
        row.addWidget(self.entry, 1)
        row.addWidget(add)
        bottom = QHBoxLayout()
        bottom.addWidget(self.filter, 1)
        bottom.addWidget(delete)
        lay = QVBoxLayout(self)
        lay.addWidget(info)
        lay.addLayout(row)
        lay.addWidget(self.list, 1)
        lay.addLayout(bottom)

    def _add_item(self, term: str, star: bool = False) -> QListWidgetItem:
        it = QListWidgetItem(term)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
        it.setCheckState(Qt.Checked if star else Qt.Unchecked)
        self.list.addItem(it)
        return it

    def add(self) -> None:
        term = " ".join(self.entry.text().split())
        if not term:
            return
        for i in range(self.list.count()):
            if self.list.item(i).text().lower() == term.lower():
                self.list.setCurrentRow(i)
                self.entry.clear()
                return
        self.list.scrollToItem(self._add_item(term))
        self.entry.clear()

    def delete_selected(self) -> None:
        for it in self.list.selectedItems():
            self.list.takeItem(self.list.row(it))

    def _filter(self, text: str) -> None:
        t = text.lower()
        for i in range(self.list.count()):
            self.list.item(i).setHidden(bool(t) and t not in self.list.item(i).text().lower())

    def items(self) -> list[tuple[bool, str]]:
        return [(self.list.item(i).checkState() == Qt.Checked, self.list.item(i).text())
                for i in range(self.list.count())]


class CorrectionsEditor(QWidget):
    """Correction table as two columns: what the program writes wrong -> what it should write."""

    def __init__(self, pairs: list[tuple[str, str]], parent=None) -> None:
        super().__init__(parent)
        info = QLabel("Ja programma kādu vārdu atkārtoti uzraksta nepareizi, pievienojiet labojumu. Tas tiek "
                      "piemērots veseliem vārdiem, lielie/mazie burti netiek ņemti vērā. Zvaigznīte vārda beigās "
                      "saglabā galotni (piem. „sveno*” → „sfeno*”).")
        info.setWordWrap(True)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Programma raksta (nepareizi)", "Jāraksta (pareizi)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        for wrong, right in pairs:
            self.add_row(wrong, right)
        add = QPushButton("Pievienot rindu")
        add.clicked.connect(lambda: self.add_row("", "", edit=True))
        delete = QPushButton("Dzēst iezīmēto")
        delete.clicked.connect(self.delete_selected)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addStretch(1)
        row.addWidget(delete)
        lay = QVBoxLayout(self)
        lay.addWidget(info)
        lay.addWidget(self.table, 1)
        lay.addLayout(row)

    def add_row(self, wrong: str, right: str, edit: bool = False) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(wrong))
        self.table.setItem(r, 1, QTableWidgetItem(right))
        if edit:
            self.table.setCurrentCell(r, 0)
            self.table.editItem(self.table.item(r, 0))

    def delete_selected(self) -> None:
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def items(self) -> list[tuple[str, str]]:
        out = []
        for r in range(self.table.rowCount()):
            w, g = self.table.item(r, 0), self.table.item(r, 1)
            wrong, right = (w.text().strip() if w else ""), (g.text().strip() if g else "")
            if wrong and right:
                out.append((wrong, right))
        return out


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
