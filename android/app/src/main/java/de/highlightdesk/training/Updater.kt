package de.highlightdesk.training

import org.json.JSONArray
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * Updates über GitHub Releases mit Tag android-vX.Y.Z (gleiches Muster wie Highlight Desk 2.54.0).
 * Ohne Android Abhängigkeiten, damit die Unit-Tests es gegen ein nachgebautes GitHub prüfen können.
 */
object Updater {
    const val API = "https://api.github.com/repos/silasgrbwskfotografie/Higlight-Desk/releases?per_page=100"
    const val PREFIX = "android-v"
    const val MAX_BYTES = 300L * 1024 * 1024

    data class Release(val version: String, val htmlUrl: String, val apkName: String, val apkUrl: String, val apkSize: Long)

    /** Name des APK Anhangs, den der Release Workflow anhängt. */
    fun apkName(version: String) = "Highlight-Desk-Training-$version.apk"

    /** "0.10.0" -> [0, 10, 0]; null, wenn es keine Version ist. */
    fun parseVersion(v: String): List<Int>? {
        val parts = v.trim().removePrefix("v").split(".").map { it.toIntOrNull() }
        return if (parts.any { it == null }) null else parts.filterNotNull()
    }

    /** Vergleicht als Zahlen: 0.10.0 ist neuer als 0.9.0. */
    fun isNewer(candidate: String, installed: String): Boolean {
        val a = parseVersion(candidate) ?: return false
        val b = parseVersion(installed) ?: return true
        for (i in 0 until maxOf(a.size, b.size)) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    /** Neuestes fertiges Release mit eigenem Präfix und passendem APK Anhang, sonst null. */
    fun newest(json: String, prefix: String = PREFIX): Release? {
        val arr = JSONArray(json)
        var best: Release? = null
        for (i in 0 until arr.length()) {
            val r = arr.optJSONObject(i) ?: continue
            val tag = r.optString("tag_name")
            if (!tag.startsWith(prefix) || r.optBoolean("draft") || r.optBoolean("prerelease")) continue
            val ver = tag.removePrefix(prefix)
            if (parseVersion(ver) == null) continue
            val assets = r.optJSONArray("assets") ?: continue
            for (j in 0 until assets.length()) {
                val a = assets.optJSONObject(j) ?: continue
                val size = a.optLong("size")
                if (a.optString("name") != apkName(ver) || size <= 0 || size > MAX_BYTES) continue
                if (best == null || isNewer(ver, best.version)) {
                    best = Release(ver, r.optString("html_url"), a.optString("name"), a.optString("browser_download_url"), size)
                }
            }
        }
        return best
    }

    private fun open(url: String): HttpURLConnection {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 10_000
        c.readTimeout = 30_000
        c.setRequestProperty("User-Agent", "HighlightDeskTraining")
        c.setRequestProperty("Accept", "application/vnd.github+json")
        if (c.responseCode !in 200..299) {
            c.disconnect()
            throw IllegalStateException("Server antwortet mit ${c.responseCode}")
        }
        return c
    }

    /** Fragt die Releases ab. Fehler (kein Netz usw.) ergeben null, nie eine Ausnahme. */
    fun check(api: String = API, installed: String): Release? = try {
        val c = open(api)
        val json = c.inputStream.use { it.readBytes().toString(Charsets.UTF_8) }
        c.disconnect()
        newest(json)?.takeIf { isNewer(it.version, installed) }
    } catch (e: Exception) {
        null
    }

    /**
     * Lädt das APK nach dir. Prüft Größe und dass es ein ZIP (APK) ist. Bei Fehler bleibt keine halbe Datei liegen
     * und es fliegt eine Ausnahme mit deutscher Meldung.
     */
    fun download(r: Release, dir: File): File {
        dir.mkdirs()
        val part = File(dir, r.apkName + ".part")
        val out = File(dir, r.apkName)
        try {
            val c = open(r.apkUrl)
            c.inputStream.use { inp ->
                part.outputStream().use { o ->
                    val buf = ByteArray(64 * 1024)
                    var total = 0L
                    while (true) {
                        val n = inp.read(buf)
                        if (n < 0) break
                        total += n
                        if (total > r.apkSize) throw IllegalStateException("Die Datei ist größer als angekündigt")
                        o.write(buf, 0, n)
                    }
                }
            }
            c.disconnect()
            if (part.length() != r.apkSize) throw IllegalStateException("Download unvollständig (${part.length()} von ${r.apkSize} Bytes)")
            val head = part.inputStream().use { val b = ByteArray(2); it.read(b); b }
            if (head[0] != 'P'.code.toByte() || head[1] != 'K'.code.toByte()) throw IllegalStateException("Die Datei ist keine App (APK)")
            out.delete()
            if (!part.renameTo(out)) throw IllegalStateException("Datei konnte nicht gespeichert werden")
            return out
        } catch (e: Exception) {
            part.delete()
            throw if (e is IllegalStateException) e else IllegalStateException("Download fehlgeschlagen: " + (e.message ?: e.javaClass.simpleName))
        }
    }
}
