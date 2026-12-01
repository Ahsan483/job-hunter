# Job Hunter for Android

The same app as on the desktop, as an APK you install yourself (no Play Store, free):

- **Engine:** `bot.py`, `backend.py`, `cv.py` and `osutil.py` from the repo root, run inside the app by
  [Chaquopy](https://chaquo.com/chaquopy/) (free, MIT). A run is a thread of the app instead of a second process.
- **Window:** the React page from `ui/dist`, shown in a WebView. `MainActivity.kt` gives it the same
  `window.pywebview.api` that pywebview gives it on the desktop; `src/main/python/android_app.py` passes each call
  to `backend.Api`.
- **Phone parts** (`Host.kt`): links and files open in other apps, Upload my CV uses the system file picker,
  PDFs are printed by an offscreen WebView (`PdfMaker.kt`), and Auto-run is a WorkManager job (`AutoRunWorker.kt`).

## Build

Needs JDK 17, the Android SDK (Android Studio installs it), Gradle 8.11+, Python 3.12 and Node.js 20+.

```
cd ui && npm ci && npm run build && cd ..
cd android && gradle assembleRelease
```

The APK is `android/app/build/outputs/apk/release/app-release.apk`. GitHub Actions builds it for every pull
request and publishes it as `JobHunter.apk` with every `v*` release.

## Signing key (once)

Android only installs an update over an older version when both are signed with the same key. Make one key and
keep it safe (losing it means users must uninstall and reinstall):

```
keytool -genkeypair -v -keystore jobhunter-release.jks -alias jobhunter -keyalg RSA -keysize 4096 -validity 10000
```

Then add four repository secrets (GitHub → Settings → Secrets and variables → Actions):

| Secret | Value |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | the file as base64: `base64 -w0 jobhunter-release.jks` (PowerShell: `[Convert]::ToBase64String([IO.File]::ReadAllBytes("jobhunter-release.jks"))`) |
| `ANDROID_KEYSTORE_PASSWORD` | the keystore password |
| `ANDROID_KEY_ALIAS` | `jobhunter` |
| `ANDROID_KEY_PASSWORD` | the key password |

Without them the APK is signed with a debug key that changes on every build.
