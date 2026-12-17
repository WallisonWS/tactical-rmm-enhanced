<template>
  <div class="mobile-agent-root column flex-center q-pa-md">
    <q-card class="mobile-card shadow-8">
      <!-- Brand Header -->
      <div class="mobile-header row items-center justify-between q-pa-md">
        <div class="row items-center no-wrap" style="gap: 10px">
          <div class="mobile-logo row flex-center">
            <q-icon name="smartphone" size="24px" style="color: #99DDC8" />
          </div>
          <div>
            <div class="text-subtitle1 text-weight-bold text-white" style="line-height: 1.15">
              Suporte CRD Mobile
            </div>
            <div class="text-caption" style="color: #99DDC8">
              Agente de Inventário &amp; Presença na Unidade
            </div>
          </div>
        </div>
        <q-badge
          :color="presenceColor"
          text-color="white"
          class="q-px-sm q-py-xs text-weight-bold"
          style="border-radius: 14px"
        >
          {{ presenceBadgeText }}
        </q-badge>
      </div>
      <div class="mobile-accent-bar" />

      <q-card-section class="q-pa-md q-gutter-y-md">
        <!-- Enrollment Progress / Error -->
        <q-banner v-if="errorMsg" rounded dense class="bg-negative text-white">
          <template v-slot:avatar><q-icon name="error" /></template>
          {{ errorMsg }}
        </q-banner>

        <q-banner v-if="statusBanner" rounded dense class="bg-positive text-white">
          <template v-slot:avatar><q-icon name="check_circle" /></template>
          {{ statusBanner }}
        </q-banner>

        <!-- Paired Device Summary -->
        <div v-if="paired" class="paired-box q-pa-md">
          <div class="row items-center justify-between q-mb-xs">
            <span class="text-overline text-teal-3">DISPOSITIVO VINCULADO</span>
            <q-badge v-if="deviceInfo.patrimonio" color="teal-8" text-color="white">
              {{ deviceInfo.patrimonio }}
            </q-badge>
          </div>
          <div class="text-h6 text-weight-bold text-white">{{ deviceInfo.device_name }}</div>
          <div class="text-caption text-grey-4 q-mt-xs">
            Unidade: <b class="text-white">{{ deviceInfo.site_label }}</b>
            <span v-if="deviceInfo.sector_location"> &bull; Setor: <b class="text-white">{{ deviceInfo.sector_location }}</b></span>
          </div>
          <div class="text-caption text-grey-4" v-if="deviceInfo.responsible">
            Responsável: <b class="text-white">{{ deviceInfo.responsible }}</b>
          </div>

          <q-separator dark class="q-my-sm" />

          <div class="row q-col-gutter-sm text-caption">
            <div class="col-6">
              <div class="text-grey-5">Bateria</div>
              <div class="text-weight-bold text-white">
                {{ telemetry.battery_percent !== null ? `${telemetry.battery_percent}%${telemetry.is_charging ? " ⚡" : ""}` : "Indisponível (iOS)" }}
              </div>
            </div>
            <div class="col-6">
              <div class="text-grey-5">Rede</div>
              <div class="text-weight-bold text-white">
                {{ telemetry.network_type ? telemetry.network_type.toUpperCase() : "Wi-Fi Unidade" }}
              </div>
            </div>
            <div class="col-6">
              <div class="text-grey-5">GPS</div>
              <div class="text-weight-bold text-white">
                {{ telemetry.gps_lat !== null ? `${telemetry.gps_lat}, ${telemetry.gps_lng}` : "Não ativado" }}
              </div>
            </div>
            <div class="col-6">
              <div class="text-grey-5">Último Check-in</div>
              <div class="text-weight-bold text-teal-3">
                {{ lastCheckinText || "Agora" }}
              </div>
            </div>
          </div>

          <div class="row q-gutter-sm q-mt-md">
            <q-btn
              unelevated
              no-caps
              color="positive"
              icon="sync"
              label="Enviar Posição Agora"
              class="col"
              :loading="busy"
              @click="sendCheckinNow(true)"
            />
            <q-btn
              outline
              no-caps
              color="teal-3"
              icon="my_location"
              label="GPS"
              :loading="gpsLoading"
              @click="captureGpsAndSend"
            />
          </div>
        </div>

        <!-- Not Paired Yet -->
        <div v-else class="paired-box q-pa-md">
          <div class="text-subtitle2 text-weight-bold text-white q-mb-xs">
            Vincular este Celular ao Inventário
          </div>
          <div class="text-caption text-grey-4 q-mb-md">
            {{ enrollToken ? "QR Code detectado! Clique abaixo para confirmar o vínculo deste aparelho na unidade." : "Abra a câmera do celular e escaneie o QR Code gerado no painel Suporte CRD (Inventário → Vincular Celular)." }}
          </div>

          <q-input
            v-model="customDeviceName"
            dark
            outlined
            dense
            label="Identificação / Nome do Aparelho (opcional)"
            placeholder="Ex: Celular Recepção 01 - Samsung A15"
            class="q-mb-sm"
          />
          <q-input
            v-if="!enrollToken"
            v-model="manualToken"
            dark
            outlined
            dense
            label="Ou cole o Token de Vínculo"
            class="q-mb-sm"
          />

          <q-btn
            unelevated
            no-caps
            color="positive"
            icon="qr_code_scanner"
            label="Vincular Celular Agora"
            class="full-width"
            :loading="busy"
            :disable="!enrollToken && !manualToken.trim()"
            @click="performEnroll"
          />
        </div>

        <!-- Android Native Background APK Download Hint -->
        <div v-if="isAndroid" class="tip-box q-pa-sm">
          <div class="text-caption text-weight-bold" style="color: #99DDC8">
            Android: Monitoramento 24h em Segundo Plano (Automático)
          </div>
          <div class="text-caption text-grey-3 q-mt-xs" style="line-height: 1.4">
            Para rastreamento 100% automático mesmo com a tela bloqueada (inicia sozinho ao ligar o celular), instale o aplicativo nativo <b>SuporteCRD-Mobile.apk</b> se disponível no servidor, ou fixe esta página na Tela Inicial.
          </div>
          <q-btn
            v-if="apkAvailable"
            unelevated
            dense
            no-caps
            color="teal-7"
            icon="android"
            label="Baixar App Android 24h (.apk)"
            class="q-mt-sm full-width"
            :href="apkUrl"
          />
        </div>

        <!-- iOS / General Tip -->
        <div v-else class="tip-box q-pa-sm">
          <div class="text-caption text-weight-bold" style="color: #99DDC8">
            iPhone / iPad — Presença Automática pelo Wi-Fi da Unidade
          </div>
          <div class="text-caption text-grey-3 q-mt-xs" style="line-height: 1.4">
            No iPhone, desative <b>"Endereço Wi-Fi Privado"</b> nas configurações do Wi-Fi da clínica e toque em <b>Compartilhar → Adicionar à Tela de Início</b>. O servidor passa a detectar automaticamente quando o aparelho entra ou sai da unidade!
          </div>
        </div>

        <div v-if="paired" class="text-center">
          <q-btn
            flat
            dense
            size="xs"
            color="grey-5"
            no-caps
            label="Desvincular este navegador"
            @click="clearLocalPairing"
          />
        </div>
      </q-card-section>
    </q-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import axios from "axios";

