"""The glue between the Android app (Kotlin, MainActivity.kt) and Job Hunter's Python engine.

The window calls window.pywebview.api.<name>(...) like on the desktop; on Android a small script in the
WebView turns each call into JobHunterAndroid.call(...), and Kotlin passes it to call() below on a background
thread. Anything Android has to do itself (open a link or file, pick a CV, print a PDF, schedule Auto-run)
goes through osutil.HOOKS, filled in by start() with the methods of the Kotlin Host object.
"""
import json
import os
import sys

_api = None
_ready = False


def _setup(home, host):
    """Point the engine at the app's private folder and connect the Android hooks (once per process)."""
    global _ready
    if _ready:
        return
    os.makedirs(home, exist_ok=True)
    os.environ["JOBHUNTER_HOME"] = home
    os.environ["JOBHUNTER_LIVE"] = "1"
    # Python's ssl does not know where Android keeps the trusted certificates.
    if os.path.isdir("/system/etc/security/cacerts"):
        os.environ.setdefault("SSL_CERT_DIR", "/system/etc/security/cacerts")
    import osutil
    osutil.HOOKS.update({
        "open_url": lambda url: host.openUrl(url),
        "open_file": lambda path: bool(host.openFile(path)),
        "pick_file": lambda: _text(host.pickFile()),
        "make_pdf": lambda html, pdf: _text(host.makePdf(html, pdf)),
        "autorun_state": lambda: _text(host.autorunState()),
        "set_autorun": lambda on: _text(host.setAutorun(bool(on))),
    })
    _ready = True


def _text(value):
    """A Java String (or null) as a Python str (or None)."""
    return None if value is None else str(value)


class AndroidWindow:
    """The few parts of pywebview's Window that backend.Api uses."""

    def __init__(self, host):
        self._host = host

    def evaluate_js(self, script):
        self._host.evaluate(script)

    def destroy(self):
        pass


def start(home, host):
    """Called once when the window opens."""
    global _api
    _setup(home, host)
    import backend
    if _api is None:
        _api = backend.Api()
        _api._attach(AndroidWindow(host))
    else:
        _api._window = AndroidWindow(host)  # the activity was recreated (rotation, theme change)


def call(name, args_json):
    """Run one Api method for the page. Returns its answer as JSON text; exceptions become rejected Promises."""
    if _api is None or not name or name.startswith("_"):
        raise ValueError(f"Unknown action: {name}")
    method = getattr(_api, name, None)
    if not callable(method):
        raise ValueError(f"Unknown action: {name}")
    return json.dumps(method(*json.loads(args_json or "[]")))


def self_test():
    """The release build's emulator check (MainActivity runs it when started with --ez selftest true)."""
    import selftest
    return [f"{'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in selftest.run()]


def run_bot(home, host):
    """One Auto-run: the same as the desktop's 30-minute scheduled bot run (no options)."""
    _setup(home, host)
    import bot
    bot.STOP.clear()
    argv = sys.argv
    sys.argv = ["bot.py"]
    try:
        bot.main()
    except SystemExit:
        pass
    except bot.Stopped:
        pass
    finally:
        sys.argv = argv
