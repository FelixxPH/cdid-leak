package id.lixlabs.cdidfreecam.sensor

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.view.Surface
import kotlin.math.PI
import kotlin.math.abs

class GyroTracker(
    context: Context,
    private val rotationProvider: () -> Int,
) : SensorEventListener {
    private val sensorManager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val gyroSensor: Sensor? = sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
    private val rotSensor: Sensor? = sensorManager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR)

    val isAvailable: Boolean
        get() = gyroSensor != null

    @Volatile
    var enabled: Boolean = true

    @Volatile
    var sensitivity: Float = 1.0f

    @Volatile
    var deadzone: Float = 0.025f

    @Volatile
    var smoothingAlpha: Float = 0.22f

    @Volatile
    var basePxPerRad: Float = 360f

    @Volatile
    var currentRollDegrees: Float = 0f
        private set

    private var measuringPitch = false
    private var measurePitchRad = 0f
    private var measureDyPx = 0f

    private val lock = Any()
    private val rotMatrix = FloatArray(9)
    private val remappedMatrix = FloatArray(9)
    private val orientation = FloatArray(3)

    private var lastGyroTsNs: Long = 0L
    private var lastRollTsNs: Long = 0L
    private var filteredYaw = 0f
    private var filteredPitch = 0f
    private var accDx = 0f
    private var accDy = 0f

    private var biasYaw = 0f
    private var biasPitch = 0f
    private var calibrating = false
    private var calSamples = 0
    private var calSumYaw = 0f
    private var calSumPitch = 0f

    private var neutralRollRad: Float? = null
    private var latestRawRollRad = 0f
    private var targetRollDeg = 0f
    private var virtualRollDeg = 0f
    private var activeRollKey: String? = null
    private var pendingRollReset = false
    private var wasTilted = false

    fun start() {
        lastGyroTsNs = 0L
        lastRollTsNs = 0L
        gyroSensor?.let {
            sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME)
        }
        rotSensor?.let {
            sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME)
        }
    }

    fun stop() {
        sensorManager.unregisterListener(this)
        synchronized(lock) {
            filteredYaw = 0f
            filteredPitch = 0f
            accDx = 0f
            accDy = 0f
            lastGyroTsNs = 0L
            lastRollTsNs = 0L
            activeRollKey = null
        }
    }

    fun recenter() {
        synchronized(lock) {
            filteredYaw = 0f
            filteredPitch = 0f
            accDx = 0f
            accDy = 0f
            neutralRollRad = latestRawRollRad
            targetRollDeg = 0f
            virtualRollDeg = 0f
            activeRollKey = null
            wasTilted = false
            pendingRollReset = true
            currentRollDegrees = 0f
            calibrating = true
            calSamples = 0
            calSumYaw = 0f
            calSumPitch = 0f
        }
    }

    fun startPitchMeasure() {
        synchronized(lock) {
            measuringPitch = true
            measurePitchRad = 0f
            measureDyPx = 0f
        }
    }

    fun finishPitchMeasure(): Float? {
        synchronized(lock) {
            measuringPitch = false
            val rad = abs(measurePitchRad)
            val dy = abs(measureDyPx)
            measurePitchRad = 0f
            measureDyPx = 0f
            if (rad >= 0.6f && dy >= 80f) {
                val computed = (dy / rad).coerceIn(140f, 900f)
                basePxPerRad = computed
                return computed
            }
            return null
        }
    }

    fun consumeDelta(): Pair<Float, Float> {
        synchronized(lock) {
            val dx = accDx
            val dy = accDy
            accDx = 0f
            accDy = 0f
            return Pair(dx, dy)
        }
    }

    fun pollRollKey(): String? {
        synchronized(lock) {
            return if (enabled) activeRollKey else null
        }
    }

    fun consumeRollReset(): Boolean {
        synchronized(lock) {
            val v = pendingRollReset
            pendingRollReset = false
            return v
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    override fun onSensorChanged(event: SensorEvent) {
        when (event.sensor.type) {
            Sensor.TYPE_GYROSCOPE -> handleGyro(event)
            Sensor.TYPE_GAME_ROTATION_VECTOR -> handleRotationVector(event)
        }
    }

    private fun handleGyro(event: SensorEvent) {
        val dt = if (lastGyroTsNs == 0L) {
            lastGyroTsNs = event.timestamp
            return
        } else {
            val deltaNs = event.timestamp - lastGyroTsNs
            lastGyroTsNs = event.timestamp
            (deltaNs / 1_000_000_000f).coerceIn(0f, 0.05f)
        }

        // Right-hand-rule mapping so tilting phone UP looks UP and panning LEFT looks LEFT.
        val rawX = event.values[0]
        val rawY = event.values[1]
        val (yawRate, pitchRate) = when (rotationProvider()) {
            Surface.ROTATION_0 -> Pair(-rawY, rawX)
            Surface.ROTATION_180 -> Pair(rawY, -rawX)
            Surface.ROTATION_270 -> Pair(-rawX, -rawY)
            else -> Pair(rawX, rawY)
        }

        synchronized(lock) {
            if (calibrating) {
                calSumYaw += yawRate
                calSumPitch += pitchRate
                calSamples += 1
                if (calSamples >= CALIBRATION_SAMPLES) {
                    biasYaw = calSumYaw / calSamples
                    biasPitch = calSumPitch / calSamples
                    calibrating = false
                }
                return
            }

            if (!enabled) {
                filteredYaw = 0f
                filteredPitch = 0f
                accDx = 0f
                accDy = 0f
                return
            }

            val dz = deadzone.coerceIn(0.005f, 0.1f)
            val adjYaw = applyDeadzone(yawRate - biasYaw, dz)
            val adjPitch = applyDeadzone(pitchRate - biasPitch, dz)

            val alpha = smoothingAlpha.coerceIn(0.05f, 0.8f)
            filteredYaw += alpha * (adjYaw - filteredYaw)
            filteredPitch += alpha * (adjPitch - filteredPitch)

            val gain = basePxPerRad * sensitivity.coerceIn(0.2f, 3.0f)
            val stepDy = filteredPitch * dt * gain
            if (measuringPitch) {
                measurePitchRad += filteredPitch * dt
                measureDyPx += stepDy
            }
            accDx = (accDx + (filteredYaw * dt * gain)).coerceIn(-120f, 120f)
            accDy = (accDy + stepDy).coerceIn(-120f, 120f)
        }
    }

    private fun handleRotationVector(event: SensorEvent) {
        val dt = if (lastRollTsNs == 0L) {
            lastRollTsNs = event.timestamp
            return
        } else {
            val deltaNs = event.timestamp - lastRollTsNs
            lastRollTsNs = event.timestamp
            (deltaNs / 1_000_000_000f).coerceIn(0f, 0.05f)
        }

        SensorManager.getRotationMatrixFromVector(rotMatrix, event.values)
        val rot = rotationProvider()
        val (axisX, axisY) = when (rot) {
            Surface.ROTATION_0 -> Pair(SensorManager.AXIS_X, SensorManager.AXIS_Y)
            Surface.ROTATION_180 -> Pair(SensorManager.AXIS_MINUS_X, SensorManager.AXIS_MINUS_Y)
            Surface.ROTATION_270 -> Pair(SensorManager.AXIS_MINUS_Y, SensorManager.AXIS_X)
            else -> Pair(SensorManager.AXIS_Y, SensorManager.AXIS_MINUS_X)
        }
        SensorManager.remapCoordinateSystem(rotMatrix, axisX, axisY, remappedMatrix)
        SensorManager.getOrientation(remappedMatrix, orientation)

        val rawRollRad = orientation[2]

        synchronized(lock) {
            latestRawRollRad = rawRollRad
            val base = neutralRollRad ?: rawRollRad.also { neutralRollRad = it }
            val relDeg = normalizeDeg(((rawRollRad - base) * 180.0 / PI).toFloat())
            targetRollDeg += 0.25f * (relDeg.coerceIn(-MAX_ROLL_DEG, MAX_ROLL_DEG) - targetRollDeg)
            currentRollDegrees = targetRollDeg

            if (!enabled) {
                activeRollKey = null
                return
            }

            // Trigger a single level reset when the phone returns near flat after being tilted.
            if (abs(targetRollDeg) < FLAT_THRESHOLD_DEG) {
                if (wasTilted) {
                    pendingRollReset = true
                    virtualRollDeg = 0f
                    activeRollKey = null
                    wasTilted = false
                }
                return
            }

            wasTilted = true
            val error = targetRollDeg - virtualRollDeg
            when {
                error > ROLL_DEADBAND_DEG -> {
                    activeRollKey = "C"
                    virtualRollDeg = (virtualRollDeg + ROLL_SPEED_DEG_PER_SEC * dt).coerceAtMost(targetRollDeg)
                }
                error < -ROLL_DEADBAND_DEG -> {
                    activeRollKey = "Z"
                    virtualRollDeg = (virtualRollDeg - ROLL_SPEED_DEG_PER_SEC * dt).coerceAtLeast(targetRollDeg)
                }
                else -> {
                    activeRollKey = null
                }
            }
        }
    }

    private fun normalizeDeg(deg: Float): Float {
        var d = deg
        while (d > 180f) d -= 360f
        while (d < -180f) d += 360f
        return d
    }

    private fun applyDeadzone(value: Float, dz: Float): Float {
        val mag = abs(value)
        if (mag <= dz) return 0f
        return if (value > 0f) mag - dz else -(mag - dz)
    }

    companion object {
        private const val CALIBRATION_SAMPLES = 16
        private const val MAX_ROLL_DEG = 42f
        private const val FLAT_THRESHOLD_DEG = 8.0f
        private const val ROLL_DEADBAND_DEG = 2.5f
        private const val ROLL_SPEED_DEG_PER_SEC = 42f
    }
}
