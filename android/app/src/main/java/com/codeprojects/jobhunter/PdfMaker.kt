package com.codeprojects.jobhunter

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.print.PdfPrint
import android.print.PrintAttributes
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Turns cv.py's HTML page into an A4 PDF with an offscreen WebView (the phone's Chrome engine). */
class PdfMaker(private val context: Context) {
    fun make(htmlFile: String, outPdf: String): String? {
        val done = CountDownLatch(1)
        var error: String? = "Making the PDF took too long."
        val out = File(outPdf)
        out.parentFile?.mkdirs()
        Handler(Looper.getMainLooper()).post {
            try {
                val view = WebView(context)
                @Suppress("DEPRECATION")
                view.settings.allowFileAccess = true
                view.webViewClient = object : WebViewClient() {
                    private var printed = false
                    override fun onPageFinished(v: WebView, url: String?) {
                        if (printed) return
                        printed = true
                        val attributes = PrintAttributes.Builder()
                            .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                            .setResolution(PrintAttributes.Resolution("pdf", "pdf", 600, 600))
                            .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
                            .build()
                        try {
                            PdfPrint.write(v.createPrintDocumentAdapter("CV"), attributes, out) { e ->
                                error = e
                                v.destroy()
                                done.countDown()
                            }
                        } catch (t: Throwable) {
                            error = "Printing the PDF failed: ${t.message}"
                            v.destroy()
                            done.countDown()
                        }
                    }
                }
                view.loadUrl(File(htmlFile).toURI().toString())
            } catch (t: Throwable) {
                error = "Printing the PDF failed: ${t.message}"
                done.countDown()
            }
        }
        done.await(90, TimeUnit.SECONDS)
        return if (error == null && out.length() > 0) null else (error ?: "The PDF came out empty.")
    }
}
