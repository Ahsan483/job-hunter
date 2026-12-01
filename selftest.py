"""A quick check that an installed Job Hunter really works on this system: it makes a PDF CV and runs a search.

    JobHunter.exe --selftest        (installed app, any system)
    python -I selftest.py           (from source)

It uses a throwaway data folder (your own keys, profile and jobs are not touched), needs no Gemini key and sends
nothing: the search is a dry run (find and filter only). Prints one line per check and "SELFTEST OK" at the end;
the exit code is 0 when everything passed. The release builds run it on Windows, macOS, Linux and Android.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import time

CODE = os.path.dirname(os.path.abspath(__file__))


def example_profile():
    """profile.example.json from the repo, or a small built-in one inside the installed app."""
    for base in (CODE, getattr(sys, "_MEIPASS", CODE)):
        path = os.path.join(base, "profile.example.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    return {"name": "Jane Doe", "default_title": "Software Engineer",
            "contact": {"email": "jane@example.com", "location": "Remote"}, "location": "Remote", "years": 5,
            "default_summary": "Engineer who builds web apps.",
            "experience": [{"title": "Engineer", "company": "Acme", "dates": "2020 - now",
                            "bullets": ["Built and shipped web apps used by thousands of people."]}],
            "projects": [], "skills": {"Languages": ["Python", "C#"]}, "education": []}


def run(home=None, search=True):
    """Runs every check. Returns a list of (name, ok, detail)."""
    home = home or tempfile.mkdtemp(prefix="jobhunter-selftest-")
    os.makedirs(home, exist_ok=True)
    if "bot" not in sys.modules:  # inside the Android app the engine is already running in its own folder
        os.environ["JOBHUNTER_HOME"] = home
    sys.path.insert(0, CODE)
    results = []

    def check(name, fn):
        start = time.time()
        try:
            detail = fn()
            results.append((name, True, f"{detail} ({time.time() - start:.0f} s)"))
        except Exception as e:  # noqa: BLE001  (report every failure, keep checking)
            results.append((name, False, f"{type(e).__name__}: {e}"))

    import bot
    import cv
    # Inside the running Android app the engine already uses the app's own folder: test there.
    home = cv.HERE
    profile = os.path.join(home, "profile.json")
    if not os.path.exists(profile):
        with open(profile, "w", encoding="utf-8") as f:
            json.dump(example_profile(), f)

    def pdf():
        data = os.path.join(home, "selftest-cv.json")
        with open(data, "w", encoding="utf-8") as f:
            json.dump({"company": "Acme", "role": "Software Engineer", "text": "Hello Acme,\n\nI would like to apply."}, f)
        out = os.path.join(home, "cvs", "selftest-cv.pdf")
        error = cv.make(data, out)
        if error:
            raise RuntimeError(error)
        with open(out, "rb") as f:
            head = f.read(5)
        size = os.path.getsize(out)
        if head != b"%PDF-" or size < 1000:
            raise RuntimeError(f"not a PDF ({size} bytes)")
        letter = os.path.join(home, "cvs", "selftest-letter.pdf")
        error = cv.make(data, letter, letter=True)
        if error:
            raise RuntimeError("cover letter: " + error)
        return f"CV {size // 1024} KB and cover letter made"

    check("PDF CV", pdf)

    if search:
        def find():
            argv, out = sys.argv, sys.stdout
            sys.argv, sys.stdout = ["bot.py", "--dry-run"], io.StringIO()
            try:
                bot.main()
            except SystemExit:
                pass
            finally:
                printed = sys.stdout.getvalue()
                sys.argv, sys.stdout = argv, out
            jobs = os.path.join(bot.HERE, "jobs.json")
            if not os.path.exists(jobs):
                raise RuntimeError("no jobs.json. Output: " + printed[-600:])
            with open(jobs, encoding="utf-8") as f:
                data = json.load(f)
            count = len(data.get("jobs", data) if isinstance(data, dict) else data)
            sources = printed.count("jobs\n")
            if count == 0:
                raise RuntimeError("the search found no jobs at all. Output: " + printed[-600:])
            return f"{count} jobs from {sources} sites"

        check("Job search", find)
    return results


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    home = tempfile.mkdtemp(prefix="jobhunter-selftest-")
    try:
        results = run(home, search="--no-search" not in argv)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    good = all(ok for _, ok, _ in results)
    lines = [f"{'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in results]
    lines.append("SELFTEST OK" if good else "SELFTEST FAILED")
    text = "\n".join(lines) + "\n"
    print(text, end="", flush=True)
    # The installed Windows and macOS apps have no console: JOBHUNTER_SELFTEST_LOG names a file for the result.
    if os.environ.get("JOBHUNTER_SELFTEST_LOG"):
        with open(os.environ["JOBHUNTER_SELFTEST_LOG"], "w", encoding="utf-8") as f:
            f.write(text)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
