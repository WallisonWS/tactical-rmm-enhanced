<template>
  <q-card style="min-width: 520px; max-width: 680px; border-radius: 12px; overflow: hidden">
    <q-card-section
      class="row items-center justify-between q-py-sm q-px-md"
      style="background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%); color: #FFFFFF"
    >
      <div class="row items-center no-wrap" style="gap: 10px">
        <div
          class="row flex-center"
          style="width: 34px; height: 34px; border-radius: 9px; background: #182A26; border: 1.5px solid #99DDC8"
        >
          <q-icon name="usb" size="20px" style="color: #99DDC8" />
        </div>
        <div>
          <div class="text-subtitle1 text-weight-bold" style="line-height: 1.2">
            Instalar Agente Windows XP (Pen Drive)
          </div>
          <div class="text-caption" style="color: #99DDC8">
            Suporte CRD Legado • 32-bit nativo com TLS 1.2 embutido e Controle Remoto próprio
          </div>
        </div>
      </div>
      <q-btn v-close-popup flat round dense icon="close" style="color: #99DDC8" />
    </q-card-section>
    <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

    <q-card-section class="q-pa-md">
      <q-banner
        v-if="statusLoaded && !binaryReady"
        dense
        rounded
        class="bg-orange-9 text-white q-mb-md"
      >
        <template v-slot:avatar>
          <q-icon name="warning" />
        </template>
        Binário <b>SuporteCRD-XP.exe</b> ainda não foi encontrado em <code>/var/www/rmm/dist/agents/</code> no servidor.
      </q-banner>

      <q-banner
        v-else-if="statusLoaded && binaryReady"
        dense
        rounded
        class="q-mb-md"
        style="background: rgba(101, 155, 94, 0.14); border: 1px solid #659B5E"
      >
        <template v-slot:avatar>
          <q-icon name="check_circle" style="color: #659B5E" />
        </template>
        <div class="text-caption">
          <b>Agente XP pronto no servidor</b> (<code>SuporteCRD-XP.exe</code> • {{ binarySizeMB }} MB • Win32 32-bit, zero dependências, sem conflito com máquinas modernas).
        </div>
      </q-banner>

      <q-form @submit.prevent="generateZip" class="q-gutter-sm">
        <div class="row q-col-gutter-sm">
          <div class="col-12 col-sm-6">
            <q-select
              v-model="selectedClient"
              :options="clientOptions"
              option-label="label"
              outlined
              dense
              options-dense
              label="Cliente *"
              @update:model-value="onClientChanged"
            />
          </div>
          <div class="col-12 col-sm-6">
            <q-select
              v-model="selectedSite"
              :options="siteOptions"
              option-label="label"
              outlined
              dense
              options-dense
              label="Unidade / Site *"
            />
          </div>
        </div>

        <div class="row q-col-gutter-sm items-center">
          <div class="col-12 col-sm-5">
            <div class="text-caption text-weight-medium q-mb-xs">Tipo de equipamento:</div>
            <q-option-group
              v-model="monitoringType"
              inline
              dense
              :options="[
                { label: 'Estação (Workstation)', value: 'workstation' },
                { label: 'Servidor', value: 'server' },
              ]"
            />
          </div>
          <div class="col-12 col-sm-7">
            <q-input
              v-model="description"
              outlined
              dense
              label="Descrição / Equipamento (opcional)"
              placeholder="Ex.: Ultrassom Sala 2 - Windows XP"
            />
          </div>
        </div>

        <div
          class="q-pa-sm q-mt-md"
          style="border-radius: 9px; background: rgba(40, 63, 59, 0.08); border: 1px solid rgba(101, 155, 94, 0.35)"
        >
          <div class="text-caption text-weight-bold q-mb-xs" style="color: #659B5E">
            Como instalar no Windows XP usando Pen Drive (3 passos):
          </div>
          <div class="text-caption" style="line-height: 1.55">
            1. Clique em <b>Baixar Pacote Pen Drive (.zip)</b> e copie o arquivo para o pen drive.<br />
            2. No computador Windows XP, extraia todos os arquivos do ZIP para uma pasta.<br />
            3. Dê dois cliques em <b><code>Instalar_Suporte_CRD_XP.bat</code></b> — em ~5 segundos o PC aparece <b>Online</b> no painel com Controle Remoto e Terminal CMD prontos!
          </div>
        </div>

        <div class="row justify-end q-gutter-sm q-pt-sm">
          <q-btn flat no-caps label="Fechar" v-close-popup />
          <q-btn
            type="submit"
            unelevated
            no-caps
            icon="download"
            label="Baixar Pacote Pen Drive (.zip)"
            :loading="downloading"
            :disable="!selectedSite || (statusLoaded && !binaryReady)"
            style="background: #283F3B; color: #FFFFFF; padding: 6px 16px; border-radius: 8px"
          />
        </div>
      </q-form>
    </q-card-section>
  </q-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import axios from "axios";
