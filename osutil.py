"""Everything that differs between Windows, macOS, Linux and Android, in one place.

bot.py, cv.py and backend.py call these helpers instead of Windows-only functions such as os.startfile,
tasklist, taskkill or schtasks. Standard library only, like the bot.

On Android the app (android/) imports this module before anything else and fills in HOOKS with functions
written in Kotlin (open a file, pick a file, make a PDF, Auto-run). There is no second process there: the
bot runs on a thread of the app (see backend.InProcessRun).
"""
import os
import plistlib
import shutil
import signal
import subprocess
import sys
import webbrowser

ANDROID = hasattr(sys, "getandroidapilevel")
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
LINUX = not (ANDROID or WINDOWS or MAC)
NAME = "Android" if ANDROID else "Windows" if WINDOWS else "macOS" if MAC else "Linux"
# Android apps cannot start a second Python process, so runs and PDFs happen inside this one.
IN_PROCESS = ANDROID
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
APP_ID = "com.codeprojects.jobhunter"
TASK = "Remote Job Hunter"  # the Windows Task Scheduler name, kept for existing installs

# Filled in by the Android app: open_file(path), open_url(url), pick_file() -> path or None,
# make_pdf(html_path, pdf_path) -> error or None, autorun_state() -> "on"/"off"/None, set_autorun(on) -> error or None.
HOOKS = {}


def data_dir():
    """Where the installed app keeps your config, profile, CVs and tracker."""
    if ANDROID:
        return os.environ.get("JOBHUNTER_HOME") or os.path.join(os.path.expanduser("~"), "Job Hunter")
    if WINDOWS:
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Job Hunter")
    if MAC:
        return os.path.expanduser("~/Library/Application Support/Job Hunter")
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "job-hunter")


# ---------- opening files, folders and links ----------

def open_url(url):
    if HOOKS.get("open_url"):
        HOOKS["open_url"](url)
        return True
    return webbrowser.open(url)


def open_file(path):
    """Open a file or folder with the program the system uses for it."""
    if HOOKS.get("open_file"):
        return HOOKS["open_file"](path) is not False
    if WINDOWS:
        os.startfile(path)
    elif MAC:
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def edit_text(path):
    """Open a text file (profile.json) in a text editor."""
    if WINDOWS:
        subprocess.Popen(["notepad.exe", path])
        return True
    if MAC:
        subprocess.Popen(["open", "-t", path])
        return True
    return open_file(path)


def light_theme():
    """True when the system uses light colours, so the window does not flash dark while it loads."""
    try:
        if WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return bool(winreg.QueryValueEx(k, "AppsUseLightTheme")[0])
        if MAC:
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True,
                               timeout=5)
            return "dark" not in r.stdout.lower()
        if LINUX and shutil.which("gsettings"):
            r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                               capture_output=True, text=True, timeout=5)
            return "dark" not in r.stdout.lower()
    except (ImportError, OSError, subprocess.SubprocessError):
        pass
    return False


# ---------- processes ----------

def process_name(pid):
    """Lower-case program name of a running process, "" when it is not running (or not ours to see)."""
    if WINDOWS:
        try:
            r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                               text=True, creationflags=NO_WINDOW, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return ""
        return r.stdout.split(",")[0].strip().strip('"').lower()
    try:
        os.kill(pid, 0)
    except (OSError, ValueError):  # gone, or another user's process: not one of our runs
        return ""
    if ANDROID:
        return "jobhunter" if pid == os.getpid() else ""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return f.read().replace(b"\0", b" ").decode(errors="replace").lower()
    except OSError:
        pass
    try:
        r = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, timeout=10)
        return r.stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return ""


def is_bot_process(pid):
    """True when pid is a running Job Hunter or Python process (PIDs are reused, so check the program too)."""
    name = process_name(pid)
    if not name:
        return False
    if WINDOWS:
        return name in ("python.exe", "pythonw.exe", "jobhunter.exe")
    return any(word in name for word in ("python", "jobhunter", "job-hunter", "bot.py"))


def popen_options():
    """Extra subprocess.Popen options so a run and everything it starts can be stopped together."""
    return {"creationflags": NO_WINDOW} if WINDOWS else {"start_new_session": True}


def kill_tree(pid):
    """Stop a run and the browser it may have started for a PDF."""
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW,
                       timeout=15)
        return
    for kill in (lambda: os.killpg(os.getpgid(pid), signal.SIGTERM), lambda: os.kill(pid, signal.SIGTERM)):
        try:
            kill()
            return
        except (OSError, AttributeError):
            continue


# ---------- Auto-run every 30 minutes ----------
# Windows: Task Scheduler. macOS: a LaunchAgent. Linux: a systemd user timer. Android: WorkManager (Kotlin).

def _launch_agent():
    return os.path.expanduser(f"~/Library/LaunchAgents/{APP_ID}.plist")


def _systemd_dir():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "systemd", "user")


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=15)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)
    return r.returncode, (r.stderr or r.stdout).strip()


def autorun_state():
    """"on", "off", or None when Auto-run was never set up (or cannot be read)."""
    if HOOKS.get("autorun_state"):
        return HOOKS["autorun_state"]()
    if WINDOWS:
        code, out = _run(["schtasks", "/Query", "/TN", TASK, "/FO", "CSV", "/NH"])
        return None if code else ("off" if "Disabled" in out else "on")
    if MAC:
        if not os.path.exists(_launch_agent()):
            return None
        code, _ = _run(["launchctl", "print", f"gui/{os.getuid()}/{APP_ID}"])
        return "off" if code else "on"
    if not os.path.exists(os.path.join(_systemd_dir(), "job-hunter.timer")):
        return None
    code, out = _run(["systemctl", "--user", "is-enabled", "job-hunter.timer"])
    return "on" if out.strip() == "enabled" else "off"


