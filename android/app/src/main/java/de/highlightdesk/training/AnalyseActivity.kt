package de.highlightdesk.training

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.media.MediaPlayer
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.PixelCopy
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.documentfile.provider.DocumentFile
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Analyse: Training von der SSD abspielen, Markierungen auf der Zeitleiste, Zeichnen, Standbild speichern. */
class AnalyseActivity : AppCompatActivity() {

    private lateinit var aspect: AspectFrame
    private lateinit var surface: SurfaceView
    private lateinit var draw: DrawView
    private lateinit var timeline: TimelineView
    private lateinit var timeText: TextView
    private lateinit var infoText: TextView
    private lateinit var listBox: LinearLayout
    private lateinit var playButton: Button
    private lateinit var leftScroll: ScrollView
    private lateinit var toolsBox: LinearLayout
    private lateinit var bigButton: Button
    private lateinit var loopText: TextView
    private var loopA = -1
    private var loopB = -1
    private var selected: Marker? = null
    private val favs = mutableSetOf<Long>()
    private var bigMode = false

    private var mp: MediaPlayer? = null
    private var surfaceReady = false
    private var prepared = false
    private var pendingUri: Uri? = null
    private var videoName = "Training"
    private var speed = 1f
    private var filter = "Alle"
    private var allMarkers = listOf<Marker>()

    private class PlayItem(val nr: Int, val side: String, val type: String, val play: String,
                           val result: String, val file: String, val secs: String)

    private var plays = listOf<PlayItem>()
    private var selectedPlay: PlayItem? = null
    private val favPlays = mutableSetOf<Int>()
    private var sessionDoc: DocumentFile? = null
    private var sessionInternal: File? = null
    private var pendingLabel: String? = null
    private lateinit var listHead: TextView
    private val handler = Handler(Looper.getMainLooper())
    private val speedButtons = mutableMapOf<Float, Button>()
    private val filterButtons = mutableMapOf<String, Button>()
    private val toolButtons = mutableMapOf<String, Button>()

    private val ticker = object : Runnable {
        override fun run() {
            val p = mp
            if (p != null && prepared) {
                try {
                    val pos = p.currentPosition
                    if (loopA >= 0 && loopB > loopA && p.isPlaying && pos >= loopB) {
                        p.seekTo(loopA.toLong(), MediaPlayer.SEEK_CLOSEST)
                    }
                    timeline.positionMs = pos
                    timeText.text = fmt(pos) + " / " + fmt(timeline.durationMs)
                    playButton.text = if (p.isPlaying) "Pause" else "Abspielen"
                } catch (e: Exception) {
                    // Player gerade nicht bereit
                }
            }
            handler.postDelayed(this, 100)
        }
    }

