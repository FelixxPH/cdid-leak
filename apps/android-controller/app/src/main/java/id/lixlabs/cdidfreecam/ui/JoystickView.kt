package id.lixlabs.cdidfreecam.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import kotlin.math.hypot

class JoystickView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0,
) : View(context, attrs, defStyleAttr) {

    var onKeysChanged: ((Set<String>) -> Unit)? = null

    private val wellPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF141619.toInt()
        style = Paint.Style.FILL
    }
    private val ringPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF2A2E35.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(1.5f)
    }
    private val ringActivePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF5C9DFF.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(2f)
    }
    private val knobPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF1C1F24.toInt()
        style = Paint.Style.FILL
    }
    private val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF8B95A5.toInt()
        textAlign = Paint.Align.CENTER
        textSize = dp(12f)
    }

    private var cx = 0f
    private var cy = 0f
    private var baseRadius = 0f
    private var knobRadius = 0f
    private var knobX = 0f
    private var knobY = 0f
    private var activePointerId = MotionEvent.INVALID_POINTER_ID
    private var lastKeys: Set<String> = emptySet()

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        cx = w / 2f
        cy = h / 2f
        val minDim = minOf(w, h).toFloat()
        baseRadius = minDim * 0.44f
        knobRadius = minDim * 0.19f
        if (activePointerId == MotionEvent.INVALID_POINTER_ID) {
            knobX = cx
            knobY = cy
        }
    }

    override fun onDraw(canvas: Canvas) {
        canvas.drawCircle(cx, cy, baseRadius, wellPaint)
        canvas.drawCircle(cx, cy, baseRadius, ringPaint)

        val offset = baseRadius * 0.72f
        val textOffset = (labelPaint.descent() + labelPaint.ascent()) / 2f
        canvas.drawText("W", cx, cy - offset - textOffset, labelPaint)
        canvas.drawText("S", cx, cy + offset - textOffset, labelPaint)
        canvas.drawText("A", cx - offset, cy - textOffset, labelPaint)
        canvas.drawText("D", cx + offset, cy - textOffset, labelPaint)

        canvas.drawCircle(knobX, knobY, knobRadius, knobPaint)
        canvas.drawCircle(
            knobX,
            knobY,
            knobRadius,
            if (activePointerId != MotionEvent.INVALID_POINTER_ID) ringActivePaint else ringPaint,
        )
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                if (activePointerId == MotionEvent.INVALID_POINTER_ID) {
                    val idx = event.actionIndex
                    activePointerId = event.getPointerId(idx)
                    updateKnob(event.getX(idx), event.getY(idx))
                    return true
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (activePointerId != MotionEvent.INVALID_POINTER_ID) {
                    val idx = event.findPointerIndex(activePointerId)
                    if (idx >= 0) {
                        updateKnob(event.getX(idx), event.getY(idx))
                        return true
                    }
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> {
                val idx = event.actionIndex
                if (event.getPointerId(idx) == activePointerId) {
                    reset()
                    return true
                }
            }
            MotionEvent.ACTION_CANCEL -> {
                reset()
                return true
            }
        }
        return super.onTouchEvent(event)
    }

    fun reset() {
        activePointerId = MotionEvent.INVALID_POINTER_ID
        knobX = cx
        knobY = cy
        emitKeys(emptySet())
        invalidate()
    }

    private fun updateKnob(tx: Float, ty: Float) {
        var dx = tx - cx
        var dy = ty - cy
        val maxDist = (baseRadius - knobRadius * 0.45f).coerceAtLeast(1f)
        val dist = hypot(dx, dy)
        if (dist > maxDist) {
            dx = dx / dist * maxDist
            dy = dy / dist * maxDist
        }
        knobX = cx + dx
        knobY = cy + dy

        val nx = dx / maxDist
        val ny = dy / maxDist
        val keys = mutableSetOf<String>()
        if (ny < -DEADZONE) keys.add("W")
        if (ny > DEADZONE) keys.add("S")
        if (nx < -DEADZONE) keys.add("A")
        if (nx > DEADZONE) keys.add("D")
        emitKeys(keys)
        invalidate()
    }

    private fun emitKeys(keys: Set<String>) {
        if (keys != lastKeys) {
            lastKeys = keys
            onKeysChanged?.invoke(keys)
        }
    }

    private fun dp(value: Float): Float = value * resources.displayMetrics.density

    companion object {
        private const val DEADZONE = 0.28f
    }
}
