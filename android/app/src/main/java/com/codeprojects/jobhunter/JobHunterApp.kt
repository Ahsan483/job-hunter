package com.codeprojects.jobhunter

import android.app.Application
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

/** Starts Python once per process (the window and Auto-run share it). */
class JobHunterApp : Application() {
    override fun onCreate() {
        super.onCreate()
        if (!Python.isStarted()) Python.start(AndroidPlatform(this))
    }

    companion object {
        /** Keys, profile, CVs, tracker: the app's private folder (removed when the app is uninstalled). */
        fun home(app: Application): String = File(app.filesDir, "jobhunter").absolutePath
    }
}