    private val videoPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            try {
                contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } catch (e: Exception) {
                // nicht kritisch
            }
            openVideo(uri)
        }
    }

    private val csvPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) loadMarkers(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.HORIZONTAL
        root.setBackgroundColor(Color.parseColor(Ui.BG))

        // ---------------- links: Kopf, Dateien, Filter, Markierungsliste (wie im Original)
        leftScroll = ScrollView(this)
        val side = LinearLayout(this)
        side.orientation = LinearLayout.VERTICAL
        side.setPadding(dp(10), dp(8), dp(10), dp(8))
        leftScroll.addView(side)
        root.addView(leftScroll, LinearLayout.LayoutParams(0, -1, 1.1f))

        val head = LinearLayout(this)
        head.orientation = LinearLayout.HORIZONTAL
        head.gravity = android.view.Gravity.CENTER_VERTICAL
        val icon = android.widget.ImageView(this)
        icon.setImageResource(R.drawable.hd_icon)
        head.addView(icon, LinearLayout.LayoutParams(dp(40), dp(40)))
        val titles = LinearLayout(this)
        titles.orientation = LinearLayout.VERTICAL
        titles.addView(text("Highlight Desk", 17f, Ui.TEXT, true))
        titles.addView(text("Analyse", 12f, Ui.GOAL, true))
        val tl0 = LinearLayout.LayoutParams(0, -2, 1f)
        tl0.leftMargin = dp(8)
        head.addView(titles, tl0)
        head.addView(btn("Zurück", Ui.NEUTRAL) { finish() }, LinearLayout.LayoutParams(-2, dp(42)))
        side.addView(head)

        val files = LinearLayout(this)
        files.orientation = LinearLayout.VERTICAL
        files.addView(btn("Video öffnen", Ui.GOAL) { videoPicker.launch(arrayOf("video/*")) }, full(44))
        files.addView(btn("Session neu laden", Ui.NEUTRAL) { loadSession() }, full(44))
        files.addView(btn("Markierungen laden", Ui.NEUTRAL) { csvPicker.launch(arrayOf("*/*")) }, full(44))
        side.addView(files, top(8))
        infoText = text("Noch kein Video geöffnet", 12f, Ui.MUTED, false)
        side.addView(infoText, top(4))

        side.addView(text("FILTER", 12f, Ui.MUTED, true), top(8))
        val fr1 = LinearLayout(this)
        fr1.orientation = LinearLayout.HORIZONTAL
        val fr2 = LinearLayout(this)
        fr2.orientation = LinearLayout.HORIZONTAL
        for ((i, f) in listOf("Alle", "Offense", "Defense", "Allgemein", "Merkliste").withIndex()) {
            val b = btn(f, Ui.NEUTRAL) { setFilter(f) }
            filterButtons[f] = b
            (if (i < 2) fr1 else fr2).addView(b, weight(42))
        }
        side.addView(fr1, top(2))
        side.addView(fr2, top(0))

        listHead = text("MARKIERUNGEN", 12f, Ui.MUTED, true)
        side.addView(listHead, top(8))
        listBox = LinearLayout(this)
        listBox.orientation = LinearLayout.VERTICAL
        side.addView(listBox, top(2))

        // ---------------- rechts: Video groß, darunter Zeitleiste und Werkzeuge
        val right = LinearLayout(this)
        right.orientation = LinearLayout.VERTICAL
        root.addView(right, LinearLayout.LayoutParams(0, -1, 3f))

        val stage = android.widget.FrameLayout(this)
        stage.setBackgroundColor(Color.BLACK)
        aspect = AspectFrame(this)
        surface = SurfaceView(this)
        draw = DrawView(this)
        aspect.addView(surface, android.widget.FrameLayout.LayoutParams(-1, -1))
        aspect.addView(draw, android.widget.FrameLayout.LayoutParams(-1, -1))
        stage.addView(aspect, android.widget.FrameLayout.LayoutParams(-2, -2, android.view.Gravity.CENTER))
        val big = btn("Video groß", "#CC0A0E0C") { toggleBig() }
        bigButton = big
        val blp = android.widget.FrameLayout.LayoutParams(-2, dp(40), android.view.Gravity.TOP or android.view.Gravity.END)
        blp.setMargins(dp(8), dp(8), dp(8), dp(8))
        stage.addView(big, blp)
        right.addView(stage, LinearLayout.LayoutParams(-1, 0, 1f))

        toolsBox = LinearLayout(this)
        toolsBox.orientation = LinearLayout.VERTICAL
        toolsBox.setPadding(dp(8), dp(4), dp(8), dp(4))
        right.addView(toolsBox, LinearLayout.LayoutParams(-1, -2))

        timeline = TimelineView(this)
        timeline.onSeek = { ms -> seekTo(ms) }
        toolsBox.addView(timeline, LinearLayout.LayoutParams(-1, dp(38)))
        val tline = LinearLayout(this)
        tline.orientation = LinearLayout.HORIZONTAL
        timeText = text("00:00:00 / 00:00:00", 14f, Ui.TEXT, true)
        tline.addView(timeText, LinearLayout.LayoutParams(0, -2, 1f))
        loopText = text("", 13f, Ui.GOAL, true)
        tline.addView(loopText)
        toolsBox.addView(tline)

        val tr1 = LinearLayout(this)
        tr1.orientation = LinearLayout.HORIZONTAL
        tr1.addView(btn("Marker zurück", Ui.NEUTRAL) { jumpMarker(-1) }, weight(44))
        tr1.addView(btn("-5 s", Ui.NEUTRAL) { skip(-5000) }, weight(44))
        tr1.addView(btn("Bild -", Ui.NEUTRAL) { step(-40) }, weight(44))
        playButton = btn("Abspielen", Ui.HOME) { togglePlay() }
        tr1.addView(playButton, weight(44))
        tr1.addView(btn("Bild +", Ui.NEUTRAL) { step(40) }, weight(44))
        tr1.addView(btn("+5 s", Ui.NEUTRAL) { skip(5000) }, weight(44))
        tr1.addView(btn("Marker weiter", Ui.NEUTRAL) { jumpMarker(1) }, weight(44))
        toolsBox.addView(tr1)

        val tr2 = LinearLayout(this)
        tr2.orientation = LinearLayout.HORIZONTAL
        for (sp in floatArrayOf(0.25f, 0.5f, 1f)) {
            val label = if (sp == 1f) "1x" else (if (sp == 0.5f) "0,5x" else "0,25x")
            val b = btn(label, Ui.NEUTRAL) { setSpeed(sp) }
            speedButtons[sp] = b
            tr2.addView(b, weight(44))
        }
        tr2.addView(btn("Zum Ereignis", Ui.NEUTRAL) { toEvent() }, weight(44))
        tr2.addView(btn("Start A", Ui.NEUTRAL) { setLoopA() }, weight(44))
        tr2.addView(btn("Ende B", Ui.NEUTRAL) { setLoopB() }, weight(44))
        tr2.addView(btn("Schleife aus", Ui.NEUTRAL) { clearLoop() }, weight(44))
        tr2.addView(btn("Merken", Ui.NEUTRAL) { toggleFav() }, weight(44))
        toolsBox.addView(tr2)
        setSpeed(1f)

        val dr = LinearLayout(this)
        dr.orientation = LinearLayout.HORIZONTAL
        for (t in listOf("pen" to "Stift", "line" to "Linie", "arrow" to "Pfeil", "circle" to "Kreis")) {
            val b = btn(t.second, Ui.NEUTRAL) { setTool(t.first) }
            toolButtons[t.first] = b
            dr.addView(b, weight(44))
        }
        dr.addView(colorBtn("#FFD400"), weight(44))
        dr.addView(colorBtn("#C8202F"), weight(44))
        dr.addView(colorBtn("#1470B8"), weight(44))
        dr.addView(colorBtn("#FFFFFF"), weight(44))
        toolsBox.addView(dr)

        val dr2 = LinearLayout(this)
        dr2.orientation = LinearLayout.HORIZONTAL
        dr2.addView(btn("dünn", Ui.NEUTRAL) { draw.strokeScale = 0.6f }, weight(44))
        dr2.addView(btn("mittel", Ui.NEUTRAL) { draw.strokeScale = 1f }, weight(44))
        dr2.addView(btn("dick", Ui.NEUTRAL) { draw.strokeScale = 1.8f }, weight(44))
        dr2.addView(btn("Zurück", Ui.NEUTRAL) { draw.undo() }, weight(44))
        dr2.addView(btn("Alles löschen", Ui.NEUTRAL) { draw.clear() }, weight(44))
        dr2.addView(btn("Bild speichern", Ui.GOAL) { saveStill() }, LinearLayout.LayoutParams(0, dp(44), 2f).also { it.setMargins(dp(2), dp(2), dp(2), dp(2)) })
        toolsBox.addView(dr2)

        setFilter("Alle")
        setContentView(root)
        loadSession()
        goFullscreen()

        surface.holder.addCallback(object : SurfaceHolder.Callback {
            override fun surfaceCreated(holder: SurfaceHolder) {
                surfaceReady = true
                mp?.setDisplay(holder)
                val u = pendingUri
                if (u != null && mp == null) {
                    pendingUri = null
                    openVideo(u, pendingLabel)
                }
            }

            override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}

            override fun surfaceDestroyed(holder: SurfaceHolder) {
                surfaceReady = false
                mp?.setDisplay(null)
            }
        })
        handler.post(ticker)
    }

    override fun onStop() {
        try {
            mp?.pause()
        } catch (e: Exception) {
            // egal
        }
        super.onStop()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        try {
            mp?.release()
        } catch (e: Exception) {
            // egal
        }
        mp = null
        super.onDestroy()
    }

    // ----------------------------------------------------------------- Video

    private fun openVideo(uri: Uri, label: String? = null) {
        if (!surfaceReady) {
            pendingUri = uri
            pendingLabel = label
            return
        }
        clearLoop()
        draw.clear()
        try {
            mp?.release()
        } catch (e: Exception) {
            // egal
        }
        prepared = false
        val name = label ?: DocumentFile.fromSingleUri(this, uri)?.name ?: "Training.mp4"
        videoName = name.substringBeforeLast('.')
        infoText.text = "Lade: $name"
        val p = MediaPlayer()
        mp = p
        try {
            p.setDataSource(this, uri)
            p.setDisplay(surface.holder)
            p.setOnPreparedListener { m ->
                prepared = true
                if (m.videoWidth > 0 && m.videoHeight > 0) {
                    aspect.ratio = m.videoWidth.toFloat() / m.videoHeight.toFloat()
                }
                timeline.durationMs = m.duration
                infoText.text = name
                m.seekTo(0L, MediaPlayer.SEEK_CLOSEST)
                applySpeed()
                if (plays.isEmpty()) findMarkersNextToVideo()
            }
            p.setOnErrorListener { _, what, extra ->
                infoText.text = "Video lässt sich nicht abspielen (Fehler $what/$extra)"
                true
            }
            p.prepareAsync()
        } catch (e: Exception) {
            infoText.text = "Video konnte nicht geöffnet werden: " + (e.message ?: "")
        }
    }

    private fun togglePlay() {
        val p = mp ?: return
        if (!prepared) return
        try {
            if (p.isPlaying) {
                p.pause()
            } else {
                p.start()
                applySpeed()
            }
        } catch (e: Exception) {
            // egal
        }
    }

    private fun seekTo(ms: Int) {
        val p = mp ?: return
        if (!prepared) return
        val t = ms.coerceIn(0, timeline.durationMs)
        p.seekTo(t.toLong(), MediaPlayer.SEEK_CLOSEST)
        timeline.positionMs = t
    }

    private fun skip(deltaMs: Int) {
        val p = mp ?: return
        if (prepared) seekTo(p.currentPosition + deltaMs)
    }

    /** Einzelbild: anhalten und um etwa ein Bild vor oder zurück. */
    private fun step(deltaMs: Int) {
        val p = mp ?: return
        if (!prepared) return
        if (p.isPlaying) p.pause()
        seekTo(p.currentPosition + deltaMs)
    }

    private fun setSpeed(s: Float) {
        speed = s
        for ((k, b) in speedButtons) {
            Ui.styleButton(b, if (k == s) Ui.GOAL else Ui.NEUTRAL, dp(10))
        }
        applySpeed()
    }

    private fun applySpeed() {
        val p = mp ?: return
        if (!prepared) return
        try {
            val wasPlaying = p.isPlaying
            p.playbackParams = p.playbackParams.setSpeed(speed)
            if (!wasPlaying && p.isPlaying) p.pause()
        } catch (e: Exception) {
            Toast.makeText(this, "Dieses Tempo geht auf dem Gerät nicht", Toast.LENGTH_SHORT).show()
        }
    }

    // ----------------------------------------------------------- Markierungen

    private fun findMarkersNextToVideo() {
        val saved = getSharedPreferences("hd", Context.MODE_PRIVATE).getString("tree", null) ?: return
        try {
            val tree = DocumentFile.fromTreeUri(this, Uri.parse(saved)) ?: return
            val f = tree.findFile(videoName + "_Markierungen.csv")
            if (f != null) loadMarkers(f.uri)
        } catch (e: Exception) {
            // dann manuell laden
        }
    }

    private fun loadMarkers(uri: Uri) {
        try {
            val lines = contentResolver.openInputStream(uri)!!.bufferedReader(Charsets.UTF_8).readLines()
            val list = mutableListOf<Marker>()
            for ((i, line) in lines.withIndex()) {
                if (i == 0 || line.isBlank()) continue
                val parts = line.split(';')
                if (parts.size < 4) continue
                val sec = parts[1].replace(',', '.').toDoubleOrNull() ?: continue
                list.add(Marker((sec * 1000).toLong(), parts[2].trim(), parts[3].trim()))
            }
            plays = emptyList()
            allMarkers = list.sortedBy { it.tMs }
            refreshMarkers()
            Toast.makeText(this, "${allMarkers.size} Markierungen geladen", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(this, "Markierungen nicht lesbar: " + (e.message ?: ""), Toast.LENGTH_LONG).show()
        }
    }

    // ------------------------------------------------------------ Session mit Plays

    /** Liest die Plays.csv der aktuellen Session (SSD Ordner oder interner Speicher). */
    private fun loadSession() {
        val prefs = getSharedPreferences("hd", Context.MODE_PRIVATE)
        val name = prefs.getString("session", null)
        if (name == null) {
            infoText.text = "Noch keine Session aufgenommen"
            return
        }
        sessionDoc = null
        sessionInternal = File(getExternalFilesDir("Training") ?: filesDir, name)
        var lines: List<String>? = null
        try {
            val saved = prefs.getString("tree", null)
            val tree = saved?.let { DocumentFile.fromTreeUri(this, Uri.parse(it)) }
            val dir = tree?.findFile(name)?.takeIf { it.isDirectory }
            sessionDoc = dir
            val csv = dir?.findFile("Plays.csv")
            if (csv != null) {
                lines = contentResolver.openInputStream(csv.uri)?.bufferedReader(Charsets.UTF_8)?.readLines()
            }
        } catch (e: Exception) {
            // dann intern versuchen
        }
        if (lines == null) {
            val f = File(sessionInternal!!, "Plays.csv")
            if (f.exists()) lines = f.readLines(Charsets.UTF_8)
        }
        if (lines == null) {
            infoText.text = "Session \"$name\" hat noch keine Plays"
            return
        }
        val list = mutableListOf<PlayItem>()
        for ((i, line) in lines.withIndex()) {
            if (i == 0 || line.isBlank()) continue
            val p = line.trimStart('\uFEFF').split(';')
            if (p.size < 7) continue
            val nr = p[0].trim().toIntOrNull() ?: continue
            list.add(PlayItem(nr, p[1].trim(), p[2].trim(), p[3].trim(), p[4].trim(), p[5].trim(), p[6].trim()))
        }
        plays = list.sortedBy { it.nr }
        allMarkers = emptyList()
        selectedPlay = null
        infoText.text = "Session: $name, ${plays.size} Plays"
        refreshMarkers()
    }

    private fun playUri(item: PlayItem): Uri? {
        val doc = sessionDoc?.findFile(item.file)
        if (doc != null) return doc.uri
        val f = File(sessionInternal ?: return null, item.file)
        return if (f.exists()) Uri.fromFile(f) else null
    }

    private fun visiblePlays(): List<PlayItem> =
        when (filter) {
            "Alle" -> plays
            "Merkliste" -> plays.filter { favPlays.contains(it.nr) }
            else -> plays.filter { it.side == filter }
        }

    private fun playLabel(item: PlayItem): String {
        val title = String.format(java.util.Locale.US, "%03d", item.nr) + "  " + item.side + " " + item.type +
            (if (item.play.isEmpty()) "" else " " + item.play)
        return (if (favPlays.contains(item.nr)) "* " else "") + title + "\n" + item.result + "   " + item.secs + " s"
    }

    private fun openPlay(item: PlayItem) {
        val uri = playUri(item)
        if (uri == null) {
            Toast.makeText(this, "Clip " + item.file + " nicht gefunden", Toast.LENGTH_LONG).show()
            return
        }
        selectedPlay = item
        openVideo(uri, item.file)
        refreshMarkers()
    }

    private fun refreshPlays() {
        listHead.text = "PLAYS DER SESSION"
        timeline.markers = emptyList()
        listBox.removeAllViews()
        val vis = visiblePlays()
        if (vis.isEmpty()) {
            listBox.addView(text("Keine Plays", 13f, Ui.MUTED, false))
            return
        }
        for (item in vis) {
            val b = Button(this)
            b.text = playLabel(item)
            b.isAllCaps = false
            b.gravity = android.view.Gravity.CENTER_VERTICAL or android.view.Gravity.START
            val on = selectedPlay?.nr == item.nr
            Ui.styleButton(b, if (on) Ui.GOAL else Ui.sideColor(item.side), dp(10))
            b.setOnClickListener { openPlay(item) }
            val lp = LinearLayout.LayoutParams(-1, dp(62))
            lp.topMargin = dp(3)
            listBox.addView(b, lp)
        }
    }

    private fun visibleMarkers(): List<Marker> =
        when (filter) {
            "Alle" -> allMarkers
            "Merkliste" -> allMarkers.filter { favs.contains(it.tMs) }
            else -> allMarkers.filter { it.side == filter }
        }

    private fun setFilter(f: String) {
        filter = f
        for ((k, b) in filterButtons) {
            val col = if (k == f) (if (k == "Alle" || k == "Merkliste") Ui.GOAL else Ui.sideColor(k)) else Ui.NEUTRAL
            Ui.styleButton(b, col, dp(10))
        }
        refreshMarkers()
    }

    private fun refreshMarkers() {
        if (!::listBox.isInitialized) return
        if (plays.isNotEmpty()) {
            refreshPlays()
            return
        }
        listHead.text = "MARKIERUNGEN"
        val vis = visibleMarkers()
        timeline.markers = vis
        listBox.removeAllViews()
        if (vis.isEmpty()) {
            listBox.addView(text("Keine Markierungen", 13f, Ui.MUTED, false))
            return
        }
        for (m in vis) {
            val b = Button(this)
            b.text = (if (favs.contains(m.tMs)) "* " else "") + fmt(m.tMs.toInt()) + "   " + m.side + ": " + m.label
            b.gravity = android.view.Gravity.CENTER_VERTICAL or android.view.Gravity.START
            Ui.styleButton(b, Ui.sideColor(m.side), dp(10))
            b.setOnClickListener {
                selected = m
                seekTo((m.tMs - 3000).toInt().coerceAtLeast(0))
            }
            val lp = LinearLayout.LayoutParams(-1, dp(46))
            lp.topMargin = dp(3)
            listBox.addView(b, lp)
        }
    }

    private fun jumpMarker(dir: Int) {
        if (plays.isNotEmpty()) {
            val vis = visiblePlays()
            if (vis.isEmpty()) return
            val i = vis.indexOfFirst { it.nr == selectedPlay?.nr }
            val next = if (dir > 0) vis.getOrNull(i + 1) ?: (if (i < 0) vis.first() else null) else vis.getOrNull(i - 1)
            if (next != null) openPlay(next)
            return
        }
        val p = mp ?: return
        if (!prepared) return
        val vis = visibleMarkers()
        if (vis.isEmpty()) return
        val now = p.currentPosition + 3000L
        val target = if (dir > 0) vis.firstOrNull { it.tMs > now + 500 } else vis.lastOrNull { it.tMs < now - 500 }
        if (target != null) seekTo((target.tMs - 3000).toInt().coerceAtLeast(0))
    }

    // ------------------------------------------------- Schleife, Merken, Vollbild

    private fun updateLoopText() {
        loopText.text = when {
            loopA >= 0 && loopB > loopA -> "Schleife " + fmt(loopA) + " bis " + fmt(loopB)
            loopA >= 0 -> "A " + fmt(loopA)
            else -> ""
        }
    }

    private fun setLoopA() {
        val p = mp ?: return
        if (!prepared) return
        loopA = p.currentPosition
        if (loopB <= loopA) loopB = -1
        updateLoopText()
    }

    private fun setLoopB() {
        val p = mp ?: return
        if (!prepared || loopA < 0) return
        if (p.currentPosition > loopA) {
            loopB = p.currentPosition
            updateLoopText()
            if (!p.isPlaying) {
                p.seekTo(loopA.toLong(), MediaPlayer.SEEK_CLOSEST)
                p.start()
                applySpeed()
            }
        }
    }

    private fun clearLoop() {
        loopA = -1
        loopB = -1
        updateLoopText()
    }

    private fun toEvent() {
        if (plays.isNotEmpty()) {
            seekTo(0)
            return
        }
        val m = selected ?: return
        seekTo(m.tMs.toInt())
    }

    private fun toggleFav() {
        val sp = selectedPlay
        if (plays.isNotEmpty()) {
            if (sp == null) {
                Toast.makeText(this, "Erst links einen Play antippen", Toast.LENGTH_SHORT).show()
                return
            }
            if (!favPlays.remove(sp.nr)) favPlays.add(sp.nr)
            refreshMarkers()
            return
        }
        val m = selected
        if (m == null) {
            Toast.makeText(this, "Erst links eine Markierung antippen", Toast.LENGTH_SHORT).show()
            return
        }
        if (!favs.remove(m.tMs)) favs.add(m.tMs)
        refreshMarkers()
    }

    private fun toggleBig() {
        bigMode = !bigMode
        leftScroll.visibility = if (bigMode) View.GONE else View.VISIBLE
        bigButton.text = if (bigMode) "Normal" else "Video groß"
    }

    private fun goFullscreen() {
        val c = androidx.core.view.WindowInsetsControllerCompat(window, window.decorView)
        c.systemBarsBehavior = androidx.core.view.WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        c.hide(androidx.core.view.WindowInsetsCompat.Type.systemBars())
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) goFullscreen()
    }

    // --------------------------------------------------------------- Zeichnen

    private fun setTool(t: String) {
        draw.tool = if (draw.tool == t) "none" else t
        for ((k, b) in toolButtons) {
            Ui.styleButton(b, if (k == draw.tool) Ui.GOAL else Ui.NEUTRAL, dp(10))
        }
        if (draw.tool != "none") {
            try {
                val p = mp
                if (p != null && prepared && p.isPlaying) p.pause()
            } catch (e: Exception) {
                // egal
            }
        }
    }

    private fun colorBtn(hex: String): Button {
        val b = Button(this)
        Ui.styleButton(b, hex, dp(10))
        b.setOnClickListener { draw.color = Color.parseColor(hex) }
        val lp = LinearLayout.LayoutParams(0, dp(46), 1f)
        lp.setMargins(dp(2), dp(2), dp(2), dp(2))
        b.layoutParams = lp
        return b
    }

    /** Speichert das aktuelle Bild samt Zeichnung als PNG auf die SSD (oder intern). */
    private fun saveStill() {
        if (!prepared || surface.width <= 0 || surface.height <= 0) {
            Toast.makeText(this, "Erst ein Video öffnen", Toast.LENGTH_SHORT).show()
            return
        }
        val bmp = Bitmap.createBitmap(surface.width, surface.height, Bitmap.Config.ARGB_8888)
        PixelCopy.request(surface, bmp, { code ->
            if (code == PixelCopy.SUCCESS) {
                val canvas = Canvas(bmp)
                val k = if (draw.width > 0) bmp.width.toFloat() / draw.width else 1f
                draw.drawAll(canvas, k)
                writeStill(bmp)
            } else {
                Toast.makeText(this, "Bild konnte nicht gelesen werden (Code $code)", Toast.LENGTH_LONG).show()
            }
        }, handler)
    }

    private fun writeStill(bmp: Bitmap) {
        val stamp = SimpleDateFormat("HHmmss", Locale.GERMANY).format(Date())
        val name = videoName + "_Standbild_" + fmt(mp?.currentPosition ?: 0).replace(":", "-") + "_" + stamp + ".png"
        try {
            val saved = getSharedPreferences("hd", Context.MODE_PRIVATE).getString("tree", null)
            val tree = if (saved != null) DocumentFile.fromTreeUri(this, Uri.parse(saved)) else null
            if (tree != null && tree.canWrite()) {
                val doc = tree.createFile("image/png", name)
                if (doc != null) {
                    contentResolver.openOutputStream(doc.uri, "w")!!.use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
                    Toast.makeText(this, "Auf SSD gespeichert: $name", Toast.LENGTH_LONG).show()
                    return
                }
            }
            val dir = getExternalFilesDir("Training") ?: filesDir
            dir.mkdirs()
            File(dir, name).outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
            Toast.makeText(this, "Intern gespeichert: $name", Toast.LENGTH_LONG).show()
        } catch (e: Exception) {
            Toast.makeText(this, "Speichern fehlgeschlagen: " + (e.message ?: ""), Toast.LENGTH_LONG).show()
        }
    }

    // ----------------------------------------------------------------- Hilfen

    private fun text(t: String, size: Float, color: String, bold: Boolean): TextView {
        val v = TextView(this)
        v.text = t
        v.textSize = size
        v.setTextColor(Color.parseColor(color))
        if (bold) v.setTypeface(null, android.graphics.Typeface.BOLD)
        return v
    }

    private fun btn(label: String, color: String, onClick: () -> Unit): Button {
        val b = Button(this)
        b.text = label
        b.textSize = 14f
        b.minWidth = 0
        b.minimumWidth = 0
        b.setPadding(dp(6), 0, dp(6), 0)
        Ui.styleButton(b, color, dp(10))
        b.setOnClickListener { onClick() }
        return b
    }

    private fun full(h: Int): LinearLayout.LayoutParams {
        val lp = LinearLayout.LayoutParams(-1, dp(h))
        lp.setMargins(dp(2), dp(2), dp(2), dp(2))
        return lp
    }

    private fun weight(h: Int = 48): LinearLayout.LayoutParams {
        val lp = LinearLayout.LayoutParams(0, dp(h), 1f)
        lp.setMargins(dp(2), dp(2), dp(2), dp(2))
        return lp
    }

    private fun top(margin: Int): LinearLayout.LayoutParams {
        val lp = LinearLayout.LayoutParams(-1, -2)
        lp.topMargin = dp(margin)
        return lp
    }

    private fun fmt(ms: Int): String {
        val total = ms / 1000
        return String.format(Locale.US, "%02d:%02d:%02d", total / 3600, (total % 3600) / 60, total % 60)
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()
}
