"""Build a tailored CV PDF from profile.json plus a small tailoring file.

Usage: python -I cv.py <tailor.json> <out.pdf>
       python -I cv.py --letter <letter.json> <out.pdf>

The tailoring file can only pick, reorder and emphasise facts that already
exist in profile.json. The free text is "summary" and the reworded bullets,
which bot.py checks against profile.json before they get here.

tailor.json fields (all optional):
  title         headline under the name
  summary       2-4 sentences, facts from profile.json only
  skills_first  skills to list first inside their categories
  bullets       {"<experience id>": [bullet indexes in the order to show]}
  rewrites      {"<experience id>": {"<bullet index>": "same bullet, reworded for the job"}}
  projects      [project ids to include, in order]

letter.json fields: company, role, text (paragraphs separated by blank lines)
"""
import datetime as dt
import html
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves this folder off sys.path
import osutil  # noqa: E402

FROZEN = getattr(sys, "frozen", False)  # an installed app keeps your files in your user folder (osutil.data_dir)
HERE = os.environ.get("JOBHUNTER_HOME") or (
    osutil.data_dir() if FROZEN or osutil.ANDROID else os.path.dirname(os.path.abspath(__file__)))
# Edge comes with Windows; Chrome, Chromium or Brave do the same job on macOS and Linux (and when Edge is broken).
BROWSERS = osutil.pdf_browsers()

CSS = """
@page { size: A4; margin: 14mm 15mm; }
body { font-family: 'Segoe UI', -apple-system, 'Helvetica Neue', Roboto, 'Noto Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 10.2pt; color: #1a1a1a; line-height: 1.38; }
h1 { font-size: 22pt; margin: 0; }
.title { color: #0f766e; font-weight: 600; font-size: 11.5pt; margin: 2px 0 4px; }
.contact { font-size: 9pt; color: #444; }
h2 { font-size: 10pt; letter-spacing: 2px; color: #0f766e; border-bottom: 1px solid #ccc; padding-bottom: 2px; margin: 14px 0 6px; }
.role { display: flex; justify-content: space-between; margin-top: 8px; }
.role .dates { color: #555; font-size: 9pt; white-space: nowrap; }
.note { color: #555; font-size: 9pt; }
ul { margin: 3px 0 0 0; padding-left: 16px; }
li { margin: 1px 0; }
table { border-collapse: collapse; }
td { vertical-align: top; padding: 1px 10px 1px 0; }
td.k { font-weight: 700; white-space: nowrap; }
.letter { font-size: 10.8pt; line-height: 1.5; margin-top: 18px; }
.letter p { margin: 0 0 10px; }
.meta { margin-top: 16px; color: #444; }
"""


def esc(s):
    return html.escape(s, quote=False)


def header(profile, title):
    c = profile.get("contact") or {}
    return [f"<h1>{esc(profile['name'])}</h1>", f"<div class='title'>{esc(title)}</div>",
            "<div class='contact'>" + " · ".join(esc(c[k]) for k in
                ("phone", "email", "linkedin", "github", "portfolio") if c.get(k)) + "</div>"]


def page(body):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def build(profile, t):
    out = header(profile, t.get("title") or profile.get("default_title", ""))
    summary = t.get("summary") or profile.get("default_summary")
    if summary:
        out += ["<h2>SUMMARY</h2>", f"<div>{esc(summary)}</div>"]
    if profile.get("experience"):  # a student's or career changer's CV may have none
        out.append("<h2>EXPERIENCE</h2>")
    order = t.get("bullets") or {}
    for e in profile.get("experience") or []:
        lines = e.get("bullets") or []
        idx = [int(i) for i in order.get(e.get("id"), range(len(lines))) if str(i).isdigit()]
        reworded = (t.get("rewrites") or {}).get(e.get("id")) or {}
        bullets = [reworded.get(str(i)) or lines[i] for i in idx if i < len(lines)]
        # Company and place are both optional (a hand-written profile may leave either out).
        where = ", ".join(([f"<b>{esc(e['company'])}</b>"] if e.get("company") else [])
                          + ([esc(e["place"])] if e.get("place") else []))
        out.append(f"<div class='role'><div>{where}" + (f" — {esc(e['title'])}" if e.get("title") else "")
                   + f"</div><div class='dates'>{esc(e.get('dates', ''))}</div></div>")
        if e.get("note"):
            out.append(f"<div class='note'>{esc(e['note'])}</div>")
        if bullets:
            out.append("<ul>" + "".join(f"<li>{esc(b)}</li>" for b in bullets) + "</ul>")
    projects = {p.get("id"): p for p in profile.get("projects") or []}
    chosen = [projects[i] for i in t.get("projects") or [] if i in projects]
    if not chosen and not profile.get("experience"):  # no experience: projects are the evidence
        chosen = list(projects.values())
    if chosen:
        out.append("<h2>PROJECTS</h2><ul>" + "".join(
            f"<li><b>{esc(p.get('name', ''))}</b>: {esc(p.get('text', ''))}</li>" for p in chosen) + "</ul>")
    first = [str(s).lower() for s in t.get("skills_first") or []]
    rows = []
    for cat, skills in (profile.get("skills") or {}).items():
        skills = [s.strip() for s in skills.split(",")] if isinstance(skills, str) else [str(s) for s in skills]
        ranked = sorted(skills, key=lambda s: first.index(s.lower()) if s.lower() in first else len(first))
        rows.append(f"<tr><td class='k'>{esc(cat)}</td><td>{esc(', '.join(ranked))}</td></tr>")
    if rows:
        out.append("<h2>SKILLS</h2><table>" + "".join(rows) + "</table>")
    if profile.get("education"):
        out.append(f"<h2>EDUCATION</h2><div><b>{esc(profile['education'])}</b></div>")
    return page("".join(out))


