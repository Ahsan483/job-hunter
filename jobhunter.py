"""Entry point of the installed app: JobHunter.exe on Windows (installer/build.ps1), the macOS app
(installer/build-mac.sh) and job-hunter on Linux (installer/build-deb.sh).

One exe does everything, so the installed app needs no Python:
  JobHunter.exe              the window (webapp.py: the React page in ui/dist)
  JobHunter.exe --bot ...    a bot run, with bot.py's own options (used by the window and Auto-run)
  JobHunter.exe --cv ...     build a CV or cover letter PDF (used by bot.py)
  JobHunter.exe --selftest   check this install: make a PDF CV and run a search (selftest.py)

From source, keep using python -I webapp.py / bot.py / cv.py.
"""
import io
import os
import sys


def main():
    # The Linux package runs this file with python -I, which leaves both this folder and PYTHONPATH out of
    # sys.path: add the app's own modules, and pywebview, which the package keeps in lib/.
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "lib"), here):
        if os.path.isdir(path) and path not in sys.path:
            sys.path.insert(0, path)
    mode = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("--bot", "--cv", "--selftest") else None
    if mode:
        del sys.argv[1]  # bot.py and cv.py read their own options from sys.argv
    # A windowed exe has no console. The window reads the bot's output through a pipe, in UTF-8;
    # Auto-run has nowhere to write it, and runs.log keeps the summary anyway.
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
        elif isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if mode == "--bot":
        import bot
        bot.main()
    elif mode == "--cv":
        import cv
        cv.main()
    elif mode == "--selftest":  # make a PDF CV and run a search, to check this install (selftest.py)
        import selftest
        sys.exit(selftest.main())
    else:
        import webapp
        webapp.main()


if __name__ == "__main__":
    main()
