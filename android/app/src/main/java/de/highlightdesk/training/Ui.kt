package de.highlightdesk.training

import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.widget.Button

/** Farben und Hilfen im Stil des originalen Highlight Desk. */
object Ui {
    const val BG = "#0A0E0C"
    const val HEAD = "#0D1310"
    const val LINE = "#26322B"
    const val LINE2 = "#33423A"
    const val TEXT = "#EEF4F0"
    const val MUTED = "#8C9D94"
    const val HOME = "#C8202F"
    const val AWAY = "#1470B8"
    const val GOAL = "#19B45A"
    const val NEUTRAL = "#33423A"

    fun sideColor(side: String): String = when (side) {
        "Offense" -> HOME
        "Defense" -> AWAY
        else -> "#7D9686"
    }

    fun round(color: String, radiusPx: Int): GradientDrawable {
        val d = GradientDrawable()
        d.setColor(Color.parseColor(color))
        d.cornerRadius = radiusPx.toFloat()
        return d
    }

    fun styleButton(b: Button, color: String, radiusPx: Int) {
        b.backgroundTintList = null
        b.background = round(color, radiusPx)
        b.setTextColor(Color.parseColor(TEXT))
        b.isAllCaps = false
        b.stateListAnimator = null
    }

    fun tint(color: String): ColorStateList = ColorStateList.valueOf(Color.parseColor(color))
}
