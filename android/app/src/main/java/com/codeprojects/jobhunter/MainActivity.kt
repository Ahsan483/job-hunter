package com.codeprojects.jobhunter

import android.annotation.SuppressLint
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.util.Log
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebViewAssetLoader
import com.chaquo.python.PyException
import com.chaquo.python.Python
import org.json.JSONObject
import java.io.File
import java.util.concurrent.CompletableFuture
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** The window: ui/dist in a WebView, talking to the Python engine the way pywebview does on the desktop. */
class MainActivity : ComponentActivity() {
    lateinit var web: WebView
        private set
    private val pool = Executors.newCachedThreadPool()
    private var picked: CompletableFuture<String?>? = null
    private val picker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        picked?.complete(uri?.let { copyToCache(it) })
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        setContentView(web)
        // Keep the page clear of the status bar, the navigation bar and the keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(web) { v, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime())
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }

        Python.getInstance().getModule("android_app")
            .callAttr("start", JobHunterApp.home(application), Host(application, this))

        val assets = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.addJavascriptInterface(Bridge(), "JobHunterAndroid")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                assets.shouldInterceptRequest(request.url)

            // Links to job pages open in the phone's browser, not inside the app.
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (request.url.host == ASSET_HOST) return false
                Host(application, null).openUrl(request.url.toString())
                return true
            }

            override fun onPageFinished(view: WebView, url: String?) {
                view.evaluateJavascript(SHIM, null)
            }
        }
        web.loadUrl("https://$ASSET_HOST/assets/ui/index.html")
        if (intent.getBooleanExtra("selftest", false)) selfTest()
    }

    /** The release build's check on an emulator: a PDF CV and a real search. Results go to the log (JHSELFTEST). */
    private fun selfTest() = pool.execute {
        val lines = try {
            Python.getInstance().getModule("android_app").callAttr("self_test").asList().map { it.toString() }
        } catch (e: PyException) {
            listOf("FAIL  self test: ${e.message}")
        }
        lines.forEach { Log.i("JHSELFTEST", it) }
        Log.i("JHSELFTEST", if (lines.all { it.startsWith("PASS") }) "SELFTEST OK" else "SELFTEST FAILED")
    }

    override fun onDestroy() {
        picked?.complete(null)
        super.onDestroy()
    }

    /** Called from the page's script. Each call runs on a background thread, like pywebview's. */
    inner class Bridge {
        @JavascriptInterface
        fun call(id: Int, name: String, argsJson: String) {
            pool.execute {
                val (ok, value) = try {
                    true to Python.getInstance().getModule("android_app").callAttr("call", name, argsJson).toString()
                } catch (e: PyException) {
                    val message = e.message?.substringAfter(": ") ?: "Something went wrong inside Job Hunter."
                    false to JSONObject.quote(message)
                }
                web.post { web.evaluateJavascript("window.__jhResolve($id, $ok, $value)", null) }
            }
        }
    }

    /** The system file picker. Blocks the calling (Python) thread until the user picks a file or backs out. */
    fun pickFile(): String? {
        val future = CompletableFuture<String?>()
        picked = future
        runOnUiThread { picker.launch(CV_TYPES) }
        return try {
            future.get(30, TimeUnit.MINUTES)
        } catch (_: Exception) {
            null
        }
    }

    private fun copyToCache(uri: Uri): String? = try {
        var name = "cv"
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) name = c.getString(0) ?: name
        }
        val dir = File(cacheDir, "picked").apply { mkdirs() }
        val file = File(dir, name.replace(Regex("""[\\/:*?"<>|]"""), "_"))
        contentResolver.openInputStream(uri)!!.use { input -> file.outputStream().use { input.copyTo(it) } }
        file.absolutePath
    } catch (_: Exception) {
        null
    }

    companion object {
        const val ASSET_HOST = "appassets.androidplatform.net"
        val CV_TYPES = arrayOf(
            "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword", "text/plain",
        )

        // Defines window.pywebview.api (each call returns a Promise), then tells the page it is ready.
        val SHIM = """
            (function () {
              if (window.pywebview) return;
              var next = 0, waiting = {};
              window.__jhResolve = function (id, ok, value) {
                var w = waiting[id]; if (!w) return; delete waiting[id];
                if (ok) w[0](value); else w[1](new Error(value));
              };
              var api = new Proxy({}, { get: function (_, name) {
                if (name === 'then' || typeof name !== 'string') return undefined;
                return function () {
                  var args = Array.prototype.slice.call(arguments);
                  return new Promise(function (resolve, reject) {
                    var id = ++next; waiting[id] = [resolve, reject];
                    JobHunterAndroid.call(id, name, JSON.stringify(args));
                  });
                };
              }});
              window.pywebview = { api: api };
              window.dispatchEvent(new Event('pywebviewready'));
            })();
        """.trimIndent()
    }
}
