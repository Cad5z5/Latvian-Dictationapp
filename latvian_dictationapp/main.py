"""Entry point.

  Latvian-Dictationapp              start (or show the running window)
  Latvian-Dictationapp --toggle     start/stop dictation in the running app (for desktop shortcuts)
  Latvian-Dictationapp --selftest [file.wav] [--q5] [--cpu]
                                    measure speed, VRAM and RAM without the UI
  Latvian-Dictationapp --evaluate FOLDER [--out report.md]
                                    word error rate on test recordings (case.wav + case.txt)
"""
from __future__ import annotations

import getpass
import logging
import logging.handlers
import os
import sys

from latvian_dictationapp import APP_NAME, __version__, config


_hang_file = None


def _setup_logging() -> None:
    d = config.user_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(d / "app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(h)
    if sys.stderr:
        root.addHandler(logging.StreamHandler())
    root.info("%s %s starting, args=%s", APP_NAME, __version__, sys.argv[1:])
    secs = os.environ.get("LVDICT_HANG_DUMP_S")
    if secs:  # diagnostics: dump every thread's stack periodically (used by the Windows CI smoke test)
        import faulthandler
        global _hang_file
        _hang_file = open(d / "hang-stacks.txt", "w", encoding="utf-8")  # noqa: SIM115
        faulthandler.dump_traceback_later(float(secs), repeat=True, file=_hang_file)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv:
        print(f"{APP_NAME} {__version__}")
        return 0
    _setup_logging()
    if "--evaluate" in argv:
        from latvian_dictationapp.evaluate import run as evaluate
        return evaluate([a for a in argv if a != "--evaluate"])
    if "--selftest" in argv:
        from latvian_dictationapp.selftest import run
        return run([a for a in argv if a != "--selftest"])

    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication

    server_name = f"{APP_NAME}-{getpass.getuser()}"
    msg = b"toggle" if "--toggle" in argv else b"show"
    sock = QLocalSocket()
    sock.connectToServer(server_name)
    if sock.waitForConnected(300):  # already running: hand over and exit
        sock.write(msg)
        sock.flush()
        sock.waitForBytesWritten(1000)
        return 0

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.main_window import MainWindow

    settings = config.Settings.load()
    ctl = Controller(settings)
    win = MainWindow(ctl)

    QLocalServer.removeServer(server_name)
    ipc = QLocalServer()
    ipc.listen(server_name)

    def on_conn() -> None:
        c = ipc.nextPendingConnection()
        c.waitForReadyRead(500)
        data = bytes(c.readAll())
        if data == b"toggle":
            win.toggle_from_cli()
        else:
            win.show_normal()
        c.disconnectFromServer()

    ipc.newConnection.connect(on_conn)

    if "--minimized" in argv and win.tray:
        pass
    else:
        win.show()
    ctl.start_engine()
    win.offer_recovery()
    if msg == b"toggle":
        win.toggle_from_cli()
    # Closing the terminal or logging out sends SIGHUP/SIGTERM: quit cleanly so the dictation is saved
    # to history instead of being offered for crash recovery next time.
    import signal as _signal

    from PySide6.QtCore import QTimer
    for sig in ("SIGTERM", "SIGHUP", "SIGINT"):
        if hasattr(_signal, sig):
            _signal.signal(getattr(_signal, sig), lambda *_: QTimer.singleShot(0, win.quit))
    tick = QTimer()
    tick.start(500)  # lets Python run its signal handlers while Qt's loop is waiting
    tick.timeout.connect(lambda: None)
    rc = app.exec()
    win._shutdown()
    return rc
