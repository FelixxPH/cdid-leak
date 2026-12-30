package id.lixlabs.cdidfreecam.ui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.os.SystemClock
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import kotlin.math.abs

class ViewfinderView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0,
) : View(context, attrs, defStyleAttr) {

    var onPinchZoomFactor: ((Float) -> Unit)? = null

    var showGrid: Boolean = true
        set(value) {
            field = value
            invalidate()
        }

    private var aspectRatio: Float = 16f / 9f
    private var rollDeg = 0f
    private var flashStartMs = 0L

    @Volatile
    private var previewBitmap: Bitmap? = null
    private val srcRect = Rect()
    private val dstRect = RectF()

    private val maskPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xB80D0E10.toInt()
        style = Paint.Style.FILL
    }
    private val gridPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0x662A2E35
        style = Paint.Style.STROKE
        strokeWidth = dp(1f)
    }
    private val bracketPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF5C9DFF.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(1.5f)
    }
    private val frameEdgePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF2A2E35.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(1f)
    }
    private val guidePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF4E5663.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(1f)
    }
    private val horizonPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF5C9DFF.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(2f)
    }
    private val levelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF10B981.toInt()
        style = Paint.Style.STROKE
        strokeWidth = dp(2f)
    }
    private val centerDotPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFFF8FAFC.toInt()
        style = Paint.Style.FILL
    }
    private val flashPaint = Paint().apply {
        color = 0xFFFFFFFF.toInt()
        style = Paint.Style.FILL
    }
    private val frameRect = RectF()

    private val scaleDetector = ScaleGestureDetector(
        context,
        object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(detector: ScaleGestureDetector): Boolean {
                val factor = detector.scaleFactor
                if (factor.isFinite() && factor > 0f && abs(factor - 1f) > 0.002f) {
                    onPinchZoomFactor?.invoke(factor)
                    return true
                }
                return false
            }
        },
    )

    fun setAspectRatio(label: String) {
        aspectRatio = when (label) {
            "9:16" -> 9f / 16f
            "4:3" -> 4f / 3f
            "1:1" -> 1f
            "21:9" -> 21f / 9f
            else -> 16f / 9f
        }
        invalidate()
    }

    fun setRollDegrees(deg: Float) {
        val clamped = deg.coerceIn(-45f, 45f)
        if (abs(clamped - rollDeg) > 0.2f) {
            rollDeg = clamped
            invalidate()
        }
    }

    fun triggerShutterFlash() {
        flashStartMs = SystemClock.uptimeMillis()
        invalidate()
    }

    fun setPreviewBitmap(bmp: Bitmap?) {
        previewBitmap = bmp
        postInvalidate()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        scaleDetector.onTouchEvent(event)
        return true
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return

        val padX = dp(18f)
        val padTop = dp(52f)
        val padBottom = dp(16f)
        val availW = (w - padX * 2f).coerceAtLeast(1f)
        val availH = (h - padTop - padBottom).coerceAtLeast(1f)

        val frameW: Float
        val frameH: Float
        if (availW / availH > aspectRatio) {
            frameH = availH
            frameW = frameH * aspectRatio
        } else {
            frameW = availW
            frameH = frameW / aspectRatio
        }

        val left = padX + (availW - frameW) / 2f
        val top = padTop + (availH - frameH) / 2f
        val right = left + frameW
        val bottom = top + frameH
        frameRect.set(left, top, right, bottom)

        // Draw live Roblox screen frame (center-cropped into active ratio) behind camera guides.
        previewBitmap?.takeIf { !it.isRecycled && it.width > 0 && it.height > 0 }?.let { bmp ->
            val bw = bmp.width.toFloat()
            val bh = bmp.height.toFloat()
            val scale = maxOf(frameW / bw, frameH / bh)
            val cropW = (frameW / scale).toInt().coerceIn(1, bmp.width)
            val cropH = (frameH / scale).toInt().coerceIn(1, bmp.height)
            val sx = (bmp.width - cropW) / 2
            val sy = (bmp.height - cropH) / 2
            srcRect.set(sx, sy, sx + cropW, sy + cropH)
            dstRect.set(frameRect)
            canvas.drawBitmap(bmp, srcRect, dstRect, null)
        }

        // Semi-opaque letterbox/pillarbox matte outside the active crop ratio.
        canvas.drawRect(0f, 0f, w, top, maskPaint)
        canvas.drawRect(0f, bottom, w, h, maskPaint)
        canvas.drawRect(0f, top, left, bottom, maskPaint)
        canvas.drawRect(right, top, w, bottom, maskPaint)
        canvas.drawRect(frameRect, frameEdgePaint)

        if (showGrid) {
            canvas.drawLine(left + frameW / 3f, top, left + frameW / 3f, bottom, gridPaint)
            canvas.drawLine(left + frameW * 2f / 3f, top, left + frameW * 2f / 3f, bottom, gridPaint)
            canvas.drawLine(left, top + frameH / 3f, right, top + frameH / 3f, gridPaint)
            canvas.drawLine(left, top + frameH * 2f / 3f, right, top + frameH * 2f / 3f, gridPaint)
        }

        val arm = dp(18f).coerceAtMost(minOf(frameW, frameH) * 0.25f)
        canvas.drawLine(left, top, left + arm, top, bracketPaint)
        canvas.drawLine(left, top, left, top + arm, bracketPaint)
        canvas.drawLine(right, top, right - arm, top, bracketPaint)
        canvas.drawLine(right, top, right, top + arm, bracketPaint)
        canvas.drawLine(left, bottom, left + arm, bottom, bracketPaint)
        canvas.drawLine(left, bottom, left, bottom - arm, bracketPaint)
        canvas.drawLine(right, bottom, right - arm, bottom, bracketPaint)
        canvas.drawLine(right, bottom, right, bottom - arm, bracketPaint)

        val cx = w / 2f
        val cy = h / 2f
        val guideHalf = dp(20f)
        canvas.drawLine(cx - guideHalf, cy, cx + guideHalf, cy, guidePaint)

        val linePaint = if (abs(rollDeg) <= 1.5f) levelPaint else horizonPaint
        val horizonHalf = dp(48f)
        canvas.save()
        canvas.rotate(-rollDeg, cx, cy)
        canvas.drawLine(cx - horizonHalf, cy, cx - dp(10f), cy, linePaint)
        canvas.drawLine(cx + dp(10f), cy, cx + horizonHalf, cy, linePaint)
        canvas.restore()

        canvas.drawCircle(cx, cy, dp(2.5f), centerDotPaint)

        if (flashStartMs > 0L) {
            val elapsed = SystemClock.uptimeMillis() - flashStartMs
            if (elapsed < FLASH_DURATION_MS) {
                val frac = 1f - (elapsed.toFloat() / FLASH_DURATION_MS.toFloat())
                flashPaint.alpha = (frac * 180f).toInt().coerceIn(0, 180)
                canvas.drawRect(frameRect, flashPaint)
                postInvalidateOnAnimation()
            } else {
                flashStartMs = 0L
            }
        }
    }

    private fun dp(value: Float): Float = value * resources.displayMetrics.density

    companion object {
        private const val FLASH_DURATION_MS = 140L
    }
}
