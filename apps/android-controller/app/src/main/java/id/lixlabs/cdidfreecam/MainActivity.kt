package id.lixlabs.cdidfreecam

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.HapticFeedbackConstants
import android.view.View
import android.view.WindowManager
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import id.lixlabs.cdidfreecam.databinding.ActivityMainBinding
import id.lixlabs.cdidfreecam.databinding.DialogManualIpBinding
import id.lixlabs.cdidfreecam.network.ConnectionState
import id.lixlabs.cdidfreecam.network.UdpClient
import id.lixlabs.cdidfreecam.protocol.Protocol
import id.lixlabs.cdidfreecam.sensor.GyroTracker
import java.util.Collections
import java.util.Locale
import kotlin.math.abs
import kotlin.math.ln
import kotlin.math.pow
import kotlin.math.roundToInt

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var gyro: GyroTracker
    private lateinit var udp: UdpClient

    private val prefs by lazy { getSharedPreferences("cdid_freecam", Context.MODE_PRIVATE) }
    private val joystickKeys = Collections.synchronizedSet(mutableSetOf<String>())
    private val uiHandler = Handler(Looper.getMainLooper())

    @Volatile
    private var targetZoomStep = 0f

    @Volatile
    private var sentZoomStep = 0

    private var zoomTickDivider = 0
    private var aspectIndex = 0
    private var isVideoMode = false
    private var isRecording = false
    private var recStartedAtMs = 0L

    private val viewfinderTick = object : Runnable {
        override fun run() {
            binding.viewfinderView.setRollDegrees(gyro.currentRollDegrees)
            if (gyro.consumeRollReset()) {
                udp.sendAction("reset_roll_r")
            }
            if (isRecording) {
                val sec = ((SystemClock.elapsedRealtime() - recStartedAtMs) / 1000L).coerceAtLeast(0L)
                binding.tvRecTimer.text = String.format(Locale.US, "REC %02d:%02d", sec / 60L, sec % 60L)
            }
            uiHandler.postDelayed(this, 32L)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        enterImmersiveMode()
        requestNearbyPermissionIfNeeded()

        gyro = GyroTracker(this) {
            @Suppress("DEPRECATION")
            display?.rotation ?: windowManager.defaultDisplay.rotation
        }
        gyro.enabled = true

        udp = UdpClient(
            context = this,
            gyroDeltaProvider = { gyro.consumeDelta() },
            zoomDeltaProvider = { consumeZoomDelta() },
            keysProvider = { currentKeysSnapshot() },
            speedProvider = { "normal" },
            gyroOnProvider = { gyro.enabled },
            autoFreecamProvider = { true },
            lookHoldRmbProvider = { true },
            onState = { st -> runOnUiThread { renderState(st) } },
        )

        setupControls()
        renderZoomUi()
        renderAspectUi()
        renderModeUi()
        binding.btnGrid.isSelected = binding.viewfinderView.showGrid
    }

    override fun onResume() {
        super.onResume()
        enterImmersiveMode()
        gyro.start()
        udp.start()
        uiHandler.post(viewfinderTick)
    }

    override fun onPause() {
        uiHandler.removeCallbacks(viewfinderTick)
        binding.joystickView.reset()
        synchronized(joystickKeys) { joystickKeys.clear() }
        udp.sendAction("release_all")
        gyro.stop()
        udp.stop()
        super.onPause()
    }

    private fun enterImmersiveMode() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        val controller = WindowCompat.getInsetsController(window, binding.root)
        controller.systemBarsBehavior =
            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        controller.hide(WindowInsetsCompat.Type.systemBars())
    }

    private fun requestNearbyPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.NEARBY_WIFI_DEVICES,
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                ActivityCompat.requestPermissions(
                    this,
                    arrayOf(Manifest.permission.NEARBY_WIFI_DEVICES),
                    REQ_NEARBY_WIFI,
                )
            }
        }
    }

    private fun currentKeysSnapshot(): Set<String> {
        val out = mutableSetOf<String>()
        synchronized(joystickKeys) { out.addAll(joystickKeys) }
        gyro.pollRollKey()?.let { out.add(it) }
        return out
    }

    // Step wheel notches at ~30 Hz so lens preset jumps zoom smoothly instead of snapping.
    private fun consumeZoomDelta(): Int {
        zoomTickDivider = (zoomTickDivider + 1) and 1
        if (zoomTickDivider != 0) return 0
        val target = targetZoomStep.roundToInt()
        val diff = target - sentZoomStep
        if (diff == 0) return 0
        val step = if (diff > 0) 1 else -1
        sentZoomStep += step
        return step
    }

    private fun setZoomTarget(step: Float) {
        targetZoomStep = step.coerceIn(MIN_ZOOM_STEP, MAX_ZOOM_STEP)
        renderZoomUi()
    }

    private fun renderZoomUi() {
        val mult = stepToMultiplier(targetZoomStep)
        binding.tvZoomReadout.text = String.format(Locale.US, "%.1fx", mult)
        binding.btnZoom05.isSelected = abs(targetZoomStep - STEP_05X) < 1.5f
        binding.btnZoom1.isSelected = abs(targetZoomStep - STEP_1X) < 1.5f
        binding.btnZoom2.isSelected = abs(targetZoomStep - STEP_2X) < 1.5f
        binding.btnZoom3.isSelected = abs(targetZoomStep - STEP_3X) < 1.5f
    }

    private fun renderAspectUi() {
        val ratio = ASPECT_RATIOS[aspectIndex]
        binding.btnAspect.text = ratio
        binding.viewfinderView.setAspectRatio(ratio)
    }

    private fun renderModeUi() {
        binding.btnModePhoto.isSelected = !isVideoMode
        binding.btnModeVideo.isSelected = isVideoMode
        val shutterBg = when {
            !isVideoMode -> R.drawable.shutter_button
            isRecording -> R.drawable.shutter_video_rec
            else -> R.drawable.shutter_video_idle
        }
        binding.btnShutter.setBackgroundResource(shutterBg)
        binding.tvRecTimer.visibility = if (isRecording) View.VISIBLE else View.GONE
    }

    private fun stepToMultiplier(step: Float): Float {
        return 2.0f.pow(step / 6.0f).coerceIn(0.4f, 4.0f)
    }

    private fun setupControls() {
        binding.joystickView.onKeysChanged = { keys ->
            synchronized(joystickKeys) {
                joystickKeys.clear()
                joystickKeys.addAll(keys)
            }
        }

        binding.viewfinderView.onPinchZoomFactor = { scaleFactor ->
            val deltaStep = (ln(scaleFactor.toDouble()) / ln(2.0) * 6.0).toFloat()
            setZoomTarget(targetZoomStep + deltaStep)
        }

        binding.btnZoom05.setOnClickListener { setZoomTarget(STEP_05X) }
        binding.btnZoom1.setOnClickListener { setZoomTarget(STEP_1X) }
        binding.btnZoom2.setOnClickListener { setZoomTarget(STEP_2X) }
        binding.btnZoom3.setOnClickListener { setZoomTarget(STEP_3X) }

        binding.btnAspect.setOnClickListener {
            aspectIndex = (aspectIndex + 1) % ASPECT_RATIOS.size
            renderAspectUi()
        }

        binding.btnGrid.setOnClickListener {
            val next = !binding.viewfinderView.showGrid
            binding.viewfinderView.showGrid = next
            binding.btnGrid.isSelected = next
        }

        binding.btnModePhoto.setOnClickListener {
            if (isVideoMode) {
                isVideoMode = false
                renderModeUi()
            }
        }

        binding.btnModeVideo.setOnClickListener {
            if (!isVideoMode) {
                isVideoMode = true
                renderModeUi()
            }
        }

        binding.btnShutter.setOnClickListener { v ->
            v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
            val aspect = ASPECT_RATIOS[aspectIndex]
            if (!isVideoMode) {
                binding.viewfinderView.triggerShutterFlash()
                udp.sendAction("capture_photo", aspect)
            } else {
                isRecording = !isRecording
                if (isRecording) {
                    recStartedAtMs = SystemClock.elapsedRealtime()
                    binding.tvRecTimer.text = "REC 00:00"
                }
                renderModeUi()
                udp.sendAction("toggle_video", aspect)
            }
        }

        binding.btnFreecam.setOnClickListener {
            udp.sendAction("toggle_freecam")
        }

        binding.btnRecenter.setOnClickListener {
            gyro.recenter()
            setZoomTarget(STEP_1X)
            udp.sendAction("reset_roll_r")
        }

        binding.btnManualIp.setOnClickListener { showManualIpDialog() }
    }

    private fun renderState(st: ConnectionState) {
        if (st.connected) {
            val rtt = if (st.latencyMs >= 0) " · ${st.latencyMs}ms" else ""
            binding.tvStatus.text = "${st.pcIp}$rtt"
            binding.viewStatusDot.setBackgroundResource(R.drawable.dot_ok)
            if (st.recording != isRecording) {
                isRecording = st.recording
                if (isRecording) recStartedAtMs = SystemClock.elapsedRealtime()
                renderModeUi()
            }
        } else {
            binding.tvStatus.text = getString(R.string.status_searching)
            binding.viewStatusDot.setBackgroundResource(R.drawable.dot_warn)
        }

        when {
            !st.connected -> {
                binding.tvFocus.text = getString(R.string.focus_waiting)
                binding.tvFocus.setTextColor(ContextCompat.getColor(this, R.color.fc_muted))
            }
            st.robloxFocused -> {
                binding.tvFocus.text = getString(R.string.focus_ok)
                binding.tvFocus.setTextColor(ContextCompat.getColor(this, R.color.fc_ok))
            }
            else -> {
                binding.tvFocus.text = getString(R.string.focus_lost)
                binding.tvFocus.setTextColor(ContextCompat.getColor(this, R.color.fc_warn))
            }
        }
    }

    private fun showManualIpDialog() {
        val dlgBinding = DialogManualIpBinding.inflate(layoutInflater)
        dlgBinding.etHost.setText(prefs.getString("manual_ip", ""))
        dlgBinding.etPort.setText(prefs.getInt("manual_port", Protocol.CONTROL_PORT).toString())

        AlertDialog.Builder(this, R.style.Theme_CdidFreecam_Dialog)
            .setTitle("IP Manual")
            .setView(dlgBinding.root)
            .setPositiveButton("Konek") { _, _ ->
                val ip = dlgBinding.etHost.text?.toString()?.trim().orEmpty()
                val port = dlgBinding.etPort.text?.toString()?.toIntOrNull() ?: Protocol.CONTROL_PORT
                if (ip.isNotEmpty() && port in 1..65535) {
                    prefs.edit()
                        .putString("manual_ip", ip)
                        .putInt("manual_port", port)
                        .apply()
                    udp.connectManual(ip, port)
                }
            }
            .setNeutralButton("Auto") { _, _ ->
                udp.resumeAutoDiscovery()
            }
            .setNegativeButton("Batal", null)
            .show()
    }

    companion object {
        private const val REQ_NEARBY_WIFI = 1001
        private val ASPECT_RATIOS = arrayOf("16:9", "9:16", "4:3", "1:1", "21:9")
        private const val STEP_05X = -6f
        private const val STEP_1X = 0f
        private const val STEP_2X = 6f
        private const val STEP_3X = 11f
        private const val MIN_ZOOM_STEP = -8f
        private const val MAX_ZOOM_STEP = 14f
    }
}
