package br.med.crd.suportemobile

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiManager
import android.os.BatteryManager
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.StatFs
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.NetworkInterface
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

class MonitorService : Service() {

    companion object {
        const val PREFS_NAME = "suporte_crd_mobile_prefs"
        private const val CHANNEL_ID = "suporte_crd_monitor_channel"
        private const val NOTIF_ID = 4102
        private const val INTERVAL_MS = 5 * 60 * 1000L // 5 minutes
    }

    private val handler = Handler(Looper.getMainLooper())
    private var networkCallback: ConnectivityManager.NetworkCallback? = null
    private val immediateCheckinRunnable = Runnable { thread { sendCheckin() } }
    private val periodicTask = object : Runnable {
        override fun run() {
            thread { sendCheckin() }
            handler.postDelayed(this, INTERVAL_MS)
        }
    }

    override fun onCreate() {
        super.onCreate()
        createChannel()
        startForeground(NOTIF_ID, buildNotification("Monitorando presença na unidade (24h)"))
        registerNetworkCallback()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        handler.removeCallbacks(periodicTask)
        handler.post(periodicTask)
        return START_STICKY
    }

    override fun onDestroy() {
        unregisterNetworkCallback()
        handler.removeCallbacks(immediateCheckinRunnable)
        handler.removeCallbacks(periodicTask)
        super.onDestroy()
    }

    private fun registerNetworkCallback() {
        try {
            val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return
            val req = NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .build()
            val cb = object : ConnectivityManager.NetworkCallback() {
                override fun onAvailable(network: Network) {
                    handler.removeCallbacks(immediateCheckinRunnable)
                    handler.postDelayed(immediateCheckinRunnable, 3000L)
                }
            }
            cm.registerNetworkCallback(req, cb)
            networkCallback = cb
        } catch (_: Exception) {}
    }

    private fun unregisterNetworkCallback() {
        try {
            val cb = networkCallback ?: return
            val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            cm?.unregisterNetworkCallback(cb)
        } catch (_: Exception) {}
        networkCallback = null
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(
                CHANNEL_ID,
                "Suporte CRD — Monitoramento de Inventário",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm?.createNotificationChannel(ch)
        }
    }

    private fun buildNotification(text: String): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        return builder
            .setContentTitle("Suporte CRD Mobile")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.stat_sys_data_bluetooth)
            .setOngoing(true)
            .build()
    }

    private fun sendCheckin() {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val apiUrl = prefs.getString("api_url", "").orEmpty().trimEnd('/')
        val assetId = prefs.getInt("asset_id", 0)
        val token = prefs.getString("mobile_token", "").orEmpty()
        val deviceUid = prefs.getString("device_uid", "").orEmpty()
        if (apiUrl.isBlank() || assetId <= 0 || token.isBlank()) return

        try {
            val (batPct, charging) = readBattery()
            val (freeGb, totalGb) = readStorageGb()
            val (netType, ssid) = readNetworkAndWifi()
            val localIp = readLocalIpv4()
            val gps = readLastKnownGps()

            val payload = JSONObject().apply {
                put("asset_id", assetId)
                put("mobile_token", token)
                put("device_uid", deviceUid)
                put("manufacturer", Build.MANUFACTURER)
                put("model_name", Build.MODEL)
                put("operating_system", "Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})")
                put("agent_kind", "mobile_android_apk")
                put("app_version", "1.0.0")
                put("battery_percent", batPct)
                put("is_charging", charging)
                put("storage_free_gb", freeGb)
                put("storage_total_gb", totalGb)
                put("network_type", netType)
                put("wifi_ssid", ssid)
                put("local_ip", localIp)
                if (gps != null) {
                    put("gps_lat", gps.first)
                    put("gps_lng", gps.second)
                }
            }

            val conn = (URL("$apiUrl/agents/mobile-agent/checkin/").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 12000
                readTimeout = 12000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("X-Mobile-Token", token)
                setRequestProperty("X-Mobile-Asset-Id", assetId.toString())
            }
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(payload.toString()) }
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)
                ?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()

            if (code in 200..299) {
                val resp = JSONObject(body)
                val presence = resp.optJSONObject("presence")
                val label = presence?.optString("presence_label", "Na Unidade").orEmpty()
                val ts = SimpleDateFormat("dd/MM HH:mm", Locale.getDefault()).format(Date())
                prefs.edit()
                    .putString("last_checkin_at", ts)
                    .putString("last_presence_label", label)
                    .apply()
                val nm = getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
                nm?.notify(NOTIF_ID, buildNotification("$label • Bat $batPct% • $ts"))
            }
        } catch (_: Exception) {
            // Silently retry in 5 minutes when back in unit Wi-Fi / network
        }
    }

    private fun readBattery(): Pair<Int, Boolean> {
        val intent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = intent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = intent?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
        val status = intent?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
        val pct = if (level >= 0 && scale > 0) (level * 100) / scale else 0
        val charging = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL
        return Pair(pct, charging)
    }

    private fun readStorageGb(): Pair<Double, Double> {
        return try {
            val stat = StatFs(Environment.getDataDirectory().path)
            val free = stat.availableBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)
            val total = stat.totalBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)
            Pair(Math.round(free * 10.0) / 10.0, Math.round(total * 10.0) / 10.0)
        } catch (_: Exception) {
            Pair(0.0, 0.0)
        }
    }

    private fun readNetworkAndWifi(): Pair<String, String> {
        var netType = "unknown"
        var ssid = ""
        try {
            val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            val caps = cm?.getNetworkCapabilities(cm.activeNetwork)
            if (caps != null) {
                netType = when {
                    caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
                    caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "cellular"
                    else -> "other"
                }
            }
            if (netType == "wifi") {
                val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
                @Suppress("DEPRECATION")
                val rawSsid = wm?.connectionInfo?.ssid.orEmpty().trim('"')
                if (rawSsid.isNotBlank() && rawSsid != "<unknown ssid>") {
                    ssid = rawSsid
                }
            }
        } catch (_: Exception) {}
        return Pair(netType, ssid)
    }

    private fun readLocalIpv4(): String {
        try {
            val ifaces = NetworkInterface.getNetworkInterfaces()
            while (ifaces.hasMoreElements()) {
                val iface = ifaces.nextElement()
                if (!iface.isUp || iface.isLoopback) continue
                val addrs = iface.inetAddresses
                while (addrs.hasMoreElements()) {
                    val addr = addrs.nextElement()
                    if (addr is Inet4Address && !addr.isLoopbackAddress) {
                        val host = addr.hostAddress.orEmpty()
                        if (host.isNotBlank()) return host
                    }
                }
            }
        } catch (_: Exception) {}
        return ""
    }

    private fun readLastKnownGps(): Pair<Double, Double>? {
        return try {
            val lm = getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return null
            val fused = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                lm.getLastKnownLocation(LocationManager.FUSED_PROVIDER)
            } else {
                null
            }
            val loc = fused
                ?: lm.getLastKnownLocation(LocationManager.GPS_PROVIDER)
                ?: lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            if (loc != null) Pair(loc.latitude, loc.longitude) else null
        } catch (_: SecurityException) {
            null
        } catch (_: Exception) {
            null
        }
    }
}
