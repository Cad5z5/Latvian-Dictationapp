import logging

from latvian_dictationapp.main import main

try:
    rc = main()
except SystemExit:
    raise
except BaseException:
    # a windowed program has no console: put the reason into app.log before the error dialog
    logging.getLogger("launcher").exception("fatal error")
    raise
raise SystemExit(rc)