def set_autorun(on, command, home):
    """Turn the 30-minute run on or off. command: the bot command as a list. Returns an error text or None."""
    if HOOKS.get("set_autorun"):
        return HOOKS["set_autorun"](bool(on))
    if WINDOWS:
        line = subprocess.list2cmdline(command)
        if autorun_state() is None:
            if not on:
                return None
            code, out = _run(["schtasks", "/Create", "/TN", TASK, "/SC", "MINUTE", "/MO", "30", "/TR", line, "/F"])
        else:
            code, out = _run(["schtasks", "/Change", "/TN", TASK, "/ENABLE" if on else "/DISABLE"])
        return (out or "Windows could not change the Auto-run task.") if code else None
    if MAC:
        plist, target = _launch_agent(), f"gui/{os.getuid()}"
        if on:
            os.makedirs(os.path.dirname(plist), exist_ok=True)
            with open(plist, "wb") as f:
                plistlib.dump({"Label": APP_ID, "ProgramArguments": command, "StartInterval": 1800,
                               "EnvironmentVariables": {"JOBHUNTER_HOME": home}, "RunAtLoad": False,
                               "StandardOutPath": "/dev/null", "StandardErrorPath": "/dev/null"}, f)
            _run(["launchctl", "bootout", f"{target}/{APP_ID}"])  # reload the new settings
            code, out = _run(["launchctl", "bootstrap", target, plist])
            return (out or "macOS could not start the Auto-run agent.") if code else None
        if os.path.exists(plist):
            _run(["launchctl", "bootout", f"{target}/{APP_ID}"])
        return None
    if not shutil.which("systemctl"):
        return "Auto-run needs systemd (standard on Ubuntu). Add a cron job instead: " + " ".join(command)
    unit_dir = _systemd_dir()
    if on:
        os.makedirs(unit_dir, exist_ok=True)
        exec_line = " ".join(f'"{c}"' if " " in c else c for c in command)
        with open(os.path.join(unit_dir, "job-hunter.service"), "w", encoding="utf-8") as f:
            f.write(f"[Unit]\nDescription=Job Hunter search run\n\n[Service]\nType=oneshot\n"
                    f'Environment="JOBHUNTER_HOME={home}"\nExecStart={exec_line}\n')
        with open(os.path.join(unit_dir, "job-hunter.timer"), "w", encoding="utf-8") as f:
            f.write("[Unit]\nDescription=Run Job Hunter every 30 minutes\n\n[Timer]\nOnBootSec=5min\n"
                    "OnUnitActiveSec=30min\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n")
        _run(["systemctl", "--user", "daemon-reload"])
        code, out = _run(["systemctl", "--user", "enable", "--now", "job-hunter.timer"])
    else:
        if autorun_state() is None:
            return None
        code, out = _run(["systemctl", "--user", "disable", "--now", "job-hunter.timer"])
    return (out or "systemd could not change the Auto-run timer.") if code else None


# ---------- PDF ----------

def pdf_browsers():
    """Chromium-based browsers that can print a page to PDF without a window, best first."""
    if WINDOWS:
        found = [os.path.join(os.environ.get(v, ""), p)
                 for p in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                           r"BraveSoftware\Brave-Browser\Application\brave.exe")
                 for v in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")]
    elif MAC:
        apps = ("Google Chrome.app/Contents/MacOS/Google Chrome", "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "Chromium.app/Contents/MacOS/Chromium", "Brave Browser.app/Contents/MacOS/Brave Browser")
        found = [os.path.join(base, a) for a in apps for base in ("/Applications", os.path.expanduser("~/Applications"))]
    else:
        found = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                                                 "microsoft-edge", "microsoft-edge-stable", "brave-browser")]
        found += ["/snap/bin/chromium"]
    return [p for p in dict.fromkeys(found) if p and os.path.isfile(p)]


def snap_folder(exe):
    """A Snap browser (Ubuntu's Chromium) cannot read /tmp or hidden folders in your home. It can use its own
    ~/snap/<name>/common folder, so the page and the PDF go there first. None for other browsers."""
    if not LINUX:
        return None
    try:
        snap = os.path.realpath(exe).startswith("/snap/") or exe.startswith("/snap/")
        if not snap and os.path.getsize(exe) < 20000:  # Ubuntu's chromium-browser is a script that starts the snap
            with open(exe, "rb") as f:
                snap = b"/snap/" in f.read()
    except OSError:
        return None
    if not snap:
        return None
    name = "chromium" if "chrom" in os.path.basename(exe) else os.path.basename(exe)
    return os.path.expanduser(f"~/snap/{name}/common/job-hunter")


def pdf_help():
    """What to install when no browser can make PDFs."""
    if MAC:
        return "Install Google Chrome (free) from https://www.google.com/chrome, then try again."
    if LINUX:
        return ("Install Google Chrome from https://www.google.com/chrome, or Chromium:  sudo snap install chromium  "
                "then try again.")
    return "Microsoft Edge not found. Install it from https://www.microsoft.com/edge"
