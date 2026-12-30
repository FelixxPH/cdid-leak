package id.lixlabs.cdidfreecam.network

import android.content.Context

class TransportManager(
    context: Context,
    gyroDeltaProvider: () -> Pair<Float, Float>,
    zoomDeltaProvider: () -> Int,
    keysProvider: () -> Set<String>,
    speedProvider: () -> String,
    gyroOnProvider: () -> Boolean,
    autoFreecamProvider: () -> Boolean,
    lookHoldRmbProvider: () -> Boolean,
    private val onState: (ConnectionState) -> Unit,
) {
    @Volatile
    private var udpConnected = false

    @Volatile
    private var btConnected = false

    private val udpClient = UdpClient(
        context = context,
        gyroDeltaProvider = gyroDeltaProvider,
        zoomDeltaProvider = zoomDeltaProvider,
        keysProvider = keysProvider,
        speedProvider = speedProvider,
        gyroOnProvider = gyroOnProvider,
        autoFreecamProvider = autoFreecamProvider,
        lookHoldRmbProvider = lookHoldRmbProvider,
        onState = { st ->
            udpConnected = st.connected
            if (st.connected || !btConnected) {
                onState(st)
            }
        },
    )

    private val btClient = BluetoothClient(
        context = context,
        gyroDeltaProvider = gyroDeltaProvider,
        zoomDeltaProvider = zoomDeltaProvider,
        keysProvider = keysProvider,
        speedProvider = speedProvider,
        gyroOnProvider = gyroOnProvider,
        autoFreecamProvider = autoFreecamProvider,
        lookHoldRmbProvider = lookHoldRmbProvider,
        onState = { st ->
            btConnected = st.connected
            if (!udpConnected) {
                onState(st)
            }
        },
    )

    fun start() {
        udpClient.start()
        btClient.start()
    }

    fun stop() {
        udpClient.stop()
        btClient.stop()
    }

    fun sendAction(action: String, aspect: String? = null) {
        if (udpConnected) {
            udpClient.sendAction(action, aspect)
        } else if (btConnected) {
            btClient.sendAction(action, aspect)
        }
    }

    fun connectManual(ip: String, port: Int) {
        udpClient.connectManual(ip, port)
    }

    fun resumeAutoDiscovery() {
        udpClient.resumeAutoDiscovery()
    }
}
