package de.highlightdesk.training

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.AutoCompleteTextView
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraInfo
import androidx.camera.camera2.interop.Camera2CameraInfo
import androidx.camera.camera2.interop.ExperimentalCamera2Interop
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.FallbackStrategy
import androidx.camera.video.FileDescriptorOutputOptions
import androidx.camera.video.FileOutputOptions
import androidx.camera.video.Quality
import androidx.camera.video.QualitySelector
import androidx.camera.video.Recorder
import androidx.camera.video.Recording
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.documentfile.provider.DocumentFile
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

/** Eine Markierung im Training: Zeit im Video, Seite und Ereignis. */
data class Marker(val tMs: Long, val side: String, val label: String)

class MainActivity : AppCompatActivity() {

    private lateinit var previewView: PreviewView
    private lateinit var timerText: TextView
    private lateinit var lastMarkerText: TextView
    private lateinit var statusText: TextView
    private lateinit var cameraSpinner: Spinner
    private lateinit var folderButton: Button
    private lateinit var folderText: TextView
    private lateinit var directBox: CheckBox
    private lateinit var nameEdit: EditText
    private lateinit var recButton: Button
    private lateinit var undoButton: Button
    private lateinit var tagsLayout: LinearLayout

    private var provider: ProcessCameraProvider? = null
    private var videoCapture: VideoCapture<Recorder>? = null
    private var recording: Recording? = null
    private var recordingActive = false
    private var startElapsed = 0L
    private var treeUri: Uri? = null
    private var baseName = ""
    private var internalFile: File? = null
    private var videoPfd: ParcelFileDescriptor? = null
    private val handler = Handler(Looper.getMainLooper())
    private var cameraLabels = listOf<String>()
    private var suppressSpinner = true
    private lateinit var uvcFrame: AspectFrame
    private lateinit var uvcSurface: android.view.SurfaceView
    private var uvc: UvcCamera? = null
    private var uvcActive = false
    private val uvcLabel = "USB-Kamera (UVC)"

    private val ticker = object : Runnable {
        override fun run() {
            if (recordingActive) {
                timerText.text = formatTime(SystemClock.elapsedRealtime() - startElapsed, false)
                handler.postDelayed(this, 250)
            }
        }
    }