const route = useRoute();
const STORAGE_KEY = "suporte_crd_mobile_agent_v1";

interface SavedMobileState {
  api_url: string;
  asset_id: number;
  mobile_token: string;
  device_uid: string;
  device_name: string;
  patrimonio: string;
  site_label: string;
  sector_location: string;
  responsible: string;
}

const enrollToken = ref(String(route.query.enroll || "").trim());
const manualToken = ref("");
const customDeviceName = ref("");
const busy = ref(false);
const gpsLoading = ref(false);
const errorMsg = ref("");
const statusBanner = ref("");
const lastCheckinText = ref("");
const presenceState = ref<"na_unidade" | "fora_unidade" | "aguardando_vinculo">("aguardando_vinculo");
const apkAvailable = ref(false);
const apkUrl = ref(`${window.location.origin}/agents/SuporteCRD-Mobile.apk`);

const paired = ref(false);
const deviceInfo = ref<SavedMobileState>({
  api_url: "",
  asset_id: 0,
  mobile_token: "",
  device_uid: "",
  device_name: "",
  patrimonio: "",
  site_label: "",
  sector_location: "",
  responsible: "",
});

const telemetry = ref<{
  battery_percent: number | null;
  is_charging: boolean;
  network_type: string;
  gps_lat: number | null;
  gps_lng: number | null;
}>({
  battery_percent: null,
  is_charging: false,
  network_type: "",
  gps_lat: null,
  gps_lng: null,
});

