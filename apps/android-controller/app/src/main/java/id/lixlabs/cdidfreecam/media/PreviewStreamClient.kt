package id.lixlabs.cdidfreecam.media

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicBoolean

class PreviewStreamClient(
    private val onFrame: (Bitmap?) -> Unit,
) {
    private val running = AtomicBoolean(false)

    @Volatile
    private var currentUrl: String = ""

    private var worker: Thread? = null

    fun setUrl(url: String) {
        currentUrl = url.trim()
    }

    fun start() {
        if (!running.compareAndSet(false, true)) return
        worker = Thread(::loop, "fc-preview-stream").apply {
            isDaemon = true
            start()
        }
    }

    fun stop() {
        if (!running.compareAndSet(true, false)) return
        worker?.interrupt()
        worker = null
        onFrame(null)
    }

    private fun loop() {
        while (running.get()) {
            val url = currentUrl
            if (url.isEmpty()) {
                sleepQuiet(150L)
                continue
            }
            val startMs = System.currentTimeMillis()
            val bmp = runCatching { fetchFrame(url) }.getOrNull()
            if (bmp != null && running.get()) {
                onFrame(bmp)
            }
            val elapsed = System.currentTimeMillis() - startMs
            val waitMs = (FRAME_INTERVAL_MS - elapsed).coerceAtLeast(16L)
            sleepQuiet(waitMs)
        }
    }

    private fun fetchFrame(urlStr: String): Bitmap? {
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            connectTimeout = 1500
            readTimeout = 1500
            useCaches = false
            requestMethod = "GET"
        }
        return try {
            if (conn.responseCode != HttpURLConnection.HTTP_OK) return null
            val bytes = conn.inputStream.use { it.readBytes() }
            if (bytes.isEmpty()) return null
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        } finally {
            conn.disconnect()
        }
    }

    private fun sleepQuiet(ms: Long) {
        try {
            Thread.sleep(ms)
        } catch (_: InterruptedException) {
        }
    }

    companion object {
        private const val FRAME_INTERVAL_MS = 55L
    }
}