    private val folderPicker = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) {
            try {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                )
            } catch (e: Exception) {
                // nicht kritisch
            }
            treeUri = uri
            getSharedPreferences("hd", Context.MODE_PRIVATE).edit().putString("tree", uri.toString()).apply()
            sessionDir = null
            showFolder()
            if (::playEdit.isInitialized) loadPlaybook()
        }
    }

    private val permissionRequest = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
        if (result[Manifest.permission.CAMERA] == true) {
            startCamera()
        } else {
            setStatus("Ohne Kamera Berechtigung geht es nicht. Bitte in den Android Einstellungen erlauben.")
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContentView(R.layout.activity_main)

        previewView = findViewById(R.id.preview)
        timerText = findViewById(R.id.timer)
        lastMarkerText = findViewById(R.id.lastMarker)
        statusText = findViewById(R.id.status)
        cameraSpinner = findViewById(R.id.cameraSpinner)
        folderButton = findViewById(R.id.folderButton)
        folderText = findViewById(R.id.folderText)
        directBox = findViewById(R.id.directBox)
        nameEdit = findViewById(R.id.nameEdit)
        recButton = findViewById(R.id.recButton)
        undoButton = findViewById(R.id.undoButton)
        tagsLayout = findViewById(R.id.tags)
        uvcFrame = findViewById(R.id.uvcFrame)
        uvcSurface = findViewById(R.id.uvcSurface)
        // Vorschau in echtem 16:9, nichts abschneiden
        previewView.scaleType = PreviewView.ScaleType.FIT_CENTER
        Ui.styleButton(folderButton, Ui.NEUTRAL, dp(10))
        Ui.styleButton(undoButton, Ui.NEUTRAL, dp(10))
        Ui.styleButton(recButton, Ui.HOME, dp(12))
        val analyseButton = findViewById<Button>(R.id.analyseButton)
        Ui.styleButton(analyseButton, Ui.GOAL, dp(10))
        analyseButton.setOnClickListener {
            if (clipBusy) {
                Toast.makeText(this, "Erst den Play beenden", Toast.LENGTH_SHORT).show()
            } else {
                startActivity(Intent(this, AnalyseActivity::class.java))
            }
        }

        val saved = getSharedPreferences("hd", Context.MODE_PRIVATE).getString("tree", null)
        if (saved != null) {
            treeUri = Uri.parse(saved)
        }
        showFolder()
        nameEdit.setText("Training " + SimpleDateFormat("yyyy-MM-dd HH-mm", Locale.GERMANY).format(Date()))

        folderButton.setOnClickListener { folderPicker.launch(null) }
        recButton.text = "NEUE SESSION"
        Ui.styleButton(recButton, Ui.NEUTRAL, dp(12))
        recButton.setOnClickListener { newSession() }
        undoButton.visibility = View.GONE
        playEdit = AutoCompleteTextView(this)
        playEdit.hint = "z. B. Power, Slant, Counter"
        playEdit.setSingleLine()
        playEdit.threshold = 1
        playEdit.setOnClickListener { if (playbook.isNotEmpty()) playEdit.showDropDown() }
        loadPlaybook()
        renderTags()

        cameraSpinner.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                if (suppressSpinner) {
                    suppressSpinner = false
                    return
                }
                if (!recordingActive) bindCamera()
            }

            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }

        setupUpdates()

        val needed = mutableListOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        val missing = needed.filter { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isEmpty()) startCamera() else permissionRequest.launch(missing.toTypedArray())
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        uvc?.release()
        super.onDestroy()
    }

    override fun onResume() {
        super.onResume()
        // Zurück aus den Android Einstellungen ("Apps aus dieser Quelle"): Update fortsetzen
        if (wantInstall && packageManager.canRequestPackageInstalls()) installUpdate()
    }

    // ---------------------------------------------------------------- Updates (GitHub, Tag android-vX.Y.Z)

    private lateinit var updateBox: LinearLayout
    private lateinit var updateText: TextView
    private lateinit var updateNow: Button
    private lateinit var updateCheck: CheckBox
    private var update: Updater.Release? = null
    private var updateBusy = false
    private var wantInstall = false

    private val updateTick = object : Runnable {
        override fun run() {
            checkUpdate()
            handler.postDelayed(this, 6 * 3600 * 1000L)
        }
    }

    private fun installedVersion(): String = packageManager.getPackageInfo(packageName, 0).versionName ?: ""

    private fun setupUpdates() {
        updateBox = findViewById(R.id.updateBox)
        updateText = findViewById(R.id.updateText)
        updateNow = findViewById(R.id.updateNow)
        updateCheck = findViewById(R.id.updateCheck)
        val notes = findViewById<Button>(R.id.updateNotes)
        Ui.styleButton(updateNow, Ui.GOAL, dp(10))
        Ui.styleButton(notes, Ui.NEUTRAL, dp(10))
        findViewById<TextView>(R.id.versionText).text = "Version " + installedVersion()
        val prefs = getSharedPreferences("hd", Context.MODE_PRIVATE)
        updateCheck.isChecked = prefs.getBoolean("update_check", true)
        updateCheck.setOnCheckedChangeListener { _, on ->
            prefs.edit().putBoolean("update_check", on).apply()
            if (on) checkUpdate() else showUpdate()
        }
        updateNow.setOnClickListener { installUpdate() }
        notes.setOnClickListener {
            val u = update ?: return@setOnClickListener
            try {
                startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(u.htmlUrl)))
            } catch (e: Exception) {
                Toast.makeText(this, "Kein Browser gefunden", Toast.LENGTH_SHORT).show()
            }
        }
        handler.postDelayed(updateTick, 5000)
    }

    /** Fragt GitHub im Hintergrund. Kein Netz oder Fehler: still weiter, nichts blockiert. */
    private fun checkUpdate() {
        if (!updateCheck.isChecked) return
        val installed = installedVersion()
        thread {
            val r = Updater.check(installed = installed)
            runOnUiThread {
                if (!isDestroyed) {
                    update = r
                    showUpdate()
                }
            }
        }
    }

    /** Hinweis nur zeigen, wenn ein Update da ist, die Suche an ist und gerade kein Play aufgenommen wird. */
    private fun showUpdate() {
        if (!::updateBox.isInitialized) return
        val u = update
        val show = u != null && updateCheck.isChecked && !clipBusy
        updateBox.visibility = if (show) View.VISIBLE else View.GONE
        if (u != null) updateText.text = "Highlight Desk Training ${u.version} ist verfügbar (installiert: ${installedVersion()})."
        updateNow.isEnabled = !updateBusy
    }

    private fun installUpdate() {
        val u = update ?: return
        wantInstall = false
        if (clipBusy) {
            Toast.makeText(this, "Erst den Play beenden", Toast.LENGTH_SHORT).show()
            return
        }
        if (updateBusy) return
        if (!packageManager.canRequestPackageInstalls()) {
            androidx.appcompat.app.AlertDialog.Builder(this)
                .setTitle("Installation erlauben")
                .setMessage(
                    "Damit die App sich selbst aktualisieren kann, braucht sie einmalig die Erlaubnis " +
                        "\"Apps aus dieser Quelle installieren\".\n\nIm nächsten Fenster den Schalter einschalten " +
                        "und dann zurück tippen. Das Update geht danach von allein weiter."
                )
                .setPositiveButton("Weiter") { _, _ ->
                    wantInstall = true
                    try {
                        startActivity(Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
                    } catch (e: Exception) {
                        wantInstall = false
                        setStatus("Einstellung nicht gefunden. Bitte in den Android Einstellungen bei dieser App \"Unbekannte Apps installieren\" erlauben.")
                    }
                }
                .setNegativeButton("Abbrechen", null)
                .show()
            return
        }
        updateBusy = true
        showUpdate()
        setStatus("Update ${u.version} wird geladen ...")
        val dir = File(cacheDir, "update")
        thread {
            try {
                dir.listFiles()?.forEach { it.delete() } // nur alte Update Downloads der App selbst
                val apk = Updater.download(u, dir)
                checkApk(apk)
                runOnUiThread {
                    updateBusy = false
                    showUpdate()
                    setStatus("Update ${u.version} geladen. Bitte im Android Fenster \"Installieren\" und danach \"Öffnen\" tippen.")
                    openInstaller(apk)
                }
            } catch (e: Exception) {
                runOnUiThread {
                    updateBusy = false
                    showUpdate()
                    setStatus("Update fehlgeschlagen: " + (e.message ?: e.javaClass.simpleName) + ". Die App läuft weiter wie bisher.")
                }
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun signers(p: android.content.pm.PackageInfo): Set<String> {
        val sigs = if (android.os.Build.VERSION.SDK_INT >= 28) p.signingInfo?.apkContentsSigners else p.signatures
        return sigs?.map { it.toCharsString() }?.toSet() ?: emptySet()
    }

    /** Prüft das geladene APK: richtige App, neuere Version, gleicher Schlüssel. */
    @Suppress("DEPRECATION")
    private fun checkApk(apk: File) {
        val flags = if (android.os.Build.VERSION.SDK_INT >= 28) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
        val neu = packageManager.getPackageArchiveInfo(apk.path, flags)
            ?: throw IllegalStateException("Die geladene Datei ist keine gültige App")
        val alt = packageManager.getPackageInfo(packageName, flags)
        if (neu.packageName != packageName) throw IllegalStateException("Die geladene App ist nicht Highlight Desk Training")
        if (androidx.core.content.pm.PackageInfoCompat.getLongVersionCode(neu) <= androidx.core.content.pm.PackageInfoCompat.getLongVersionCode(alt)) {
            throw IllegalStateException("Die geladene App ist nicht neuer als die installierte")
        }
        val sNeu = signers(neu)
        if (sNeu.isNotEmpty() && sNeu != signers(alt)) {
            throw IllegalStateException(
                "Das Update ist mit einem anderen Schlüssel signiert. Einmalig die App deinstallieren (Clips vorher sichern) " +
                    "und die APK aus dem Release von Hand installieren"
            )
        }
    }

    private fun openInstaller(apk: File) {
        try {
            val uri = androidx.core.content.FileProvider.getUriForFile(this, "$packageName.files", apk)
            val i = Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            startActivity(i)
        } catch (e: Exception) {
            setStatus("Installation konnte nicht gestartet werden: " + (e.message ?: e.javaClass.simpleName) + ". Die App läuft weiter wie bisher.")
        }
    }

    // ---------------------------------------------------------------- Kamera

    private fun startCamera() {
        val future = ProcessCameraProvider.getInstance(this)
        future.addListener({
            provider = future.get()
            val infos = provider?.availableCameraInfos ?: emptyList()
            cameraLabels = infos.mapIndexed { i, info -> cameraLabel(i, info) } + uvcLabel
            suppressSpinner = true
            cameraSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, cameraLabels)
            // Externe Kamera (Capture Card) bevorzugen, falls vorhanden
            val ext = cameraLabels.indexOfFirst { it.contains("Extern") }
            if (ext >= 0) {
                cameraSpinner.setSelection(ext)
            } else if (UvcCamera.findDevice(this) != null) {
                // Android meldet die Capture Card nicht als Kamera: direkt per USB (UVC)
                cameraSpinner.setSelection(cameraLabels.size - 1)
            }
            bindCamera()
        }, ContextCompat.getMainExecutor(this))
    }

    @androidx.annotation.OptIn(ExperimentalCamera2Interop::class)
    private fun cameraLabel(i: Int, info: CameraInfo): String {
        var kind = "Kamera"
        try {
            val id = Camera2CameraInfo.from(info).cameraId
            val mgr = getSystemService(Context.CAMERA_SERVICE) as CameraManager
            val facing = mgr.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING)
            kind = when (facing) {
                CameraCharacteristics.LENS_FACING_FRONT -> "Vorne"
                CameraCharacteristics.LENS_FACING_BACK -> "Hinten"
                CameraCharacteristics.LENS_FACING_EXTERNAL -> "Extern (USB)"
                else -> "Kamera"
            }
        } catch (e: Exception) {
            // Label bleibt allgemein
        }
        return "${i + 1}: $kind"
    }

    private fun bindCamera() {
        val p = provider ?: return
        val infos = p.availableCameraInfos
        val idx = cameraSpinner.selectedItemPosition.coerceIn(0, infos.size)
        if (idx == infos.size) {
            bindUvc(p)
            return
        }
        unbindUvc()
        val selector = infos[idx].cameraSelector
        val recorder = Recorder.Builder()
            .setAspectRatio(androidx.camera.core.AspectRatio.RATIO_16_9)
            .setQualitySelector(
                QualitySelector.from(Quality.FHD, FallbackStrategy.lowerQualityOrHigherThan(Quality.SD))
            )
            .build()
        videoCapture = VideoCapture.withOutput(recorder)
        val preview = Preview.Builder().setTargetAspectRatio(androidx.camera.core.AspectRatio.RATIO_16_9).build()
        preview.setSurfaceProvider(previewView.surfaceProvider)
        try {
            p.unbindAll()
            p.bindToLifecycle(this, selector, preview, videoCapture!!)
            setStatus("Kamera bereit: " + cameraLabels.getOrElse(idx) { "" })
        } catch (e: Exception) {
            setStatus("Kamera konnte nicht gestartet werden: " + (e.message ?: e.javaClass.simpleName))
        }
    }

    private fun bindUvc(p: ProcessCameraProvider) {
        p.unbindAll()
        videoCapture = null
        previewView.visibility = View.GONE
        uvcFrame.visibility = View.VISIBLE
        uvcActive = true
        uvc?.release()
        val u = UvcCamera(this, uvcSurface) { msg -> runOnUiThread { setStatus(msg) } }
        uvc = u
        uvcFrame.post { u.start() }
    }

    private fun unbindUvc() {
        if (uvcActive) {
            uvc?.release()
            uvc = null
            uvcActive = false
            uvcFrame.visibility = View.GONE
            previewView.visibility = View.VISIBLE
        }
    }

    // -------------------------------------------------------------- Plays

    private class Clip(val nr: Int, val side: String, val type: String, val play: String) {
        var result = "Ohne Ergebnis"
        var seconds = 0.0
        var fileName = ""
    }

    private var clip: Clip? = null
    private var clipNo = 0
    private var clipBusy = false
    private var sessionName = ""
    private var sessionDir: DocumentFile? = null
    private var playsUri: Uri? = null
    private val clips = mutableListOf<Clip>()
    private var playbook = listOf<String>()
    private lateinit var playEdit: AutoCompleteTextView

    private val offenseResultsRun = listOf("Touchdown", "Raumgewinn", "Verlust", "Fumble", "Ohne Ergebnis")
    private val offenseResultsPass = listOf("Touchdown", "Komplett", "Unvollständig", "Sack", "Interception", "Fumble", "Ohne Ergebnis")
    private val defenseResults = listOf("Stop", "Sack", "Interception", "Fumble", "Gegner Touchdown", "Fehler", "Ohne Ergebnis")
    private val generalResults = listOf("Erfolg", "Fehler", "Touchdown", "Ohne Ergebnis")

    private fun resultsFor(c: Clip): List<String> = when {
        c.side == "Offense" && c.type == "Run" -> offenseResultsRun
        c.side == "Offense" -> offenseResultsPass
        c.side == "Defense" -> defenseResults
        else -> generalResults
    }

    private fun newSession() {
        if (clipBusy) {
            Toast.makeText(this, "Erst den Clip beenden", Toast.LENGTH_SHORT).show()
            return
        }
        nameEdit.setText("Training " + SimpleDateFormat("yyyy-MM-dd HH-mm", Locale.GERMANY).format(Date()))
        sessionName = ""
        lastMarkerText.visibility = View.GONE
        setStatus("Neue Session. Der erste Play wird 001.")
    }

    /** Legt Ordner für die Session an und setzt den Zähler zurück, wenn der Sessionname neu ist. */
    private fun prepareSession(): String {
        val name = sanitize(nameEdit.text.toString().ifBlank { "Training" })
        if (name != sessionName) {
            sessionName = name
            sessionDir = null
            playsUri = null
            clips.clear()
            clipNo = 0
        }
        getSharedPreferences("hd", Context.MODE_PRIVATE).edit().putString("session", name).apply()
        val tree = treeUri?.let { DocumentFile.fromTreeUri(this, it) }
        if (sessionDir == null && tree != null && tree.canWrite()) {
            sessionDir = tree.findFile(name)?.takeIf { it.isDirectory } ?: tree.createDirectory(name)
        }
        return name
    }

    private fun internalDir(): File {
        val d = File(getExternalFilesDir("Training") ?: filesDir, sessionName)
        d.mkdirs()
        return d
    }

    private fun startPlay(side: String, type: String) {
        if (clipBusy) return
        val ready = if (uvcActive) uvc?.open == true else videoCapture != null
        if (!ready) {
            setStatus("Keine Kamera bereit")
            return
        }
        prepareSession()
        clipNo++
        val play = playEdit.text.toString().trim().replace(Regex("[\\\\/:*?\"<>|]"), "-")
        val c = Clip(clipNo, side, type, play)
        val base = String.format(Locale.US, "%03d %s %s", c.nr, side, type) + if (play.isEmpty()) "" else " $play"
        c.fileName = "$base.mp4"
        clip = c
        clipBusy = true
        renderTags()

        val dir = sessionDir
        val direct = directBox.isChecked && dir != null && dir.canWrite()
        if (uvcActive) {
            startUvcClip(c, direct)
            return
        }
        val vc = videoCapture ?: return
        val pending: androidx.camera.video.PendingRecording
        try {
            if (direct) {
                val doc = dir!!.createFile("video/mp4", c.fileName)
                val pfd = doc?.let { contentResolver.openFileDescriptor(it.uri, "w") }
                if (pfd == null) {
                    clipFailed("Datei auf der SSD konnte nicht angelegt werden")
                    return
                }
                videoPfd = pfd
                internalFile = null
                pending = vc.output.prepareRecording(this, FileDescriptorOutputOptions.Builder(pfd).build())
            } else {
                val f = File(internalDir(), c.fileName)
                internalFile = f
                videoPfd = null
                pending = vc.output.prepareRecording(this, FileOutputOptions.Builder(f).build())
            }
        } catch (e: Exception) {
            clipFailed("Start nicht möglich: " + (e.message ?: e.javaClass.simpleName))
            return
        }
        val withAudio = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        val rec = if (withAudio) pending.withAudioEnabled() else pending
        recording = rec.start(ContextCompat.getMainExecutor(this)) { event ->
            when (event) {
                is VideoRecordEvent.Start -> {
                    startElapsed = SystemClock.elapsedRealtime()
                    recordingActive = true
                    handler.post(ticker)
                    setRecordingUi(true)
                    setStatus("Play ${c.nr} läuft" + if (direct) " (direkt auf SSD)" else " (intern)")
                }
                is VideoRecordEvent.Finalize -> {
                    try {
                        videoPfd?.close()
                    } catch (e: Exception) {
                        // egal
                    }
                    videoPfd = null
                    clipDone(if (event.hasError()) "Fehler " + event.error else null)
                }
                else -> {}
            }
        }
    }

    private fun startUvcClip(c: Clip, direct: Boolean) {
        val u = uvc
        if (u == null) {
            clipFailed("USB-Kamera nicht bereit")
            return
        }
        // Die USB-Aufnahme geht immer zuerst in den internen Speicher
        val f = File(internalDir(), c.fileName)
        internalFile = f
        videoPfd = null
        u.startRecording(f, {
            runOnUiThread {
                startElapsed = SystemClock.elapsedRealtime()
                recordingActive = true
                handler.post(ticker)
                setRecordingUi(true)
                setStatus("Play ${c.nr} läuft (USB-Kamera)")
            }
        }, { err -> runOnUiThread { clipDone(err) } })
    }

    private fun clipFailed(msg: String) {
        clipNo = (clipNo - 1).coerceAtLeast(0)
        clip = null
        clipBusy = false
        recordingActive = false
        setRecordingUi(false)
        renderTags()
        setStatus(msg)
    }

    private fun endPlay(result: String) {
        val c = clip ?: return
        if (!recordingActive) {
            Toast.makeText(this, "Einen Moment, die Aufnahme startet noch", Toast.LENGTH_SHORT).show()
            return
        }
        c.result = result
        c.seconds = (SystemClock.elapsedRealtime() - startElapsed) / 1000.0
        if (uvcActive) {
            uvc?.stopRecording()
        } else {
            recording?.stop()
            recording = null
        }
        setStatus("Speichere Play ${c.nr} ...")
    }

    private fun clipDone(error: String?) {
        val c = clip
        recordingActive = false
        setRecordingUi(false)
        if (c != null) {
            clips.add(c)
            writePlays()
            val t = formatTime((c.seconds * 1000).toLong(), false)
            lastMarkerText.text = "${c.fileName.removeSuffix(".mp4")}  ${c.result}  $t"
            lastMarkerText.visibility = View.VISIBLE
            val f = internalFile
            if (f != null && error == null) copyToSession(f)
            setStatus(if (error != null) "Play ${c.nr} mit $error beendet. Datei prüfen." else "Play ${c.nr} gespeichert")
        }
        clip = null
        clipBusy = false
        renderTags()
    }

    /** Schreibt die Liste aller Plays der Session als Plays.csv. */
    private fun writePlays() {
        val sb = StringBuilder()
        sb.append("Nr;Seite;Typ;Play;Ergebnis;Datei;Dauer\n")
        for (c in clips) {
            sb.append(String.format(Locale.US, "%03d", c.nr)).append(';')
                .append(c.side).append(';').append(c.type).append(';')
                .append(c.play).append(';').append(c.result).append(';')
                .append(c.fileName).append(';')
                .append(String.format(Locale.US, "%.1f", c.seconds)).append('\n')
        }
        val bytes = sb.toString().toByteArray(Charsets.UTF_8)
        try {
            val dir = sessionDir
            if (dir != null && dir.canWrite()) {
                val doc = dir.findFile("Plays.csv") ?: dir.createFile("text/csv", "Plays.csv")
                if (doc != null) {
                    contentResolver.openOutputStream(doc.uri, "wt")?.use { it.write(bytes) }
                    return
                }
            }
            File(internalDir(), "Plays.csv").writeBytes(bytes)
        } catch (e: Exception) {
            setStatus("Plays.csv konnte nicht gespeichert werden: " + (e.message ?: ""))
        }
    }

    private fun setRecordingUi(active: Boolean) {
        folderButton.isEnabled = !active
        cameraSpinner.isEnabled = !active
        directBox.isEnabled = !active
        nameEdit.isEnabled = !active
        timerText.setTextColor(if (active) Color.parseColor("#FF4D4D") else Color.parseColor("#EEF4F0"))
        if (!active) timerText.text = "00:00:00"
    }

    /** Kopiert einen intern aufgenommenen Clip in den Session Ordner auf der SSD. */
    private fun copyToSession(file: File) {
        val dir = sessionDir
        if (dir == null || !dir.canWrite()) {
            setStatus("Clip liegt intern: " + file.absolutePath)
            return
        }
        thread {
            try {
                val doc = dir.createFile("video/mp4", file.name)
                    ?: throw IllegalStateException("Datei nicht angelegt")
                contentResolver.openOutputStream(doc.uri, "w")!!.use { out ->
                    file.inputStream().use { it.copyTo(out) }
                }
                runOnUiThread { setStatus("Auf SSD kopiert: " + file.name) }
            } catch (e: Exception) {
                runOnUiThread { setStatus("Kopieren fehlgeschlagen: " + (e.message ?: "") + ". Datei bleibt intern.") }
            }
        }
    }

    // ------------------------------------------------------------ Bedienfeld

    private fun loadPlaybook() {
        val list = mutableListOf<String>()
        try {
            val tree = treeUri?.let { DocumentFile.fromTreeUri(this, it) }
            val f = tree?.findFile("playbook.txt")
            if (f != null) {
                contentResolver.openInputStream(f.uri)?.bufferedReader(Charsets.UTF_8)?.readLines()?.forEach {
                    val t = it.trim().trimStart('﻿')
                    if (t.isNotEmpty()) list.add(t)
                }
            }
        } catch (e: Exception) {
            // ohne Playbook geht es trotzdem
        }
        playbook = list
        playEdit.setAdapter(ArrayAdapter(this, android.R.layout.simple_dropdown_item_1line, list))
    }

    private fun renderTags() {
        showUpdate()
        tagsLayout.removeAllViews()
        val c = clip
        if (c == null) {
            tagsLayout.addView(sectionHead("PLAY (aus dem Playbook oder frei, optional)"))
            tagsLayout.addView(playEdit)
            addStartSection("OFFENSE", "Offense", listOf("Run", "Pass"), Ui.HOME)
            addStartSection("DEFENSE", "Defense", listOf("Run", "Pass"), Ui.AWAY)
            addStartSection("ALLGEMEIN", "Allgemein", listOf("Special Teams"), "#4A5D52")
        } else {
            val title = TextView(this)
            title.text = String.format(Locale.US, "%03d  %s %s", c.nr, c.side, c.type) + if (c.play.isEmpty()) "" else "\n" + c.play
            title.setTextColor(Color.WHITE)
            title.textSize = 20f
            title.setTypeface(null, android.graphics.Typeface.BOLD)
            title.setPadding(0, dp(10), 0, dp(4))
            tagsLayout.addView(title)
            tagsLayout.addView(sectionHead("PLAY BEENDEN MIT ERGEBNIS"))
            var row: LinearLayout? = null
            resultsFor(c).forEachIndexed { i, label ->
                if (i % 2 == 0) {
                    row = LinearLayout(this)
                    row!!.orientation = LinearLayout.HORIZONTAL
                    tagsLayout.addView(row)
                }
                row!!.addView(bigButton(label, if (label == "Ohne Ergebnis") Ui.NEUTRAL else Ui.GOAL) { endPlay(label) })
            }
        }
    }

    private fun sectionHead(title: String): TextView {
        val head = TextView(this)
        head.text = title
        head.setTextColor(Color.parseColor(Ui.MUTED))
        head.textSize = 13f
        head.setTypeface(null, android.graphics.Typeface.BOLD)
        head.setPadding(0, 14, 0, 4)
        return head
    }

    private fun bigButton(label: String, color: String, onClick: () -> Unit): Button {
        val b = Button(this)
        b.text = label
        b.setTextColor(Color.WHITE)
        b.textSize = 16f
        Ui.styleButton(b, color, dp(10))
        val lp = LinearLayout.LayoutParams(0, dp(64), 1f)
        lp.setMargins(dp(2), dp(2), dp(2), dp(2))
        b.layoutParams = lp
        b.gravity = Gravity.CENTER
        b.setOnClickListener { onClick() }
        return b
    }

    private fun addStartSection(title: String, side: String, types: List<String>, color: String) {
        tagsLayout.addView(sectionHead(title))
        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        tagsLayout.addView(row)
        for (t in types) row.addView(bigButton(t, color) { startPlay(side, t) })
    }

    // ----------------------------------------------------------------- Hilfen

    private fun showFolder() {
        val u = treeUri
        if (u == null) {
            folderText.text = "Kein Ordner gewählt: Aufnahme intern"
        } else {
            val name = DocumentFile.fromTreeUri(this, u)?.name ?: u.toString()
            folderText.text = "Ordner: $name"
        }
    }

    private fun setStatus(s: String) {
        statusText.text = s
    }

    private fun sanitize(s: String): String {
        val cleaned = s.replace(Regex("[\\\\/:*?\"<>|]"), "-").trim()
        return if (cleaned.isEmpty()) "Training" else cleaned
    }

    private fun formatTime(ms: Long, withMillis: Boolean): String {
        val total = ms / 1000
        val h = total / 3600
        val m = (total % 3600) / 60
        val s = total % 60
        return if (withMillis) {
            String.format(Locale.US, "%02d:%02d:%02d.%03d", h, m, s, ms % 1000)
        } else {
            String.format(Locale.US, "%02d:%02d:%02d", h, m, s)
        }
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()
}