let heartbeatTimer: number | null = null;

const isAndroid = computed(() => /android/i.test(navigator.userAgent || ""));

const presenceColor = computed(() => {
  if (!paired.value) return "blue-grey-7";
  return presenceState.value === "na_unidade" ? "positive" : "deep-orange-7";
});

const presenceBadgeText = computed(() => {
  if (!paired.value) return "NÃO VINCULADO";
  return presenceState.value === "na_unidade" ? "● NA UNIDADE" : "FORA DA UNIDADE";
});

function resolveApiUrl(): string {
  const fromQuery = String(route.query.api || "").trim().replace(/\/+$/, "");
  if (fromQuery) return fromQuery;
  if (deviceInfo.value.api_url) return deviceInfo.value.api_url.replace(/\/+$/, "");
  const envApi = (window as unknown as { _env_?: { PROD_URL?: string } })._env_?.PROD_URL;
  if (envApi) return String(envApi).replace(/\/+$/, "");
  return window.location.origin.replace("://rmm.", "://api.");
}

function detectDeviceHardware() {
  const ua = navigator.userAgent || "";
  let manufacturer = "Smartphone";
  let model = "Dispositivo Móvel";
  let osStr = "Mobile";

  if (/android/i.test(ua)) {
    const verMatch = ua.match(/Android\s+([0-9.]+)/i);
    osStr = `Android ${verMatch ? verMatch[1] : ""}`.trim();
    const mMatch = ua.match(/Android[^;]*;\s*([^)]+)\)/i);
    if (mMatch && mMatch[1]) {
      const cleaned = mMatch[1].replace(/Build\/.*$/i, "").trim();
      if (cleaned && cleaned !== "K") {
        model = cleaned;
      }
    }
    if (/samsung|sm-/i.test(ua)) manufacturer = "Samsung";
    else if (/moto|motorola/i.test(ua)) manufacturer = "Motorola";
    else if (/redmi|xiaomi|poco|mi /i.test(ua)) manufacturer = "Xiaomi";
    else if (/pixel/i.test(ua)) manufacturer = "Google";
    else if (/realme/i.test(ua)) manufacturer = "Realme";
    else if (/asus/i.test(ua)) manufacturer = "ASUS";
    else if (/lg/i.test(ua)) manufacturer = "LG";
    else manufacturer = "Android";
  } else if (/iphone/i.test(ua)) {
    manufacturer = "Apple";
    model = "iPhone";
    const verMatch = ua.match(/OS\s+([0-9_]+)/i);
    osStr = `iOS ${verMatch ? verMatch[1].replace(/_/g, ".") : ""}`.trim();
  } else if (/ipad/i.test(ua)) {
    manufacturer = "Apple";
    model = "iPad";
    const verMatch = ua.match(/OS\s+([0-9_]+)/i);
    osStr = `iPadOS ${verMatch ? verMatch[1].replace(/_/g, ".") : ""}`.trim();
  }

  return { manufacturer, model_name: model, operating_system: osStr };
}

function getOrCreateDeviceUid(): string {
  const key = "suporte_crd_mobile_uid";
  let uid = localStorage.getItem(key);
  if (!uid) {
    uid = `MOB-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 8).toUpperCase()}`;
    localStorage.setItem(key, uid);
  }
  return uid;
}

