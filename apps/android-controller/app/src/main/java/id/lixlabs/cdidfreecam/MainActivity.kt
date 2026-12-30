package id.lixlabs.cdidfreecam

import android.Manifest
import android.content.Context
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.hardware.SensorManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.HapticFeedbackConstants
import android.view.OrientationEventListener
import android.view.View
import android.view.WindowManager
import android.widget.MediaController
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import id.lixlabs.cdidfreecam.databinding.ActivityMainBinding
import id.lixlabs.cdidfreecam.databinding.DialogManualIpBinding
import id.lixlabs.cdidfreecam.media.MediaSyncManager
import id.lixlabs.cdidfreecam.media.PreviewStreamClient
import id.lixlabs.cdidfreecam.media.SavedMedia
import id.lixlabs.cdidfreecam.network.ConnectionState
import id.lixlabs.cdidfreecam.network.TransportManager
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
    private lateinit var transport: TransportManager
    private lateinit var mediaSync: MediaSyncManager
    private lateinit var previewStream: PreviewStreamClient

    private val prefs by lazy { getSharedPreferences("cdid_freecam", Context.MODE_PRIVATE) }
    private val joystickKeys = Collections.synchronizedSet(mutableSetOf<String>())
    private val uiHandler = Handler(Looper.getMainLooper())

    @Volatile
    private var targetZoomStep = 0f

    @Volatile
    private var sentZoomStep = 0

    private var zoomTickDivider = 0
    private var aspectIndex = 0
    private var aspectManuallyChosen = false
    private var isVideoMode = false
    private var isRecording = false
    private var recStartedAtMs = 0L
    private var cineStarted = false
    // 0=none, 1=auto-sweep, 2=tilt UP (+90°), 3=tilt DOWN (-90°)
    private var calStage = 0

    private val calSweepRunnable = Runnable {
        transport.sendAction("calibrate_pitch")
    }
    private val calPromptUpRunnable = Runnable {
        calStage = 2
        renderCalUi()
    }

    private var orientationListener: OrientationEventListener? = null
    private var pendingOrientation: Int = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
    private var pendingOrientationSinceMs: Long = 0L

    private var latestMediaUri: Uri? = null
    private var latestMediaKind: String = ""
    private var latestMediaName: String = ""

    private val viewfinderTick = object : Runnable {
        override fun run() {
            binding.viewfinderView.setRollDegrees(gyro.currentRollDegrees)
            if (gyro.consumeRollReset()) {
                transport.sendAction("reset_roll_r")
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

        savedInstanceState?.let { st ->
            aspectIndex = st.getInt("aspect_idx", 0)
            aspectManuallyChosen = st.getBoolean("aspect_manual", false)
            isVideoMode = st.getBoolean("video_mode", false)
            targetZoomStep = st.getFloat("zoom_step", 0f)
            cineStarted = st.getBoolean("cine_started", false)
            binding.viewfinderView.showGrid = st.getBoolean("show_grid", true)
            st.getString("media_uri")?.let { latestMediaUri = Uri.parse(it) }
            latestMediaKind = st.getString("media_kind", "")
            latestMediaName = st.getString("media_name", "")
        }

        if (!aspectManuallyChosen) {
            val isPortrait = resources.configuration.orientation == Configuration.ORIENTATION_PORTRAIT
            aspectIndex = if (isPortrait) ASPECT_RATIOS.indexOf("9:16") else ASPECT_RATIOS.indexOf("16:9")
        }

        setupOrientationListener()

        gyro = GyroTracker(this) {
            @Suppress("DEPRECATION")
            display?.rotation ?: windowManager.defaultDisplay.rotation
        }
        gyro.enabled = true
        val savedPxPerRad = prefs.getFloat("cal_px_per_rad", 0f)
        if (savedPxPerRad in 140f..900f) {
            gyro.basePxPerRad = savedPxPerRad
        }

        mediaSync = MediaSyncManager(this) { saved ->
            runOnUiThread { onMediaSaved(saved) }
        }
        previewStream = PreviewStreamClient { bmp ->
            binding.viewfinderView.setPreviewBitmap(bmp)
        }

        transport = TransportManager(
            context = this,
            gyroDeltaProvider = { gyro.consumeDelta() },
            zoomDeltaProvider = { consumeZoomDelta() },
            keysProvider = { currentKeysSnapshot() },
            speedProvider = { "normal" },
            gyroOnProvider = { cineStarted && gyro.enabled && calStage != 1 },
            autoFreecamProvider = { false },
            lookHoldRmbProvider = { true },
            onState = { st -> runOnUiThread { renderState(st) } },
        )

        setupControls()
        renderZoomUi()
        renderAspectUi()
        renderModeUi()
        renderGateUi()
        renderCalUi()
        binding.btnGrid.isSelected = binding.viewfinderView.showGrid
        if (latestMediaUri != null && latestMediaKind == "photo") {
            binding.ivGalleryThumb.setImageURI(latestMediaUri)
            binding.tvGalleryKind.text = "FOTO"
            binding.tvGalleryKind.visibility = View.VISIBLE
        } else if (latestMediaUri != null && latestMediaKind == "video") {
            binding.tvGalleryKind.text = "VID"
            binding.tvGalleryKind.visibility = View.VISIBLE
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putInt("aspect_idx", aspectIndex)
        outState.putBoolean("aspect_manual", aspectManuallyChosen)
        outState.putBoolean("video_mode", isVideoMode)
        outState.putBoolean("cine_started", cineStarted)
        outState.putFloat("zoom_step", targetZoomStep)
        outState.putBoolean("show_grid", binding.viewfinderView.showGrid)
        outState.putString("media_uri", latestMediaUri?.toString())
        outState.putString("media_kind", latestMediaKind)
        outState.putString("media_name", latestMediaName)
    }

    override fun onResume() {
        super.onResume()
        enterImmersiveMode()
        orientationListener?.enable()
        gyro.start()
        transport.start()
        if (cineStarted) previewStream.start()
        uiHandler.post(viewfinderTick)
    }

    override fun onPause() {
        previewStream.stop()
        orientationListener?.disable()
        uiHandler.removeCallbacks(viewfinderTick)
        uiHandler.removeCallbacks(calSweepRunnable)
        uiHandler.removeCallbacks(calPromptUpRunnable)
        binding.vvPreview.stopPlayback()
        binding.joystickView.reset()
        synchronized(joystickKeys) { joystickKeys.clear() }
        transport.sendAction("release_all")
        gyro.stop()
        transport.stop()
        super.onPause()
    }

    private fun onMediaSaved(saved: SavedMedia) {
        latestMediaUri = saved.uri
        latestMediaKind = saved.kind
        latestMediaName = saved.name
        if (saved.thumbnail != null) {
            binding.ivGalleryThumb.setImageBitmap(saved.thumbnail)
        } else if (saved.kind == "photo") {
            binding.ivGalleryThumb.setImageURI(saved.uri)
        }
        binding.tvGalleryKind.text = if (saved.kind == "video") "VID" else "FOTO"
        binding.tvGalleryKind.visibility = View.VISIBLE
        val msg = if (saved.kind == "video") "Video disimpan ke Galeri" else "Foto disimpan ke Galeri"
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    private fun openPreview() {
        val uri = latestMediaUri ?: return
        binding.tvPreviewName.text = latestMediaName
        binding.previewOverlay.visibility = View.VISIBLE
        if (latestMediaKind == "video") {
            binding.ivPreview.visibility = View.GONE
            binding.vvPreview.visibility = View.VISIBLE
            binding.vvPreview.setMediaController(MediaController(this))
            binding.vvPreview.setVideoURI(uri)
            binding.vvPreview.start()
        } else {
            binding.vvPreview.stopPlayback()
            binding.vvPreview.visibility = View.GONE
            binding.ivPreview.visibility = View.VISIBLE
            binding.ivPreview.setImageURI(uri)
        }
    }

    private fun closePreview() {
        binding.vvPreview.stopPlayback()
        binding.previewOverlay.visibility = View.GONE
    }

    private fun setupOrientationListener() {
        // Drive orientation from raw sensor angles so Portrait/Landscape flips even if system Auto-Rotate is off.
        orientationListener = object : OrientationEventListener(this, SensorManager.SENSOR_DELAY_NORMAL) {
            override fun onOrientationChanged(angle: Int) {
                if (angle == ORIENTATION_UNKNOWN) return
                val target = when {
                    angle >= 330 || angle <= 30 -> ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
                    angle in 60..120 -> ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE
                    angle in 240..300 -> ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
                    angle in 150..210 -> ActivityInfo.SCREEN_ORIENTATION_REVERSE_PORTRAIT
                    else -> return
                }
                if (target == requestedOrientation) {
                    pendingOrientation = target
                    return
                }
                val now = SystemClock.elapsedRealtime()
                if (target != pendingOrientation) {
                    pendingOrientation = target
                    pendingOrientationSinceMs = now
                    return
                }
                if (now - pendingOrientationSinceMs >= 350L) {
                    requestedOrientation = target
                }
            }
        }
    }

    private fun enterImmersiveMode() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        val controller = WindowCompat.getInsetsController(window, binding.root)
        controller.systemBarsBehavior =
            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        controller.hide(WindowInsetsCompat.Type.systemBars())
    }

    private fun requestNearbyPermissionIfNeeded() {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.NEARBY_WIFI_DEVICES) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.NEARBY_WIFI_DEVICES)
            }
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_CONNECT)
            }
        }
        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, needed.toTypedArray(), REQ_NEARBY_WIFI)
        }
    }

    private fun currentKeysSnapshot(): Set<String> {
        if (!cineStarted) return emptySet()
        val out = mutableSetOf<String>()
        synchronized(joystickKeys) { out.addAll(joystickKeys) }
        gyro.pollRollKey()?.let { out.add(it) }
        return out
    }

    private fun renderGateUi() {
        binding.cineGateOverlay.visibility = if (cineStarted) View.GONE else View.VISIBLE
    }

    private fun renderCalUi() {
        when (calStage) {
            1 -> {
                binding.calibrationOverlay.visibility = View.VISIBLE
                binding.tvCalTitle.text = getString(R.string.cal_title)
                binding.tvCalDesc.text = getString(R.string.cal_sweep)
                binding.btnCalNext.visibility = View.GONE
            }
            2 -> {
                binding.calibrationOverlay.visibility = View.VISIBLE
                binding.tvCalTitle.text = getString(R.string.cal_title)
                binding.tvCalDesc.text = getString(R.string.cal_up)
                binding.btnCalNext.text = getString(R.string.cal_next)
                binding.btnCalNext.visibility = View.VISIBLE
            }
            3 -> {
                binding.calibrationOverlay.visibility = View.VISIBLE
                binding.tvCalTitle.text = getString(R.string.cal_title)
                binding.tvCalDesc.text = getString(R.string.cal_down)
                binding.btnCalNext.text = getString(R.string.cal_done)
                binding.btnCalNext.visibility = View.VISIBLE
            }
            else -> {
                binding.calibrationOverlay.visibility = View.GONE
            }
        }
    }

    private fun cancelCalibration() {
        uiHandler.removeCallbacks(calSweepRunnable)
        uiHandler.removeCallbacks(calPromptUpRunnable)
        calStage = 0
        renderCalUi()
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
            aspectManuallyChosen = true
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
                transport.sendAction("capture_photo", aspect)
            } else {
                isRecording = !isRecording
                if (isRecording) {
                    recStartedAtMs = SystemClock.elapsedRealtime()
                    binding.tvRecTimer.text = "REC 00:00"
                }
                renderModeUi()
                transport.sendAction("toggle_video", aspect)
            }
        }

        binding.btnStartCine.setOnClickListener {
            cineStarted = true
            gyro.recenter()
            setZoomTarget(STEP_1X)
            renderGateUi()
            previewStream.start()
            transport.sendAction("start_cine")
            calStage = 1
            renderCalUi()
            uiHandler.removeCallbacks(calSweepRunnable)
            uiHandler.removeCallbacks(calPromptUpRunnable)
            uiHandler.postDelayed(calSweepRunnable, 400L)
            uiHandler.postDelayed(calPromptUpRunnable, 2100L)
        }

        binding.btnCalNext.setOnClickListener {
            when (calStage) {
                2 -> {
                    gyro.startPitchMeasure()
                    calStage = 3
                    renderCalUi()
                }
                3 -> {
                    val computed = gyro.finishPitchMeasure()
                    if (computed != null) {
                        prefs.edit().putFloat("cal_px_per_rad", computed).apply()
                    }
                    calStage = 0
                    gyro.recenter()
                    renderCalUi()
                    Toast.makeText(this, "Kalibrasi 90° disimpan", Toast.LENGTH_SHORT).show()
                }
            }
        }

        binding.btnCalSkip.setOnClickListener {
            cancelCalibration()
            gyro.recenter()
        }

        binding.btnGateIp.setOnClickListener { showManualIpDialog() }

        binding.btnFreecam.setOnClickListener {
            cancelCalibration()
            cineStarted = false
            previewStream.stop()
            renderGateUi()
            transport.sendAction("stop_cine")
        }

        binding.btnRecenter.setOnClickListener {
            gyro.recenter()
            setZoomTarget(STEP_1X)
            transport.sendAction("reset_cine")
        }

        binding.btnManualIp.setOnClickListener { showManualIpDialog() }
        binding.flGallery.setOnClickListener { openPreview() }
        binding.btnClosePreview.setOnClickListener { closePreview() }
    }

    private fun renderState(st: ConnectionState) {
        if (st.connected) {
            val rtt = if (st.latencyMs >= 0) " · ${st.latencyMs}ms" else ""
            binding.tvStatus.text = "${st.transport} · ${st.pcIp}$rtt"
            binding.tvGateStatus.text = "${st.transport} · ${st.pcIp}$rtt"
            binding.viewStatusDot.setBackgroundResource(R.drawable.dot_ok)
            if (st.previewUrl.isNotEmpty()) {
                previewStream.setUrl(st.previewUrl)
            }
            if (st.recording != isRecording) {
                isRecording = st.recording
                if (isRecording) recStartedAtMs = SystemClock.elapsedRealtime()
                renderModeUi()
            }
            st.lastMedia?.let { mediaSync.fetchIfNew(it) }
        } else {
            binding.tvStatus.text = getString(R.string.status_searching)
            binding.tvGateStatus.text = getString(R.string.status_searching)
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
            st.robloxRunning -> {
                binding.tvFocus.text = getString(R.string.focus_ready)
                binding.tvFocus.setTextColor(ContextCompat.getColor(this, R.color.fc_accent))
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
                    transport.connectManual(ip, port)
                }
            }
            .setNeutralButton("Auto") { _, _ ->
                transport.resumeAutoDiscovery()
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
