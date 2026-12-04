package de.highlightdesk.training

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PointF
import android.graphics.RectF
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import android.widget.FrameLayout
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.sin

/** Rahmen, der seinen Inhalt im festen Seitenverhaeltnis (Standard 16:9) einpasst. */
class AspectFrame @JvmOverloads constructor(c: Context, a: AttributeSet? = null) : FrameLayout(c, a) {
    var ratio = 16f / 9f
        set(v) {
            field = v
            requestLayout()
        }

    override fun onMeasure(widthSpec: Int, heightSpec: Int) {
        val w = MeasureSpec.getSize(widthSpec)
        val h = MeasureSpec.getSize(heightSpec)
        var nw = w
        var nh = (w / ratio).toInt()
        if (nh > h) {
            nh = h
            nw = (h * ratio).toInt()
        }
        super.onMeasure(
            MeasureSpec.makeMeasureSpec(nw, MeasureSpec.EXACTLY),
            MeasureSpec.makeMeasureSpec(nh, MeasureSpec.EXACTLY)
        )
    }
}

/** Zeitleiste mit Markierungen, Farbe nach Seite. Tippen oder ziehen springt im Video. */
class TimelineView @JvmOverloads constructor(c: Context, a: AttributeSet? = null) : View(c, a) {
    var durationMs = 0
    var positionMs = 0
        set(v) {
            field = v
            invalidate()
        }
    var markers: List<Marker> = emptyList()
        set(v) {
            field = v
            invalidate()
        }
    var onSeek: ((Int) -> Unit)? = null

    private val track = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor(Ui.LINE2) }
    private val tick = Paint(Paint.ANTI_ALIAS_FLAG)
    private val head = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor(Ui.TEXT) }

    private fun dpf(v: Float) = v * resources.displayMetrics.density

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        val th = dpf(10f)
        canvas.drawRoundRect(RectF(0f, h / 2 - th / 2, w, h / 2 + th / 2), th / 2, th / 2, track)
        if (durationMs <= 0) return
        for (m in markers) {
            val x = (m.tMs.toFloat() / durationMs) * w
            tick.color = Color.parseColor(Ui.sideColor(m.side))
            canvas.drawRoundRect(RectF(x - dpf(3f), dpf(6f), x + dpf(3f), h - dpf(6f)), dpf(3f), dpf(3f), tick)
        }
        val px = (positionMs.toFloat() / durationMs) * w
        canvas.drawRect(px - dpf(1.5f), 0f, px + dpf(1.5f), h, head)
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (durationMs <= 0) return false
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_MOVE -> {
                parent?.requestDisallowInterceptTouchEvent(true)
                val f = (e.x / max(1, width)).coerceIn(0f, 1f)
                onSeek?.invoke((f * durationMs).toInt())
                return true
            }
        }
        return true
    }
}

/** Zeichenflaeche ueber dem Video: Stift, Linie, Pfeil, Kreis. */
class DrawView @JvmOverloads constructor(c: Context, a: AttributeSet? = null) : View(c, a) {
    class Shape(val tool: String, val color: Int) {
        val pts = mutableListOf<PointF>()
    }

    var tool = "none"
    var strokeScale = 1f
    var color = Color.parseColor("#FFD400")
    val shapes = mutableListOf<Shape>()
    private var current: Shape? = null

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }

    fun undo() {
        if (shapes.isNotEmpty()) {
            shapes.removeAt(shapes.size - 1)
            invalidate()
        }
    }

    fun clear() {
        shapes.clear()
        current = null
        invalidate()
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (tool == "none") return false
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val s = Shape(tool, color)
                s.pts.add(PointF(e.x, e.y))
                s.pts.add(PointF(e.x, e.y))
                current = s
            }
            MotionEvent.ACTION_MOVE -> {
                val s = current ?: return true
                if (s.tool == "pen") s.pts.add(PointF(e.x, e.y)) else s.pts[1] = PointF(e.x, e.y)
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                val s = current
                if (s != null) {
                    val a = s.pts.first()
                    val b = s.pts.last()
                    if (hypot(b.x - a.x, b.y - a.y) > 6f) shapes.add(s)
                }
                current = null
            }
        }
        invalidate()
        return true
    }

    override fun onDraw(canvas: Canvas) {
        drawAll(canvas, 1f)
    }

    /** Zeichnet alle Formen, skaliert (fuer das gespeicherte Standbild). */
    fun drawAll(canvas: Canvas, scale: Float) {
        paint.strokeWidth = 5f * strokeScale * resources.displayMetrics.density * scale
        for (s in shapes) drawShape(canvas, s, scale)
        current?.let { drawShape(canvas, it, scale) }
    }

    private fun drawShape(canvas: Canvas, s: Shape, k: Float) {
        paint.color = s.color
        val a = s.pts.first()
        val b = s.pts.last()
        when (s.tool) {
            "pen" -> {
                for (i in 1 until s.pts.size) {
                    canvas.drawLine(s.pts[i - 1].x * k, s.pts[i - 1].y * k, s.pts[i].x * k, s.pts[i].y * k, paint)
                }
            }
            "line" -> canvas.drawLine(a.x * k, a.y * k, b.x * k, b.y * k, paint)
            "arrow" -> {
                canvas.drawLine(a.x * k, a.y * k, b.x * k, b.y * k, paint)
                val ang = atan2((b.y - a.y).toDouble(), (b.x - a.x).toDouble())
                val len = 26f * resources.displayMetrics.density * k
                for (d in doubleArrayOf(0.5, -0.5)) {
                    val x2 = b.x * k - (len * cos(ang + d)).toFloat()
                    val y2 = b.y * k - (len * sin(ang + d)).toFloat()
                    canvas.drawLine(b.x * k, b.y * k, x2, y2, paint)
                }
            }
            "circle" -> {
                val r = hypot(b.x - a.x, b.y - a.y) / 2f
                canvas.drawCircle((a.x + b.x) / 2f * k, (a.y + b.y) / 2f * k, r * k, paint)
            }
        }
    }
}