async function readBrowserTelemetry() {
  const nav = navigator as unknown as {
    getBattery?: () => Promise<{ level: number; charging: boolean }>;
    connection?: { type?: string; effectiveType?: string };
  };
  try {
    if (typeof nav.getBattery === "function") {
      const bat = await nav.getBattery();
      telemetry.value.battery_percent = Math.round((bat.level || 0) * 100);
      telemetry.value.is_charging = Boolean(bat.charging);
    }
  } catch {
    // Battery API unavailable on iOS Safari
  }
  try {
    if (nav.connection) {
      telemetry.value.network_type = String(nav.connection.type || nav.connection.effectiveType || "wifi");
    }
  } catch {
    // ignore
  }
}

function captureGpsOnce(): Promise<{ lat: number; lng: number } | null> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve(null);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lng = Number(pos.coords.longitude.toFixed(6));
        telemetry.value.gps_lat = lat;
        telemetry.value.gps_lng = lng;
        resolve({ lat, lng });
      },
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 7000, maximumAge: 60000 },
    );
  });
}

async function performEnroll() {
  const token = enrollToken.value || manualToken.value.trim();
  if (!token) return;
  busy.value = true;
  errorMsg.value = "";
  statusBanner.value = "";
  try {
    await readBrowserTelemetry();
    const hw = detectDeviceHardware();
    const apiBase = resolveApiUrl();
    const payload: Record<string, unknown> = {
      enroll_token: token,
      device_uid: getOrCreateDeviceUid(),
      device_label: customDeviceName.value.trim(),
      manufacturer: hw.manufacturer,
      model_name: hw.model_name,
      operating_system: hw.operating_system,
      agent_kind: "mobile_pwa",
      battery_percent: telemetry.value.battery_percent,
      is_charging: telemetry.value.is_charging,
      network_type: telemetry.value.network_type || "wifi",
      gps_lat: telemetry.value.gps_lat,
      gps_lng: telemetry.value.gps_lng,
    };

    const { data } = await axios.post(`${apiBase}/agents/mobile-agent/register/`, payload, {
      headers: { Authorization: undefined },
      timeout: 20000,
    });

    const saved: SavedMobileState = {
      api_url: apiBase,
      asset_id: Number(data.asset_id),
      mobile_token: String(data.mobile_token),
      device_uid: String(data.device_uid),
      device_name: String(data.device_name || hw.model_name),
      patrimonio: String(data.patrimonio || ""),
      site_label: String(data.site_label || ""),
      sector_location: String(data.sector_location || ""),
      responsible: String(data.responsible || ""),
    };
    deviceInfo.value = saved;
    localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    paired.value = true;
    presenceState.value = data?.presence?.presence_state || "na_unidade";
    lastCheckinText.value = new Date().toLocaleTimeString("pt-BR");
    statusBanner.value = "Celular vinculado com sucesso ao Inventário Suporte CRD!";
    startHeartbeat();
  } catch (e: unknown) {
    const errObj = e as { response?: { data?: { detail?: string } } };
    errorMsg.value =
      errObj?.response?.data?.detail ||
      "Falha ao vincular celular. Verifique se está conectado no Wi-Fi da clínica.";
  } finally {
    busy.value = false;
  }
}

