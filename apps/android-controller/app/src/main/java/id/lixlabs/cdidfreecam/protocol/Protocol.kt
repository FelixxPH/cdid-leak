package id.lixlabs.cdidfreecam.protocol

import org.json.JSONArray
import org.json.JSONObject

object Protocol {
    const val VERSION = 1
    const val APP_ID = "cdid-freecam"
    const val DISCOVERY_PORT = 5005
    const val CONTROL_PORT = 5006
    const val MAX_PACKET_BYTES = 1024

    val ALLOWED_KEYS = setOf("W", "A", "S", "D", "Q", "E", "Z", "C", "R", "X")
    val ALLOWED_SPEEDS = setOf("slow", "normal", "fast")

    data class DiscoverAck(
        val name: String,
        val ip: String,
        val port: Int,
        val robloxFocused: Boolean,
    )

    data class RemoteMedia(
        val id: String,
        val kind: String,
        val name: String,
        val url: String,
    )

    data class StatusPacket(
        val robloxFocused: Boolean,
        val robloxRunning: Boolean,
        val connected: Boolean,
        val autoFreecamTriggered: Boolean,
        val recording: Boolean,
        val pingTs: Long?,
        val message: String,
        val lastMedia: RemoteMedia?,
        val previewUrl: String,
    )

    fun encodeDiscover(): ByteArray =
        JSONObject()
            .put("v", VERSION)
            .put("type", "discover")
            .put("app", APP_ID)
            .toString()
            .toByteArray(Charsets.UTF_8)

    fun encodeHello(
        clientId: String,
        autoFreecam: Boolean,
        lookHoldRmb: Boolean,
    ): ByteArray =
        JSONObject()
            .put("v", VERSION)
            .put("type", "hello")
            .put("client_id", clientId.take(64))
            .put("auto_freecam", autoFreecam)
            .put("look_hold_rmb", lookHoldRmb)
            .toString()
            .toByteArray(Charsets.UTF_8)

    fun encodeInput(
        seq: Long,
        ts: Long,
        keys: Set<String>,
        gyroDx: Float,
        gyroDy: Float,
        gyroOn: Boolean,
        speed: String,
        lookHoldRmb: Boolean,
        zoomDelta: Int = 0,
    ): ByteArray {
        val arr = JSONArray()
        for (k in keys) {
            if (k in ALLOWED_KEYS) arr.put(k)
        }
        val safeSpeed = if (speed in ALLOWED_SPEEDS) speed else "normal"
        val dx = if (gyroDx.isFinite()) gyroDx.coerceIn(-120f, 120f) else 0f
        val dy = if (gyroDy.isFinite()) gyroDy.coerceIn(-120f, 120f) else 0f

        return JSONObject()
            .put("v", VERSION)
            .put("type", "input")
            .put("seq", seq)
            .put("ts", ts)
            .put("keys", arr)
            .put("gyro_dx", dx.toDouble())
            .put("gyro_dy", dy.toDouble())
            .put("gyro_on", gyroOn)
            .put("speed", safeSpeed)
            .put("look_hold_rmb", lookHoldRmb)
            .put("zoom_delta", zoomDelta.coerceIn(-6, 6))
            .toString()
            .toByteArray(Charsets.UTF_8)
    }

    fun encodeAction(
        seq: Long,
        ts: Long,
        action: String,
        aspect: String? = null,
    ): ByteArray {
        val obj = JSONObject()
            .put("v", VERSION)
            .put("type", "action")
            .put("seq", seq)
            .put("ts", ts)
            .put("action", action)
        if (!aspect.isNullOrEmpty()) {
            obj.put("aspect", aspect)
        }
        return obj.toString().toByteArray(Charsets.UTF_8)
    }

    fun encodePing(ts: Long): ByteArray =
        JSONObject()
            .put("v", VERSION)
            .put("type", "ping")
            .put("ts", ts)
            .toString()
            .toByteArray(Charsets.UTF_8)

    fun encodeBye(): ByteArray =
        JSONObject()
            .put("v", VERSION)
            .put("type", "bye")
            .toString()
            .toByteArray(Charsets.UTF_8)

    fun parseDiscoverAck(bytes: ByteArray, length: Int): DiscoverAck? {
        if (length <= 0 || length > MAX_PACKET_BYTES) return null
        return try {
            val obj = JSONObject(String(bytes, 0, length, Charsets.UTF_8))
            if (obj.optInt("v") != VERSION) return null
            if (obj.optString("type") != "discover_ack") return null
            if (obj.optString("app") != APP_ID) return null
            val ip = obj.optString("ip").trim()
            val port = obj.optInt("port", -1)
            if (ip.isEmpty() || port !in 1..65535) return null
            DiscoverAck(
                name = obj.optString("name", "PC"),
                ip = ip,
                port = port,
                robloxFocused = obj.optBoolean("roblox_focused", false),
            )
        } catch (_: Exception) {
            null
        }
    }

    fun parseStatus(bytes: ByteArray, length: Int): StatusPacket? {
        if (length <= 0 || length > MAX_PACKET_BYTES) return null
        return try {
            val obj = JSONObject(String(bytes, 0, length, Charsets.UTF_8))
            if (obj.optInt("v") != VERSION) return null
            if (obj.optString("type") != "status") return null
            val pingTs = if (obj.has("ping_ts")) obj.optLong("ping_ts") else null
            val mediaObj = obj.optJSONObject("last_media")
            val remoteMedia = if (mediaObj != null) {
                val id = mediaObj.optString("id")
                val url = mediaObj.optString("url")
                if (id.isNotEmpty() && url.isNotEmpty()) {
                    RemoteMedia(
                        id = id,
                        kind = mediaObj.optString("kind", "photo"),
                        name = mediaObj.optString("name", id),
                        url = url,
                    )
                } else {
                    null
                }
            } else {
                null
            }
            StatusPacket(
                robloxFocused = obj.optBoolean("roblox_focused", false),
                robloxRunning = obj.optBoolean("roblox_running", false),
                connected = obj.optBoolean("connected", false),
                autoFreecamTriggered = obj.optBoolean("auto_freecam_triggered", false),
                recording = obj.optBoolean("recording", false),
                pingTs = pingTs,
                message = obj.optString("message", ""),
                lastMedia = remoteMedia,
                previewUrl = obj.optString("preview_url", ""),
            )
        } catch (_: Exception) {
            null
        }
    }
}
