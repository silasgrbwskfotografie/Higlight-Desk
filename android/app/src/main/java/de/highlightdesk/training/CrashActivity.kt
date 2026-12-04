package de.highlightdesk.training

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.widget.ScrollView
import android.widget.TextView

class CrashActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tv = TextView(this)
        tv.setTextIsSelectable(true)
        tv.setTextColor(Color.WHITE)
        tv.textSize = 13f
        tv.setPadding(24, 24, 24, 24)
        tv.text = "Highlight Desk Training ist abgestürzt.\nBitte Screenshot an Claude schicken:\n\n" +
            (intent.getStringExtra("trace") ?: "keine Meldung")
        val sv = ScrollView(this)
        sv.setBackgroundColor(Color.parseColor("#0A0E0C"))
        sv.addView(tv)
        setContentView(sv)
    }
}
