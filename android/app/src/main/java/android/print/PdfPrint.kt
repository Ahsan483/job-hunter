package android.print

import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import java.io.File

/**
 * Writes a WebView's print output straight to a PDF file, without the print dialog.
 * It lives in android.print because the layout and write callbacks only have package-private constructors.
 */
object PdfPrint {
    fun write(adapter: PrintDocumentAdapter, attributes: PrintAttributes, out: File, done: (String?) -> Unit) {
        adapter.onLayout(null, attributes, null, object : PrintDocumentAdapter.LayoutResultCallback() {
            override fun onLayoutFinished(info: PrintDocumentInfo, changed: Boolean) {
                val fd = ParcelFileDescriptor.open(
                    out,
                    ParcelFileDescriptor.MODE_CREATE or ParcelFileDescriptor.MODE_TRUNCATE or
                        ParcelFileDescriptor.MODE_READ_WRITE,
                )
                adapter.onWrite(arrayOf(PageRange.ALL_PAGES), fd, CancellationSignal(),
                    object : PrintDocumentAdapter.WriteResultCallback() {
                        override fun onWriteFinished(pages: Array<PageRange>) {
                            fd.close()
                            done(null)
                        }

                        override fun onWriteFailed(error: CharSequence?) {
                            fd.close()
                            done(error?.toString() ?: "The PDF could not be written.")
                        }
                    })
            }

            override fun onLayoutFailed(error: CharSequence?) {
                done(error?.toString() ?: "The page could not be laid out for the PDF.")
            }
        }, null)
    }
}
