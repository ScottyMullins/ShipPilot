package com.example.inspectiondemo

import android.app.Application
import com.example.inspectiondemo.data.DeviceReceipts
import java.net.HttpURLConnection
import java.net.URL
import org.chromium.net.CronetEngine

class ShipPilotApp : Application() {
    override fun onCreate() {
        super.onCreate()
        app = this
    }

    companion object {
        private lateinit var app: ShipPilotApp
        internal fun receipts() = DeviceReceipts(app)
        private val engine by lazy {
            CronetEngine.Builder(app)
                .enableHttpCache(CronetEngine.Builder.HTTP_CACHE_DISABLED, 0L)
                .enableQuic(false)
                .build()
        }

        internal fun connect(url: URL): HttpURLConnection {
            require(url.protocol == "https" && url.userInfo == null &&
                url.toExternalForm().startsWith(BuildConfig.API_ORIGIN + "/"))
            return engine.openConnection(url) as HttpURLConnection
        }
    }
}
