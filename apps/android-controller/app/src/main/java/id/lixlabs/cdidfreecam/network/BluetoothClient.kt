package id.lixlabs.cdidfreecam.network

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.SystemClock
import androidx.core.content.ContextCompat
import id.lixlabs.cdidfreecam.protocol.Protocol
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStream
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

class BluetoothClient(
    private val context: Context,
    private val gyroDeltaProvider: () -> Pair<Float, Float>,
    private val zoomDeltaProvider: () -> Int,
    private val keysProvider: () -> Set<String>,
    private val speedProvider: () -> String,
    private val gyroOnProvider: () -> Boolean,
    private val autoFreecamProvider: () -> Boolean,
    private val lookHoldRmbProvider: () -> Boolean,
    private val onState: (ConnectionState) -> Unit,
) {
    private val running = AtomicBoolean(false)
    private val seq = AtomicLong(1L)
    private val clientId = UUID.randomUUID().toString().take(16)

    @Volatile
    private var socket: BluetoothSocket? = null

    @Volatile
    private var outStream: OutputStream? = null

    @Volatile
    var isConnected: Boolean = false
        private set

    private var worker: Thread? = null

    fun start() {
        if (!running.compareAndSet(false, true)) return
        worker = Thread(::loop, "fc-bt-client").apply {
            isDaemon = true
            start()
        }
    }

    fun stop() {
        if (!running.compareAndSet(true, false)) return
        runCatching { outStream?.write(Protocol.encodeBye() + "\n".toByteArray()) }
        closeSocket()
        worker?.interrupt()
        worker = null
    }

    fun sendAction(action: String, aspect: String? = null) {
        val out = outStream ?: return
        val payload = Protocol.encodeAction(
            seq = seq.getAndIncrement(),
            ts = SystemClock.elapsedRealtime(),
            action = action,
            aspect = aspect,
        )
        Thread {
            writeLine(out, payload)
        }.start()
    }

    private fun hasPermission(): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            ContextCompat.checkSelfPermission(
                context,
                android.Manifest.permission.BLUETOOTH_CONNECT,
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    @SuppressLint("MissingPermission")
    private fun loop() {
        while (running.get()) {
            if (!hasPermission()) {
                sleepQuiet(3000L)
                continue
            }
            val adapter = getAdapter()
            if (adapter == null || !adapter.isEnabled) {
                sleepQuiet(3000L)
                continue
            }

            val bonded = runCatching { adapter.bondedDevices?.toList().orEmpty() }.getOrDefault(emptyList())
            for (device in bonded) {
                if (!running.get()) break
                val connected = tryConnect(device)
                if (connected != null) {
                    handleSession(connected, device.name ?: "PC")
                }
            }
            sleepQuiet(4000L)
        }
    }

    private fun getAdapter(): BluetoothAdapter? {
        return runCatching {
            val mgr = context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
            mgr?.adapter
        }.getOrNull()
    }

    @SuppressLint("MissingPermission")
    private fun tryConnect(device: BluetoothDevice): BluetoothSocket? {
        return runCatching {
            val method = device.javaClass.getMethod("createInsecureRfcommSocket", Int::class.javaPrimitiveType)
            val s = method.invoke(device, RFCOMM_CHANNEL) as BluetoothSocket
            s.connect()
            s
        }.getOrNull()
    }

    private fun handleSession(sock: BluetoothSocket, pcName: String) {
        socket = sock
        val out = runCatching { sock.outputStream }.getOrNull() ?: return
        outStream = out
        isConnected = true

        val readerThread = Thread({
            var st = ConnectionState(connected = true, transport = "BT", pcName = pcName, pcIp = pcName)
            onState(st)
            runCatching {
                BufferedReader(InputStreamReader(sock.inputStream, Charsets.UTF_8)).use { br ->
                    while (running.get()) {
                        val line = br.readLine() ?: break
                        val bytes = line.toByteArray(Charsets.UTF_8)
                        val parsed = Protocol.parseStatus(bytes, bytes.size) ?: continue
                        val now = SystemClock.elapsedRealtime()
                        val rtt = parsed.pingTs?.let { (now - it).coerceAtLeast(0L) } ?: st.latencyMs
                        st = st.copy(
                            connected = true,
                            transport = "BT",
                            pcName = pcName,
                            pcIp = pcName,
                            latencyMs = rtt,
                            robloxFocused = parsed.robloxFocused,
                            robloxRunning = parsed.robloxRunning,
                            recording = parsed.recording,
                            message = parsed.message,
                        )
                        onState(st)
                    }
                }
            }
        }, "fc-bt-read").apply {
            isDaemon = true
            start()
        }

        writeLine(
            out,
            Protocol.encodeHello(
                clientId = clientId,
                autoFreecam = autoFreecamProvider(),
                lookHoldRmb = lookHoldRmbProvider(),
            ),
        )

        var nextPingAt = 0L
        while (running.get() && sock.isConnected) {
            val now = SystemClock.elapsedRealtime()
            val (dx, dy) = gyroDeltaProvider()
            val ok = writeLine(
                out,
                Protocol.encodeInput(
                    seq = seq.getAndIncrement(),
                    ts = now,
                    keys = keysProvider(),
                    gyroDx = dx,
                    gyroDy = dy,
                    gyroOn = gyroOnProvider(),
                    speed = speedProvider(),
                    lookHoldRmb = lookHoldRmbProvider(),
                    zoomDelta = zoomDeltaProvider(),
                ),
            )
            if (!ok) break
            if (now >= nextPingAt) {
                writeLine(out, Protocol.encodePing(now))
                nextPingAt = now + 1000L
            }
            sleepQuiet(16L)
        }

        isConnected = false
        outStream = null
        closeSocket()
        readerThread.interrupt()
        onState(ConnectionState(connected = false, transport = "BT", message = "Mencari PC..."))
    }

    private fun writeLine(out: OutputStream, payload: ByteArray): Boolean {
        return synchronized(out) {
            runCatching {
                out.write(payload)
                out.write('\n'.code)
                out.flush()
                true
            }.getOrDefault(false)
        }
    }

    private fun closeSocket() {
        runCatching { socket?.close() }
        socket = null
    }

    private fun sleepQuiet(ms: Long) {
        try {
            Thread.sleep(ms)
        } catch (_: InterruptedException) {
        }
    }

    companion object {
        private const val RFCOMM_CHANNEL = 4
    }
}