async function sendCheckinNow(showToast = false) {
  if (!paired.value || !deviceInfo.value.asset_id || !deviceInfo.value.mobile_token) return;
  busy.value = true;
  errorMsg.value = "";
  try {
    await readBrowserTelemetry();
    const hw = detectDeviceHardware();
    const apiBase = resolveApiUrl();
    const { data } = await axios.post(
      `${apiBase}/agents/mobile-agent/checkin/`,
      {
        asset_id: deviceInfo.value.asset_id,
        mobile_token: deviceInfo.value.mobile_token,
        device_uid: deviceInfo.value.device_uid,
        manufacturer: hw.manufacturer,
        model_name: hw.model_name,
        operating_system: hw.operating_system,
        agent_kind: "mobile_pwa",
        battery_percent: telemetry.value.battery_percent,
        is_charging: telemetry.value.is_charging,
        network_type: telemetry.value.network_type || "wifi",
        gps_lat: telemetry.value.gps_lat,
        gps_lng: telemetry.value.gps_lng,
      },
      { headers: { Authorization: undefined }, timeout: 15000 },
    );
    presenceState.value = data?.presence?.presence_state || "na_unidade";
    lastCheckinText.value = new Date().toLocaleTimeString("pt-BR");
    if (data?.patrimonio !== undefined) deviceInfo.value.patrimonio = String(data.patrimonio || "");
    if (data?.sector_location !== undefined) deviceInfo.value.sector_location = String(data.sector_location || "");
    if (showToast) statusBanner.value = `Posição atualizada às ${lastCheckinText.value}!`;
  } catch (e: unknown) {
    const errObj = e as { response?: { status?: number; data?: { detail?: string } } };
    if (errObj?.response?.status === 403) {
      errorMsg.value = errObj.response.data?.detail || "Vínculo revogado. Escaneie um novo QR Code.";
    } else {
      errorMsg.value = "Sem alcance ao servidor interno (possivelmente fora do Wi-Fi da unidade).";
      presenceState.value = "fora_unidade";
    }
  } finally {
    busy.value = false;
  }
}

async function captureGpsAndSend() {
  gpsLoading.value = true;
  await captureGpsOnce();
  gpsLoading.value = false;
  await sendCheckinNow(true);
}

function startHeartbeat() {
  if (heartbeatTimer !== null) window.clearInterval(heartbeatTimer);
  heartbeatTimer = window.setInterval(() => {
    sendCheckinNow(false);
  }, 120_000);
}

function clearLocalPairing() {
  localStorage.removeItem(STORAGE_KEY);
  paired.value = false;
  statusBanner.value = "";
  errorMsg.value = "";
  if (heartbeatTimer !== null) {
    window.clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
}

async function checkApkPresence() {
  try {
    const resp = await fetch(apkUrl.value, { method: "HEAD" });
    apkAvailable.value = resp.ok;
  } catch {
    apkAvailable.value = false;
  }
}

function handleNetworkOrWake() {
  if (!paired.value || busy.value) return;
  if (document.visibilityState === "visible" && navigator.onLine !== false) {
    sendCheckinNow(false);
  }
}

onMounted(async () => {
  checkApkPresence();
  window.addEventListener("online", handleNetworkOrWake);
  document.addEventListener("visibilitychange", handleNetworkOrWake);
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as SavedMobileState;
      if (parsed?.asset_id && parsed?.mobile_token && !enrollToken.value) {
        deviceInfo.value = parsed;
        paired.value = true;
        await sendCheckinNow(false);
        startHeartbeat();
      }
    }
  } catch {
    // ignore corrupt localStorage
  }
});

onBeforeUnmount(() => {
  window.removeEventListener("online", handleNetworkOrWake);
  document.removeEventListener("visibilitychange", handleNetworkOrWake);
  if (heartbeatTimer !== null) {
    window.clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
});
</script>

<style scoped>
.mobile-agent-root {
  min-height: 100vh;
  background: radial-gradient(circle at top, #1e332f 0%, #0d1614 100%);
}
.mobile-card {
  width: 100%;
  max-width: 440px;
  border-radius: 16px;
  overflow: hidden;
  background: #14221f;
  border: 1px solid rgba(153, 221, 200, 0.22);
}
.mobile-header {
  background: linear-gradient(180deg, #1e332f 0%, #283f3b 100%);
}
.mobile-logo {
  width: 42px;
  height: 42px;
  border-radius: 11px;
  background: #182a26;
  border: 1.5px solid #99ddc8;
}
.mobile-accent-bar {
  height: 3px;
  background: linear-gradient(90deg, #99ddc8 0%, #95bf74 50%, #659b5e 100%);
}
.paired-box {
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(153, 221, 200, 0.16);
}
.tip-box {
  border-radius: 10px;
  background: rgba(101, 155, 94, 0.12);
  border: 1px solid rgba(101, 155, 94, 0.35);
}
</style>
