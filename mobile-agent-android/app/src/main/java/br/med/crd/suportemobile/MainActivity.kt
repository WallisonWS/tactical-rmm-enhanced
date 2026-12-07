package br.med.crd.suportemobile

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

class MainActivity : Activity() {

    private lateinit var statusView: TextView
    private lateinit var linkInput: EditText
    private lateinit var nameInput: EditText
    private lateinit var pairBtn: Button
    private lateinit var syncBtn: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val scroll = ScrollView(this).apply {
            setBackgroundColor(Color.parseColor("#14221F"))
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 72, 48, 72)
        }
        scroll.addView(root)

        val title = TextView(this).apply {
            text = "Suporte CRD Mobile"
            textSize = 24f
            setTextColor(Color.WHITE)
        }
        val subtitle = TextView(this).apply {
            text = "Agente 24h de Inventário & Presença na Unidade"
            textSize = 13f
            setTextColor(Color.parseColor("#99DDC8"))
            setPadding(0, 8, 0, 32)
        }
        statusView = TextView(this).apply {
            textSize = 14f
            setTextColor(Color.parseColor("#E2F1EC"))
            setBackgroundColor(Color.parseColor("#1E332F"))
            setPadding(32, 28, 32, 28)
        }

        val hintLabel = TextView(this).apply {
            text = "\nCole o Link de Vínculo (gerado no painel Inventário → Vincular Celular QR):"
            textSize = 13f
            setTextColor(Color.parseColor("#99DDC8"))
            setPadding(0, 24, 0, 8)
        }
        linkInput = EditText(this).apply {
            hint = "https://rmm.../mobile-agent?enroll=...&api=https://api..."
            setTextColor(Color.WHITE)
            setHintTextColor(Color.parseColor("#7A9690"))
            setBackgroundColor(Color.parseColor("#1B2D29"))
            setPadding(24, 24, 24, 24)
        }
        nameInput = EditText(this).apply {
            hint = "Nome opcional (ex: Celular Recepção 01)"
            setTextColor(Color.WHITE)
            setHintTextColor(Color.parseColor("#7A9690"))
            setBackgroundColor(Color.parseColor("#1B2D29"))
            setPadding(24, 24, 24, 24)
        }

        pairBtn = Button(this).apply {
            text = "VINCULAR CELULAR & ATIVAR 24H"
            setBackgroundColor(Color.parseColor("#659B5E"))
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setOnClickListener { enrollFromInput() }
        }
        syncBtn = Button(this).apply {
            text = "ENVIAR CHECK-IN AGORA"
            setBackgroundColor(Color.parseColor("#283F3B"))
            setTextColor(Color.parseColor("#99DDC8"))
            gravity = Gravity.CENTER
            setOnClickListener {
                startMonitorService()
                statusView.text = "Check-in solicitado ao serviço 24h!\n\n${buildSummaryText()}"
            }
        }

        val spacer = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply { setMargins(0, 18, 0, 0) }

        root.addView(title)
        root.addView(subtitle)
        root.addView(statusView)
        root.addView(hintLabel)
        root.addView(linkInput, spacer)
        root.addView(nameInput, spacer)
        root.addView(pairBtn, spacer)
        root.addView(syncBtn, spacer)
        setContentView(scroll)

        requestNeededPermissions()
        refreshStatusUi()

        val prefs = getSharedPreferences(MonitorService.PREFS_NAME, Context.MODE_PRIVATE)
        if (prefs.getInt("asset_id", 0) > 0 && prefs.getString("mobile_token", "").orEmpty().isNotEmpty()) {
            startMonitorService()
        }
    }

    private fun requestNeededPermissions() {
        val perms = mutableListOf(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            perms.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        val missing = perms.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (missing.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, missing.toTypedArray(), 101)
        }
    }

    private fun refreshStatusUi() {
        statusView.text = buildSummaryText()
    }

    private fun buildSummaryText(): String {
        val prefs = getSharedPreferences(MonitorService.PREFS_NAME, Context.MODE_PRIVATE)
        val assetId = prefs.getInt("asset_id", 0)
        if (assetId <= 0) {
            return "Status: Aguardando vínculo\nAparelho: ${Build.MANUFACTURER} ${Build.MODEL}\nAndroid: ${Build.VERSION.RELEASE}"
        }
        val devName = prefs.getString("device_name", Build.MODEL).orEmpty()
        val site = prefs.getString("site_label", "").orEmpty()
        val pat = prefs.getString("patrimonio", "-").orEmpty().ifBlank { "-" }
        val lastOk = prefs.getString("last_checkin_at", "Aguardando...").orEmpty()
        val lastState = prefs.getString("last_presence_label", "Monitorando 24h").orEmpty()
        return "Status: $lastState\nAparelho: $devName\nUnidade: $site\nPatrimônio: $pat\nÚltimo check-in: $lastOk"
    }

    private fun enrollFromInput() {
        val raw = linkInput.text.toString().trim()
        if (raw.isBlank()) {
            statusView.text = "Cole o link gerado no painel Suporte CRD antes de vincular."
            return
        }
        val uri = try { Uri.parse(raw) } catch (_: Exception) { null }
        val enrollToken = uri?.getQueryParameter("enroll")?.trim().orEmpty()
        val apiBase = uri?.getQueryParameter("api")?.trim()?.trimEnd('/').orEmpty()
        if (enrollToken.isBlank() || apiBase.isBlank()) {
            statusView.text = "Link inválido. Copie o link completo do modal 'Vincular Celular (QR)'."
            return
        }

        pairBtn.isEnabled = false
        statusView.text = "Vinculando aparelho em $apiBase ..."

        val androidId = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID)
            ?.takeIf { it.isNotBlank() } ?: "AND-${Build.BOARD}-${Build.MODEL.hashCode()}"
        val customLabel = nameInput.text.toString().trim()

        thread {
            try {
                val payload = JSONObject().apply {
                    put("enroll_token", enrollToken)
                    put("device_uid", androidId)
                    put("device_label", customLabel)
                    put("manufacturer", Build.MANUFACTURER)
                    put("model_name", Build.MODEL)
                    put("operating_system", "Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})")
                    put("agent_kind", "mobile_android_apk")
                    put("app_version", "1.0.0")
                }
                val conn = (URL("$apiBase/agents/mobile-agent/register/").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 15000
                    readTimeout = 15000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                }
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(payload.toString()) }
                val code = conn.responseCode
                val body = (if (code in 200..299) conn.inputStream else conn.errorStream)
                    ?.bufferedReader()?.readText().orEmpty()
                conn.disconnect()

                if (code in 200..299) {
                    val resp = JSONObject(body)
                    val prefs = getSharedPreferences(MonitorService.PREFS_NAME, Context.MODE_PRIVATE)
                    prefs.edit()
                        .putString("api_url", apiBase)
                        .putInt("asset_id", resp.optInt("asset_id", 0))
                        .putString("mobile_token", resp.optString("mobile_token", ""))
                        .putString("device_uid", resp.optString("device_uid", androidId))
                        .putString("device_name", resp.optString("device_name", Build.MODEL))
                        .putString("site_label", resp.optString("site_label", ""))
                        .putString("patrimonio", resp.optString("patrimonio", ""))
                        .apply()
                    runOnUiThread {
                        pairBtn.isEnabled = true
                        startMonitorService()
                        refreshStatusUi()
                    }
                } else {
                    runOnUiThread {
                        pairBtn.isEnabled = true
                        statusView.text = "Erro HTTP $code ao vincular:\n$body"
                    }
                }
            } catch (ex: Exception) {
                runOnUiThread {
                    pairBtn.isEnabled = true
                    statusView.text = "Falha de conexão (verifique se está no Wi-Fi da unidade):\n${ex.message}"
                }
            }
        }
    }

    private fun startMonitorService() {
        val intent = Intent(this, MonitorService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(intent)
        } else {
            startService(intent)
        }
    }
}
