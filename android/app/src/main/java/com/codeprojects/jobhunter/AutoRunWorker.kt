package com.codeprojects.jobhunter

import android.app.Application
import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/** One Auto-run in the background: finds new jobs and drafts the best matches, like the desktop's timer. */
class AutoRunWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val app = applicationContext as Application
        if (!Python.isStarted()) Python.start(AndroidPlatform(app))
        return try {
            Python.getInstance().getModule("android_app")
                .callAttr("run_bot", JobHunterApp.home(app), Host(app, null))
            Result.success()
        } catch (e: Exception) {
            Result.failure()
        }
    }

    companion object {
        const val NAME = "jobhunter-autorun"
    }
}
