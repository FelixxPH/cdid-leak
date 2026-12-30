package id.lixlabs.cdidfreecam.media

import android.content.ContentValues
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import id.lixlabs.cdidfreecam.protocol.Protocol
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.Collections

data class SavedMedia(
    val id: String,
    val kind: String,
    val name: String,
    val uri: Uri,
    val thumbnail: Bitmap?,
)

class MediaSyncManager(
    private val context: Context,
    private val onSaved: (SavedMedia) -> Unit,
) {
    private val seenIds = Collections.synchronizedSet(mutableSetOf<String>())

    fun fetchIfNew(media: Protocol.RemoteMedia) {
        if (media.id.isBlank() || media.url.isBlank()) return
        if (!seenIds.add(media.id)) return

        Thread({
            val saved = runCatching { downloadAndSave(media) }.getOrNull()
            if (saved != null) {
                onSaved(saved)
            } else {
                seenIds.remove(media.id)
            }
        }, "fc-media-sync").apply {
            isDaemon = true
            start()
        }
    }

    private fun downloadAndSave(media: Protocol.RemoteMedia): SavedMedia? {
        val conn = (URL(media.url).openConnection() as HttpURLConnection).apply {
            connectTimeout = 4000
            readTimeout = 20000
            requestMethod = "GET"
        }
        return try {
            if (conn.responseCode != HttpURLConnection.HTTP_OK) return null
            val tmpFile = File(context.cacheDir, "fc_${media.id}")
            conn.inputStream.use { input ->
                FileOutputStream(tmpFile).use { output ->
                    input.copyTo(output, bufferSize = 65536)
                }
            }
            if (tmpFile.length() <= 0L) {
                tmpFile.delete()
                return null
            }

            val isVideo = media.kind == "video"
            val savedUri = saveToGallery(tmpFile, media.name, isVideo) ?: return null
            val thumb = if (isVideo) {
                extractVideoThumb(tmpFile)
            } else {
                decodePhotoThumb(tmpFile)
            }
            tmpFile.delete()
            SavedMedia(
                id = media.id,
                kind = media.kind,
                name = media.name,
                uri = savedUri,
                thumbnail = thumb,
            )
        } finally {
            conn.disconnect()
        }
    }

    private fun saveToGallery(file: File, displayName: String, isVideo: Boolean): Uri? {
        val mime = if (isVideo) "video/mp4" else "image/png"
        val resolver = context.contentResolver

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val collection = if (isVideo) {
                MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
            } else {
                MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
            }
            val relPath = if (isVideo) {
                "${Environment.DIRECTORY_MOVIES}/CDID Freecam"
            } else {
                "${Environment.DIRECTORY_PICTURES}/CDID Freecam"
            }
            val values = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, displayName)
                put(MediaStore.MediaColumns.MIME_TYPE, mime)
                put(MediaStore.MediaColumns.RELATIVE_PATH, relPath)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val uri = resolver.insert(collection, values) ?: return null
            return try {
                resolver.openOutputStream(uri)?.use { out ->
                    file.inputStream().use { inp -> inp.copyTo(out, bufferSize = 65536) }
                } ?: return null
                values.clear()
                values.put(MediaStore.MediaColumns.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
                uri
            } catch (_: Exception) {
                resolver.delete(uri, null, null)
                null
            }
        }

        val dirType = if (isVideo) Environment.DIRECTORY_MOVIES else Environment.DIRECTORY_PICTURES
        val targetDir = File(context.getExternalFilesDir(dirType), "CDID Freecam")
        targetDir.mkdirs()
        val dest = File(targetDir, displayName)
        file.copyTo(dest, overwrite = true)
        return Uri.fromFile(dest)
    }

    private fun decodePhotoThumb(file: File): Bitmap? {
        return runCatching {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.absolutePath, bounds)
            var sample = 1
            while (bounds.outWidth / sample > 240 || bounds.outHeight / sample > 240) {
                sample *= 2
            }
            val opts = BitmapFactory.Options().apply { inSampleSize = sample }
            BitmapFactory.decodeFile(file.absolutePath, opts)
        }.getOrNull()
    }

    private fun extractVideoThumb(file: File): Bitmap? {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(file.absolutePath)
            retriever.getFrameAtTime(0L)
        } catch (_: Exception) {
            null
        } finally {
            runCatching { retriever.release() }
        }
    }
}