def build_letter(profile, letter):
    out = header(profile, profile.get("default_title", ""))
    out.append(f"<div class='meta'>{dt.date.today():%d %B %Y}<br>{esc(letter.get('company', ''))}"
               + (f"<br><b>Re: {esc(letter['role'])}</b>" if letter.get("role") else "") + "</div>")
    paras = [p.strip() for p in letter["text"].replace("\r", "").split("\n\n") if p.strip()]
    out.append("<div class='letter'>" + "".join(f"<p>{esc(p).replace(chr(10), '<br>')}</p>" for p in paras) + "</div>")
    return page("".join(out))


def print_pdf(html_file, out_pdf):
    """Print the page to PDF with the first browser that manages it. Returns the error when none does."""
    if osutil.HOOKS.get("make_pdf"):  # Android: the app's WebView prints it
        return osutil.HOOKS["make_pdf"](html_file, out_pdf)
    errors = []
    for exe in BROWSERS:
        error = print_with(exe, html_file, out_pdf)
        if not error:
            return None
        errors.append(error)
    return " / ".join(errors) if errors else osutil.pdf_help()


def print_with(exe, html_file, out_pdf):
    name = os.path.basename(exe)
    snap = osutil.snap_folder(exe)  # Ubuntu's Chromium snap can only read and write its own folder
    page, target = html_file, out_pdf
    if snap:
        os.makedirs(snap, exist_ok=True)
        page, target = os.path.join(snap, "page.html"), os.path.join(snap, "out.pdf")
        shutil.copyfile(html_file, page)
        if os.path.exists(target):
            os.remove(target)
    # Its own profile, so an open browser window cannot interfere. Edge can still be writing its Crashpad
    # folder when it exits: a leftover temp folder must not turn a finished PDF into an error.
    with tempfile.TemporaryDirectory(dir=snap, ignore_cleanup_errors=True) as profile_dir:
        try:
            # macOS: without a mock keychain, headless Chrome can wait forever on a hidden keychain prompt.
            mac = ["--use-mock-keychain", "--password-store=basic"] if osutil.MAC else []
            r = subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--no-first-run", *mac,
                                f"--user-data-dir={profile_dir}", f"--print-to-pdf={target}",
                                pathlib.Path(page).as_uri()],  # as_uri: folder names with spaces or accents
                               timeout=120, capture_output=True)
        except OSError as e:
            return f"{name} could not make the PDF ({e.__class__.__name__})"
        except subprocess.TimeoutExpired as e:
            # Some browsers write the PDF and then never exit: the PDF is still good.
            if not os.path.exists(target):
                detail = (e.stderr or b"").decode(errors="replace").strip().splitlines()[-1:]
                return f"{name} could not make the PDF (no answer in 2 minutes{': ' + detail[0][:200] if detail else ''})"
            r = None
    if snap and os.path.exists(target):
        shutil.move(target, out_pdf)
    if os.path.exists(out_pdf):
        return None
    if osutil.WINDOWS:
        return (f"{name} made no PDF (exit code {r.returncode}). Restart Windows to finish any Edge update, or "
                "update Edge in edge://settings/help")
    return f"{name} made no PDF (exit code {r.returncode}). Update the browser, or install Google Chrome."


def make(data_path, out_pdf, letter=False):
    """Build the CV (or cover letter) PDF. Returns an error text, or None when the PDF was written."""
    out_pdf = os.path.abspath(out_pdf)
    with open(os.path.join(HERE, "profile.json"), encoding="utf-8-sig") as f:
        profile = json.load(f)
    with open(data_path, encoding="utf-8-sig") as f:
        t = json.load(f)
    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(build_letter(profile, t) if letter else build(profile, t))
        tmp = f.name
    try:
        return print_pdf(tmp, out_pdf)
    finally:
        os.remove(tmp)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    is_letter = sys.argv[1] == "--letter"
    data_path, out_pdf = sys.argv[1 + is_letter], os.path.abspath(sys.argv[2 + is_letter])
    error = make(data_path, out_pdf, is_letter)
    if error:
        sys.exit(error)
    print(out_pdf)

if __name__ == "__main__":
    main()
