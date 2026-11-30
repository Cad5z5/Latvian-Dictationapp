"""Settings, vocabulary and history dialogs (Latvian UI)."""
from __future__ import annotations

import datetime as dt
import json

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
        self.threads.setRange(1, 32)
        self.threads.setValue(settings.threads)
        form.addRow("CPU pavedieni:", self.threads)

        self.mic = QComboBox()
        self.mic.addItem("Noklusējuma mikrofons", "")
        for d in devices:
            self.mic.addItem(d, d)
        self.mic.setCurrentIndex(max(0, self.mic.findData(settings.input_device)))
        form.addRow("Mikrofons:", self.mic)

        self.punct = QComboBox()
        self.punct.addItem("Tikai izrunātās pieturzīmes (\"punkts\", \"komats\")", "spoken")
        self.punct.addItem("Automātiskas pieturzīmes + izrunātās", "auto")
        self.punct.setCurrentIndex(max(0, self.punct.findData(settings.punctuation_mode)))
        form.addRow("Pieturzīmes:", self.punct)

        self.commands = QCheckBox("Balss komandas ieslēgtas")
        self.commands.setChecked(settings.voice_commands)
        form.addRow("", self.commands)

        self.hotkey = QLineEdit(settings.hotkey)
        self.hotkey.setToolTip("pynput formāts, piem. <ctrl>+<alt>+<space> vai <f9>")
        form.addRow("Globālais īsinājumtaustiņš:", self.hotkey)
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
        rules_old = (s.punctuation_mode, s.voice_commands, list(s.vocab_packs))
        s.punctuation_mode = self.punct.currentData()
        s.voice_commands = self.commands.isChecked()
        s.vocab_packs = [n for n, cb in self.packs if cb.isChecked()]
        s.hotkey = self.hotkey.text().strip() or s.hotkey
        s.insert_on_hotkey_stop = self.insert.isChecked()
        s.restore_clipboard = self.restore.isChecked()
        s.silence_ms = self.silence.value()
        s.save()
        return old != (s.model, s.use_gpu, s.threads), rules_old != (s.punctuation_mode, s.voice_commands,
                                                                       s.vocab_packs)


class VocabularyDialog(QDialog):
    """Edit the medical vocabulary and the correction table."""

    def __init__(self, vocab_path, corr_path, cmd_path, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Medicīniskā vārdnīca")
        self.resize(720, 640)
        self.paths = (vocab_path, corr_path)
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