import { downloadXPInstallerZip, fetchXPInstallerStatus } from "@/api/enhanced";
import { notifyError, notifySuccess } from "@/utils/notify";

interface SiteOpt {
  label: string;
  value: number;
}
interface ClientOpt {
  label: string;
  value: number;
  sites: SiteOpt[];
}

const statusLoaded = ref(false);
const binaryReady = ref(false);
const binarySizeBytes = ref(0);
const downloading = ref(false);

const clientOptions = ref<ClientOpt[]>([]);
const selectedClient = ref<ClientOpt | null>(null);
const selectedSite = ref<SiteOpt | null>(null);
const monitoringType = ref<"workstation" | "server">("workstation");
const description = ref("");

const siteOptions = computed(() => selectedClient.value?.sites || []);
const binarySizeMB = computed(() => (binarySizeBytes.value / (1024 * 1024)).toFixed(1));

function onClientChanged() {
  selectedSite.value = siteOptions.value[0] || null;
}

async function loadInitialData() {
  try {
    const [st, clientsResp] = await Promise.all([
      fetchXPInstallerStatus(),
      axios.get("/clients/"),
    ]);
    binaryReady.value = st.binary_ready;
    binarySizeBytes.value = st.binary_size_bytes;
    statusLoaded.value = true;

    const rawClients = Array.isArray(clientsResp.data) ? clientsResp.data : [];
    const mapped: ClientOpt[] = rawClients
      .map((c: Record<string, unknown>) => ({
        label: String(c.name || ""),
        value: Number(c.id || 0),
        sites: (Array.isArray(c.sites) ? c.sites : []).map((s: Record<string, unknown>) => ({
          label: String(s.name || ""),
          value: Number(s.id || 0),
        })),
      }))
      .filter((c: ClientOpt) => c.sites.length > 0);

    clientOptions.value = mapped;
    if (mapped.length > 0) {
      selectedClient.value = mapped[0];
      selectedSite.value = mapped[0].sites[0] || null;
    }
  } catch {
    statusLoaded.value = true;
    notifyError("Não foi possível carregar clientes ou status do agente Windows XP.");
  }
}

async function generateZip() {
  if (!selectedSite.value) {
    notifyError("Selecione um Cliente e Unidade/Site.");
    return;
  }
  downloading.value = true;
  try {
    const fname = await downloadXPInstallerZip({
      site: selectedSite.value.value,
      monitoring_type: monitoringType.value,
      description: description.value.trim(),
    });
    notifySuccess(`Pacote ${fname} baixado! Copie para o pen drive e execute Instalar_Suporte_CRD_XP.bat no Windows XP.`);
  } catch (e: unknown) {
    const errObj = e as { response?: { data?: unknown } };
    let msg = "Falha ao gerar o pacote instalador Windows XP.";
    const raw = errObj?.response?.data;
    if (raw instanceof Blob) {
      try {
        const txt = await raw.text();
        if (txt && !txt.trim().startsWith("<")) {
          try {
            const parsed = JSON.parse(txt);
            msg = String(parsed?.detail || parsed || txt);
          } catch {
            msg = txt.slice(0, 260);
          }
        }
      } catch {
        // ignore blob read error
      }
    } else if (typeof raw === "string" && raw.trim()) {
      msg = raw;
    }
    notifyError(msg);
  } finally {
    downloading.value = false;
  }
}

onMounted(() => {
  loadInitialData();
});
</script>
