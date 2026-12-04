package de.highlightdesk.training

import android.app.Application
import android.content.Intent
import android.os.Process
import java.io.PrintWriter
import java.io.StringWriter

/** Faengt Abstuerze ab und zeigt die Fehlermeldung auf dem Bildschirm. */
class App : Application() {
    override fun onCreate() {
        super.onCreate()
        val old = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { t, e ->
            try {
                val sw = StringWriter()
                e.printStackTrace(PrintWriter(sw))
                val i = Intent(this, CrashActivity::class.java)
                i.putExtra("trace", sw.toString())
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                startActivity(i)
                Thread.sleep(500)
                Process.killProcess(Process.myPid())
            } catch (x: Throwable) {
                old?.uncaughtException(t, e)
            }
        }
    }
}
