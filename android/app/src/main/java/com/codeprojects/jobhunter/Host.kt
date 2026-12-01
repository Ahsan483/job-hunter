package com.codeprojects.jobhunter

import android.app.Application
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.webkit.MimeTypeMap
import androidx.core.content.FileProvider
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.WorkManager
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * What Python asks Android to do (osutil.HOOKS in android_app.py). Python calls these on its own threads,
 * so each one may block; anything that touches a view is posted to the main thread.
 */
class Host(private val app: Application, private val activity: MainActivity?) {
    private val main = Handler(Looper.getMainLooper())
    private val prefs = app.getSharedPreferences("jobhunter", Context.MODE_PRIVATE)

    /** Run JavaScript in the window (backend.Api sends its live events this way). */
    fun evaluate(script: String) {
        val view = activity?.web ?: return
        main.post { view.evaluateJavascript(script, null) }
    }

    fun openUrl(url: String) {
        try {
            app.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: ActivityNotFoundException) {
        }
    }

    /** Open a CV, cover letter or the tracker with the app the phone uses for it. False for folders. */
    fun openFile(path: String): Boolean {
        val file = File(path)
        if (!file.isFile) return false
        val uri = FileProvider.getUriForFile(app, "${app.packageName}.files", file)
        val type = MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase()) ?: when (file.extension.lowercase()) {
            "csv" -> "text/csv"
            "json", "txt", "log" -> "text/plain"
            else -> "*/*"
        }
        val view = Intent(Intent.ACTION_VIEW).setDataAndType(uri, type)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        return try {
            app.startActivity(Intent.createChooser(view, file.name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            true
        } catch (_: ActivityNotFoundException) {
            false
        }
    }

    /** The system file picker; returns a copy of the chosen CV in the app's cache, or null. */
    fun pickFile(): String? = activity?.pickFile()

    /** Print a CV page to PDF with an offscreen WebView. Returns an error message, or null when it worked. */
    fun makePdf(htmlFile: String, outPdf: String): String? = PdfMaker(app).make(htmlFile, outPdf)

    // ----- Auto-run: a WorkManager job every 30 minutes (Android may delay it to save battery) -----

    fun autorunState(): String? = when {
        !prefs.contains("autorun") -> null
        prefs.getBoolean("autorun", false) -> "on"
        else -> "off"
    }

    fun setAutorun(on: Boolean): String? {
        val work = WorkManager.getInstance(app)
        if (on) {
            val request = PeriodicWorkRequestBuilder<AutoRunWorker>(30, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            work.enqueueUniquePeriodicWork(AutoRunWorker.NAME, ExistingPeriodicWorkPolicy.UPDATE, request)
        } else {
            work.cancelUniqueWork(AutoRunWorker.NAME)
        }
        prefs.edit().putBoolean("autorun", on).apply()
        return null
    }
}
