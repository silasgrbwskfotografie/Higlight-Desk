package de.highlightdesk.training

import com.sun.net.httpserver.HttpServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.io.File
import java.net.InetSocketAddress
import java.nio.file.Files

/** Prüft Updater gegen ein nachgebautes GitHub (lokaler HTTP Server mit /releases und Anhängen). */
class UpdaterTest {
    private lateinit var server: HttpServer
    private lateinit var base: String
    private lateinit var dir: File
    private val files = mutableMapOf<String, ByteArray>()
    private var releasesJson = "[]"

    // Echte APKs sind ZIPs und beginnen mit "PK"
    private val goodApk = "PK".toByteArray() + ByteArray(5000) { 7 }

    @Before
    fun start() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { ex ->
            val p = ex.requestURI.path
            val body = if (p == "/releases") releasesJson.toByteArray() else files[p]
            if (body == null) ex.sendResponseHeaders(404, -1) else {
                ex.sendResponseHeaders(200, body.size.toLong())
                ex.responseBody.use { it.write(body) }
            }
            ex.close()
        }
        server.start()
        base = "http://127.0.0.1:${server.address.port}"
        dir = Files.createTempDirectory("upd").toFile()
    }

    @After
    fun stop() {
        server.stop(0)
        dir.deleteRecursively()
    }

    private fun rel(tag: String, asset: String, size: Int, draft: Boolean = false, pre: Boolean = false) =
        """{"tag_name":"$tag","draft":$draft,"prerelease":$pre,"html_url":"https://github.com/x/releases/tag/$tag",
           "assets":[{"name":"$asset","size":$size,"browser_download_url":"$base/dl/$asset"}]}"""

    @Test
    fun versionenAlsZahlen() {
        assertTrue(Updater.isNewer("0.10.0", "0.9.0"))
        assertTrue(Updater.isNewer("0.6.0", "0.5.1"))
        assertTrue(Updater.isNewer("1.0", "0.99.99"))
        assertFalse(Updater.isNewer("0.6.0", "0.6.0"))
        assertFalse(Updater.isNewer("0.5.9", "0.6.0"))
        assertFalse(Updater.isNewer("kaputt", "0.6.0"))
    }

    @Test
    fun nimmtNeuestesEigenesRelease() {
        releasesJson = "[" + listOf(
            rel("desk-v9.0.0", "Highlight-Desk-Setup-9.0.0.exe", 10),
            rel("cam-v9.0.0", "x.exe", 10),
            rel("android-v0.9.0", Updater.apkName("0.9.0"), 10),
            rel("android-v0.10.0", Updater.apkName("0.10.0"), 10),
            rel("android-v0.11.0", Updater.apkName("0.11.0"), 10, draft = true),
            rel("android-v0.12.0", Updater.apkName("0.12.0"), 10, pre = true),
            rel("android-v0.13.0", "falscher-name.apk", 10),
        ).joinToString(",") + "]"
        val r = Updater.check("$base/releases", "0.6.0")
        assertEquals("0.10.0", r?.version)
        assertEquals("https://github.com/x/releases/tag/android-v0.10.0", r?.htmlUrl)
        assertNull(Updater.check("$base/releases", "0.10.0"))
    }

    @Test
    fun keinNetzOderFehlerGibtNull() {
        assertNull(Updater.check("$base/gibtsnicht", "0.6.0"))
        releasesJson = "kein json"
        assertNull(Updater.check("$base/releases", "0.6.0"))
        assertNull(Updater.check("http://127.0.0.1:1/releases", "0.6.0")) // niemand antwortet
    }

    @Test
    fun downloadKlappt() {
        files["/dl/" + Updater.apkName("0.7.0")] = goodApk
        releasesJson = "[" + rel("android-v0.7.0", Updater.apkName("0.7.0"), goodApk.size) + "]"
        val r = Updater.check("$base/releases", "0.6.0")!!
        val f = Updater.download(r, dir)
        assertEquals(Updater.apkName("0.7.0"), f.name)
        assertTrue(f.readBytes().contentEquals(goodApk))
    }

    private fun expectFail(r: Updater.Release) {
        try {
            Updater.download(r, dir)
            fail("Download hätte scheitern müssen")
        } catch (e: IllegalStateException) {
            assertTrue(e.message!!.isNotBlank())
        }
        assertTrue("keine Reste im Ordner", dir.listFiles()!!.isEmpty())
    }

    @Test
    fun kaputterInhaltWirdAbgelehnt() {
        val name = Updater.apkName("0.7.0")
        files["/dl/$name"] = ByteArray(5000) { 1 } // kein ZIP
        expectFail(Updater.Release("0.7.0", "", name, "$base/dl/$name", 5000))
    }

    @Test
    fun falscheGroesseWirdAbgelehnt() {
        val name = Updater.apkName("0.7.0")
        files["/dl/$name"] = goodApk
        expectFail(Updater.Release("0.7.0", "", name, "$base/dl/$name", goodApk.size + 10L))
        expectFail(Updater.Release("0.7.0", "", name, "$base/dl/$name", goodApk.size - 10L))
    }

    @Test
    fun fehlenderAnhangWirdAbgelehnt() {
        val name = Updater.apkName("0.7.0")
        expectFail(Updater.Release("0.7.0", "", name, "$base/dl/$name", 100))
    }
}
