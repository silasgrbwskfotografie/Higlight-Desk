package de.highlightdesk.training

import android.content.Context
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.view.SurfaceView
import com.herohan.uvcapp.CameraHelper
import com.herohan.uvcapp.ICameraHelper
import com.herohan.uvcapp.VideoCapture
import java.io.File

/** USB-Kamera (UVC) direkt ueber USB, ohne das Android Kamerasystem. Fuer Capture Cards. */
class UvcCamera(
    private val ctx: Context,
    private val surface: SurfaceView,
    private val say: (String) -> Unit
) {
    private var helper: ICameraHelper? = null
    private var selected = false
    var open = false
        private set

    companion object {
        /** Erstes angeschlossene USB-Geraet mit Video-Schnittstelle (Klasse 14), sonst null. */
        fun findDevice(ctx: Context): UsbDevice? {
            val um = ctx.getSystemService(Context.USB_SERVICE) as UsbManager
            return um.deviceList.values.firstOrNull { d ->
                (0 until d.interfaceCount).any { d.getInterface(it).interfaceClass == 14 }
            }
        }
    }

    fun start() {
        release()
        val h = CameraHelper()
        helper = h
        selected = false
        h.setStateCallback(object : ICameraHelper.StateCallback {
            override fun onAttach(device: UsbDevice?) {
                if (device != null && !selected) {
                    selected = true
                    h.selectDevice(device)
                }
            }

            override fun onDeviceOpen(device: UsbDevice?, isFirstOpen: Boolean) {
                h.openCamera()
            }

            override fun onCameraOpen(device: UsbDevice?) {
                h.startPreview()
                h.addSurface(surface.holder.surface, false)
                open = true
                say("USB-Kamera bereit")
            }

            override fun onCameraClose(device: UsbDevice?) {
                open = false
                try {
                    h.removeSurface(surface.holder.surface)
                } catch (e: Exception) {
                    // egal
                }
            }

            override fun onDeviceClose(device: UsbDevice?) {}
            override fun onDetach(device: UsbDevice?) {
                say("USB-Kamera getrennt")
            }

            override fun onCancel(device: UsbDevice?) {
                say("USB Zugriff wurde nicht erlaubt")
            }
        })
        val dev = findDevice(ctx)
        if (dev == null) {
            say("Keine USB-Kamera gefunden")
        } else if (!selected) {
            selected = true
            say("USB-Kamera wird verbunden, bitte Zugriff erlauben")
            h.selectDevice(dev)
        }
    }

    fun startRecording(file: File, started: () -> Unit, onDone: (String?) -> Unit) {
        val h = helper
        if (h == null || !open) {
            onDone("USB-Kamera nicht bereit")
            return
        }
        val options = VideoCapture.OutputFileOptions.Builder(file).build()
        h.startRecording(options, object : VideoCapture.OnVideoCaptureCallback {
            override fun onStart() {
                started()
            }

            override fun onVideoSaved(result: VideoCapture.OutputFileResults) {
                onDone(null)
            }

            override fun onError(videoCaptureError: Int, message: String, cause: Throwable?) {
                onDone("Fehler $videoCaptureError: $message")
            }
        })
    }

    fun stopRecording() {
        try {
            helper?.stopRecording()
        } catch (e: Exception) {
            // egal
        }
    }

    fun release() {
        open = false
        try {
            helper?.release()
        } catch (e: Exception) {
            // egal
        }
        helper = null
    }
}
