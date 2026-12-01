"""Small main-window widgets: microphone level meter, "Remember this?" bar, recent dictations panel."""
from __future__ import annotations

import datetime as dt
import math
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class LevelMeter(QWidget):
    """Thin microphone level bar.

    Grey when not recording. While the voice is heard: amber = too quiet, green = good,
    red = too loud (the sound clips). Pauses between words are not judged, so silence
    never shows as "too quiet".
    """

    too_quiet = Signal()  # voice heard but too quiet for ~3 s in one recording
    too_noisy = Signal()  # loud background noise between words for ~3 s in one recording
    quality = Signal(str)  # short status text: "Mikrofons: labi" etc.; "" when not recording

    FLOOR_DB = -60.0
    QUIET_DB = -35.0      # loudest frame of the voice below this = too quiet
    LOUD_DB = -6.0        # voice louder than this is about to clip
    CLIP_PEAK = 0.98      # a sample this close to full scale = clipping
    QUIET_SECONDS = 3.0
    NOISY_DB = -42.0      # background between words louder than this = noisy room
    QUALITY = {"idle": "", "quiet": "Mikrofons: par klusu", "good": "Mikrofons: labi",
               "loud": "Mikrofons: par skaļu", "noisy": "Mikrofons: trokšņains fons"}

    COLORS = {"idle": QColor(150, 150, 150, 90), "quiet": QColor(230, 160, 0),
              "good": QColor(56, 160, 70), "loud": QColor(210, 50, 50)}
    TIPS = {"idle": "Mikrofona līmenis (redzams ierakstot)", "quiet": "Par klusu – runājiet tuvāk mikrofonam",
            "good": "Skaļums labs", "loud": "Par skaļu – skaņa kropļojas"}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(6)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.value = 0.0          # 0..1 bar length
        self.zone = "idle"
        self._clip_until = 0.0
        self._quiet_s = 0.0
        self._warned = False
        self._noisy_s = 0.0
        self._noisy_warned = False
        self._quality = ""
        self.setToolTip(self.TIPS["idle"])

    def reset(self) -> None:
        self.value, self.zone, self._quiet_s, self._warned = 0.0, "idle", 0.0, False
        self._noisy_s, self._noisy_warned = 0.0, False
        self._clip_until = 0.0
        self.setToolTip(self.TIPS["idle"])
        self._set_quality("idle")
        self.update()

    def _set_quality(self, key: str) -> None:
        text = self.QUALITY[key]
        if text != self._quality:
            self._quality = text
            self.quality.emit(text)

    def set_level(self, rms: float, peak: float, voice: bool, noise: float = 0.0, dt_s: float = 0.06) -> None:
        """rms/peak: loudest frame and sample since the last call; voice: speech detected;
        noise: background level between words (RMS)."""
        db = 20 * math.log10(max(rms, 1e-6))
        target = min(1.0, max(0.0, (db - self.FLOOR_DB) / -self.FLOOR_DB))
        # fast rise, slow fall: easy to read
        self.value = target if target > self.value else self.value * 0.85 + target * 0.15
        now = time.monotonic()
        if peak >= self.CLIP_PEAK:
            self._clip_until = now + 1.0
        if now < self._clip_until or (voice and db > self.LOUD_DB):
            zone = "loud"
        elif voice:
            zone = "quiet" if db < self.QUIET_DB else "good"
        else:  # a pause between words: keep the last judgement of the voice
            zone = self.zone if self.zone in ("quiet", "good") else "good"
        if voice and zone == "quiet":
            self._quiet_s += dt_s
            if self._quiet_s >= self.QUIET_SECONDS and not self._warned:
                self._warned = True
                self.too_quiet.emit()
        noisy = noise > 0 and 20 * math.log10(noise) > self.NOISY_DB
        if noisy:
            self._noisy_s += dt_s
            if self._noisy_s >= self.QUIET_SECONDS and not self._noisy_warned:
                self._noisy_warned = True
                self.too_noisy.emit()
        else:
            self._noisy_s = 0.0
        if zone != self.zone:
            self.zone = zone
            self.setToolTip(self.TIPS[zone])
        self._set_quality("noisy" if zone == "good" and self._noisy_s >= self.QUIET_SECONDS else zone)
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(128, 128, 128, 40))
        p.drawRoundedRect(r, 3, 3)
        if self.value > 0:
            p.setBrush(self.COLORS[self.zone])
            p.drawRoundedRect(QRectF(r.x(), r.y(), r.width() * self.value, r.height()), 3, 3)
        p.end()


