package id.lixlabs.cdidfreecam.network

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.os.SystemClock
import id.lixlabs.cdidfreecam.protocol.Protocol
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.SocketTimeoutException
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

data class ConnectionState(
    val connected: Boolean = false,
    val transport: String = "Wi-Fi",
    val pcName: String = "",
    val pcIp: String = "",
    val pcPort: Int = Protocol.CONTROL_PORT,
    val latencyMs: Long = -1L,
    val robloxFocused: Boolean = false,
    val robloxRunning: Boolean = false,
    val recording: Boolean = false,
    val lastMedia: Protocol.RemoteMedia? = null,
    val previewUrl: String = "",
    val message: String = "Mencari PC...",
)

class UdpClient(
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
    private var targetIp: String? = null

    @Volatile
    private var targetPort: Int = Protocol.CONTROL_PORT

    @Volatile
    private var pcName: String = ""

    @Volatile
    private var manualPinned = false

    @Volatile
    private var lastServerPacketAt = 0L

    @Volatile
    private var lastPingSentAt = 0L

    @Volatile
    private var state = ConnectionState()

    private var controlSocket: DatagramSocket? = null
    private var discoverySocket: DatagramSocket? = null
    private var multicastLock: WifiManager.MulticastLock? = null
    private var threads: List<Thread> = emptyList()

    fun start() {
        if (!running.compareAndSet(false, true)) return
        acquireMulticastLock()

        val ctrl = DatagramSocket().apply { soTimeout = 250 }
        val disc = DatagramSocket().apply {
            broadcast = true
            soTimeout = 350
        }
        bindSocketToWifi(ctrl)
        bindSocketToWifi(disc)
        controlSocket = ctrl
        discoverySocket = disc

        threads = listOf(
            Thread(::discoveryLoop, "fc-discover").apply { isDaemon = true; start() },
            Thread(::receiveLoop, "fc-recv").apply { isDaemon = true; start() },
            Thread(::sendLoop, "fc-send").apply { isDaemon = true; start() },
        )
    }

    fun stop() {
        if (!running.compareAndSet(true, false)) return
        sendImmediateBye()
        threads.forEach { it.interrupt() }
        threads = emptyList()
        runCatching { controlSocket?.close() }
        runCatching { discoverySocket?.close() }
        controlSocket = null
        discoverySocket = null
        releaseMulticastLock()
    }

    fun connectManual(ip: String, port: Int) {
        val cleanIp = ip.trim()
        if (cleanIp.isEmpty() || port !in 1..65535) return
        manualPinned = true
        targetIp = cleanIp
        targetPort = port
        pcName = cleanIp
        lastServerPacketAt = 0L
        emit(
            state.copy(
                connected = false,
                pcIp = cleanIp,
                pcPort = port,
                latencyMs = -1L,
                message = "Menghubungkan ke $cleanIp:$port...",
            ),
        )
        sendHello(cleanIp, port)
    }

    fun resumeAutoDiscovery() {
        sendImmediateBye()
        manualPinned = false
        targetIp = null
        pcName = ""
        lastServerPacketAt = 0L
        emit(ConnectionState(message = "Mencari PC di Wi-Fi lokal..."))
    }

    fun sendAction(action: String, aspect: String? = null) {
        val ip = targetIp ?: return
        val port = targetPort
        val payload = Protocol.encodeAction(
            seq = seq.getAndIncrement(),
            ts = SystemClock.elapsedRealtime(),
            action = action,
            aspect = aspect,
        )
        Thread {
            sendRaw(payload, ip, port)
        }.start()
    }

    private fun sendHello(ip: String, port: Int) {
        val payload = Protocol.encodeHello(
            clientId = clientId,
            autoFreecam = autoFreecamProvider(),
            lookHoldRmb = lookHoldRmbProvider(),
        )
        sendRaw(payload, ip, port)
    }

    private fun sendImmediateBye() {
        val ip = targetIp ?: return
        val sock = controlSocket ?: return
        val payload = Protocol.encodeBye()
        runCatching {
            val addr = InetAddress.getByName(ip)
            sock.send(DatagramPacket(payload, payload.size, addr, targetPort))
        }
    }

    private fun sendRaw(payload: ByteArray, ip: String, port: Int) {
        val sock = controlSocket ?: return
        runCatching {
            val addr = InetAddress.getByName(ip)
            sock.send(DatagramPacket(payload, payload.size, addr, port))
        }
    }

    private fun discoveryLoop() {
        val sock = discoverySocket ?: return
        val discoverPayload = Protocol.encodeDiscover()
        val buf = ByteArray(Protocol.MAX_PACKET_BYTES + 64)
        var attempt = 0

        while (running.get()) {
            if (!manualPinned && targetIp == null) {
                attempt += 1
                val targets = linkedSetOf<InetAddress>()
                runCatching { targets.add(InetAddress.getByName("255.255.255.255")) }
                targets.addAll(getInterfaceBroadcasts())
                for (addr in targets) {
                    runCatching {
                        sock.send(
                            DatagramPacket(
                                discoverPayload,
                                discoverPayload.size,
                                addr,
                                Protocol.DISCOVERY_PORT,
                            ),
                        )
                    }
                }

                // Fallback unicast /24 sweep when Wi-Fi router or hotspot blocks broadcast packets.
                if (attempt >= 2) {
                    getLocalIpv4Prefixes().forEach { prefix ->
                        for (host in 1..254) {
                            if (!running.get() || manualPinned || targetIp != null) break
                            runCatching {
                                val target = InetAddress.getByName("$prefix.$host")
                                sock.send(
                                    DatagramPacket(
                                        discoverPayload,
                                        discoverPayload.size,
                                        target,
                                        Protocol.DISCOVERY_PORT,
                                    ),
                                )
                            }
                        }
                    }
                }
            } else {
                attempt = 0
            }

            val deadline = SystemClock.elapsedRealtime() + 1200L
            while (running.get() && SystemClock.elapsedRealtime() < deadline) {
                try {
                    val pkt = DatagramPacket(buf, buf.size)
                    sock.receive(pkt)
                    val ack = Protocol.parseDiscoverAck(pkt.data, pkt.length) ?: continue
                    if (!manualPinned && targetIp == null) {
                        val resolvedIp = pkt.address.hostAddress ?: ack.ip
                        targetIp = resolvedIp
                        targetPort = ack.port
                        pcName = ack.name
                        lastServerPacketAt = SystemClock.elapsedRealtime()
                        attempt = 0
                        emit(
                            state.copy(
                                connected = true,
                                pcName = ack.name,
                                pcIp = resolvedIp,
                                pcPort = ack.port,
                                robloxFocused = ack.robloxFocused,
                                message = "Menjabat tangan dengan ${ack.name}...",
                            ),
                        )
                        sendHello(resolvedIp, ack.port)
                    }
                } catch (_: SocketTimeoutException) {
                    if (manualPinned || targetIp != null) break
                } catch (_: Exception) {
                    break
                }
            }
        }
    }

    private fun receiveLoop() {
        val sock = controlSocket ?: return
        val buf = ByteArray(Protocol.MAX_PACKET_BYTES + 64)
        while (running.get()) {
            try {
                val pkt = DatagramPacket(buf, buf.size)
                sock.receive(pkt)
                val status = Protocol.parseStatus(pkt.data, pkt.length) ?: continue
                val now = SystemClock.elapsedRealtime()
                lastServerPacketAt = now
                val rtt = status.pingTs?.let { (now - it).coerceAtLeast(0L) } ?: state.latencyMs
                emit(
                    state.copy(
                        connected = true,
                        pcName = pcName.ifEmpty { pkt.address.hostAddress.orEmpty() },
                        pcIp = targetIp ?: pkt.address.hostAddress.orEmpty(),
                        pcPort = targetPort,
                        latencyMs = rtt,
                        robloxFocused = status.robloxFocused,
                        robloxRunning = status.robloxRunning,
                        recording = status.recording,
                        lastMedia = status.lastMedia ?: state.lastMedia,
                        previewUrl = status.previewUrl.ifEmpty { state.previewUrl },
                        message = status.message.ifEmpty {
                            if (status.robloxFocused) "Terhubung" else "Roblox tidak fokus"
                        },
                    ),
                )
            } catch (_: SocketTimeoutException) {
                continue
            } catch (_: Exception) {
                if (!running.get()) break
            }
        }
    }

    private fun sendLoop() {
        var nextPingAt = 0L
        while (running.get()) {
            val now = SystemClock.elapsedRealtime()
            val ip = targetIp
            val port = targetPort

            if (ip != null) {
                if (now - lastServerPacketAt > 2500L && state.connected) {
                    if (manualPinned) {
                        sendHello(ip, port)
                    } else {
                        targetIp = null
                        pcName = ""
                    }
                    emit(
                        state.copy(
                            connected = false,
                            latencyMs = -1L,
                            robloxFocused = false,
                            message = if (manualPinned) "Mencoba terhubung ulang ke $ip..." else "Koneksi terputus, mencari PC...",
                        ),
                    )
                }

                val (dx, dy) = gyroDeltaProvider()
                val zoomDelta = zoomDeltaProvider()
                val inputPayload = Protocol.encodeInput(
                    seq = seq.getAndIncrement(),
                    ts = now,
                    keys = keysProvider(),
                    gyroDx = dx,
                    gyroDy = dy,
                    gyroOn = gyroOnProvider(),
                    speed = speedProvider(),
                    lookHoldRmb = lookHoldRmbProvider(),
                    zoomDelta = zoomDelta,
                )
                sendRaw(inputPayload, ip, port)

                if (now >= nextPingAt) {
                    lastPingSentAt = now
                    sendRaw(Protocol.encodePing(now), ip, port)
                    nextPingAt = now + 1000L
                }
            }

            try {
                Thread.sleep(16L)
            } catch (_: InterruptedException) {
                break
            }
        }
    }

    @Volatile
    private var lastTransport: String = "Wi-Fi"

    private fun bindSocketToWifi(socket: DatagramSocket) {
        runCatching {
            val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            val pair = findLocalNetwork(cm) ?: return
            lastTransport = pair.second
            pair.first.bindSocket(socket)
        }
    }

    @Suppress("DEPRECATION")
    private fun findLocalNetwork(cm: ConnectivityManager): Pair<Network, String>? {
        val nets = cm.allNetworks
        val eth = nets.firstOrNull { net ->
            cm.getNetworkCapabilities(net)?.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) == true
        }
        if (eth != null) return Pair(eth, "USB")
        val wifi = nets.firstOrNull { net ->
            cm.getNetworkCapabilities(net)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
        if (wifi != null) return Pair(wifi, "Wi-Fi")
        return null
    }

    private fun getInterfaceBroadcasts(): List<InetAddress> {
        val out = mutableListOf<InetAddress>()
        runCatching {
            val interfaces = NetworkInterface.getNetworkInterfaces() ?: return@runCatching
            while (interfaces.hasMoreElements()) {
                val iface = interfaces.nextElement()
                if (!iface.isUp || iface.isLoopback) continue
                for (ia in iface.interfaceAddresses) {
                    val bcast = ia.broadcast
                    if (bcast is Inet4Address) {
                        out.add(bcast)
                    }
                }
            }
        }
        return out
    }

    private fun getLocalIpv4Prefixes(): List<String> {
        val prefixes = linkedSetOf<String>()
        runCatching {
            val interfaces = NetworkInterface.getNetworkInterfaces() ?: return@runCatching
            while (interfaces.hasMoreElements()) {
                val iface = interfaces.nextElement()
                if (!iface.isUp || iface.isLoopback) continue
                for (ia in iface.interfaceAddresses) {
                    val addr = ia.address
                    if (addr is Inet4Address && !addr.isLoopbackAddress && addr.isSiteLocalAddress) {
                        val parts = addr.hostAddress?.split(".") ?: continue
                        if (parts.size == 4) {
                            prefixes.add("${parts[0]}.${parts[1]}.${parts[2]}")
                        }
                    }
                }
            }
        }
        return prefixes.toList()
    }

    private fun acquireMulticastLock() {
        runCatching {
            val wifi = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            multicastLock = wifi.createMulticastLock("cdid-freecam-discovery").apply {
                setReferenceCounted(false)
                acquire()
            }
        }
    }

    private fun releaseMulticastLock() {
        runCatching {
            multicastLock?.takeIf { it.isHeld }?.release()
        }
        multicastLock = null
    }

    private fun emit(next: ConnectionState) {
        val tagged = next.copy(transport = lastTransport)
        state = tagged
        onState(tagged)
    }
}