class RememberBar(QFrame):
    """Slim question above the text after the doctor fixed a word: "Remember this?"."""

    remember_correction = Signal(str, str)
    add_word = Signal(str)

    TIMEOUT_MS = 20000

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("rememberBar")
        self.setStyleSheet("#rememberBar{background:palette(alternate-base);border:1px solid palette(mid);"
                           "border-radius:4px;}")
        self.label = QLabel()
        self.label.setTextFormat(Qt.PlainText)
        self.corr_btn = QPushButton("Atcerēties labojumu")
        self.corr_btn.setToolTip("Turpmāk šo vārdu automātiski labot (Medicīniskā vārdnīca → Labojumi)")
        self.word_btn = QPushButton("Pievienot vārdnīcai")
        self.word_btn.setToolTip("Pievienot vārdu jūsu vārdnīcai (Medicīniskā vārdnīca → Mani vārdi)")
        self.no_btn = QPushButton("Nē")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 3, 4, 3)
        lay.addWidget(self.label, 1)
        for b in (self.corr_btn, self.word_btn, self.no_btn):
            lay.addWidget(b)
        self.corr_btn.clicked.connect(lambda: (self.remember_correction.emit(self.wrong, self.right), self.hide()))
        self.word_btn.clicked.connect(lambda: (self.add_word.emit(self.right), self.hide()))
        self.no_btn.clicked.connect(self.hide)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.wrong = self.right = ""
        self.hide()

    def offer(self, wrong: str, right: str, correction: bool) -> None:
        self.wrong, self.right = wrong, right
        if correction:
            self.label.setText(f"Atcerēties?  „{wrong}” → „{right}”")
        else:
            self.label.setText(f"Pievienot „{right}” jūsu vārdnīcai?")
        self.corr_btn.setVisible(correction)
        self.show()
        self._timer.start(self.TIMEOUT_MS)


class RecentPanel(QWidget):
    """Recent (last few, autosaved) and saved dictations. Everything stays on this PC."""

    open_item = Signal(int)
    pin_item = Signal(int, bool)
    delete_item = Signal(int)
    clear_all = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.recent = QListWidget()
        self.saved = QListWidget()
        for lst in (self.recent, self.saved):
            lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            lst.setTextElideMode(Qt.ElideRight)
            lst.itemDoubleClicked.connect(lambda it: self.open_item.emit(it.data(Qt.UserRole)))
            lst.currentItemChanged.connect(self._selection)
        self.open_btn = QPushButton("Atvērt")
        self.open_btn.setToolTip("Atvērt un turpināt diktēt (pašreizējais teksts tiek saglabāts pēdējos)")
        self.pin_btn = QPushButton("Saglabāt")
        self.del_btn = QPushButton("Dzēst")
        self.clear_btn = QPushButton("Dzēst visus…")
        self.clear_btn.setToolTip("Neatgriezeniski dzēst visus pēdējos un saglabātos diktātus no šī datora")
        self.open_btn.clicked.connect(lambda: self._emit(self.open_item))
        self.del_btn.clicked.connect(lambda: self._emit(self.delete_item))
        self.pin_btn.clicked.connect(self._pin)
        self.clear_btn.clicked.connect(self.clear_all.emit)
        row = QHBoxLayout()
        for b in (self.open_btn, self.pin_btn, self.del_btn):
            row.addWidget(b)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel("<b>Pēdējie diktāti</b>"))
        lay.addWidget(self.recent, 3)
        lay.addWidget(QLabel("<b>Saglabātie</b>"))
        lay.addWidget(self.saved, 2)
        lay.addLayout(row)
        lay.addWidget(self.clear_btn)
        self.setMinimumWidth(220)
        self._selection()

    def set_items(self, recent: list, saved: list) -> None:
        for lst, items in ((self.recent, recent), (self.saved, saved)):
            lst.clear()
            for it in items:
                when = dt.datetime.fromtimestamp(it.finished).strftime("%d.%m. %H:%M")
                first = " ".join(it.text.split())[:60]
                w = QListWidgetItem(f"{when}  {first}")
                w.setData(Qt.UserRole, it.id)
                w.setData(Qt.UserRole + 1, it.pinned)
                w.setToolTip(it.text[:600] + ("…" if len(it.text) > 600 else ""))
                lst.addItem(w)
        self._selection()

    def _current(self) -> QListWidgetItem | None:
        for lst in (self.recent, self.saved):
            if lst.hasFocus() and lst.currentItem():
                return lst.currentItem()
        return self.recent.currentItem() or self.saved.currentItem()

    def _selection(self, *_a) -> None:
        sender = self.sender()
        if sender is self.recent and self.recent.currentItem():
            self.saved.setCurrentItem(None)
        elif sender is self.saved and self.saved.currentItem():
            self.recent.setCurrentItem(None)
        it = self._current()
        for b in (self.open_btn, self.pin_btn, self.del_btn):
            b.setEnabled(it is not None)
        pinned = bool(it and it.data(Qt.UserRole + 1))
        self.pin_btn.setText("Noņemt no saglabātajiem" if pinned else "Saglabāt")
        self.pin_btn.setToolTip("Pārvietot atpakaļ uz pēdējiem" if pinned else
                                "Paturēt šo diktātu, līdz to izdzēšat (netiek dzēsts automātiski)")

    def _emit(self, signal) -> None:
        it = self._current()
        if it is not None:
            signal.emit(it.data(Qt.UserRole))

    def _pin(self) -> None:
        it = self._current()
        if it is not None:
            self.pin_item.emit(it.data(Qt.UserRole), not it.data(Qt.UserRole + 1))
