<template>
  <div>
    <q-bar>
      <span class="text-caption q-mr-sm">
        Status do Agente TRMM:
        <q-badge :color="statusColor" :label="status || '...'" />
      </span>
      <q-badge
        v-if="natsOnline !== null"
        :color="natsOnline ? 'positive' : 'negative'"
        class="q-mr-xs text-caption"
        :label="natsOnline ? 'NATS: Online' : 'NATS: Inacessível'"
      />
      <q-badge
        v-if="meshConnected !== null"
        :color="meshPauseMode === 'permanent' && !meshConnected ? 'deep-orange-7' : meshConnected ? 'teal-7' : 'warning'"
        class="q-mr-sm text-caption"
        :label="
          meshPauseMode === 'permanent' && !meshConnected
            ? 'Mesh: Pausa Permanente (Banco)'
            : meshConnected
              ? 'Mesh: Conectado'
              : 'Mesh: Desconectado'
        "
      />
      <q-space />
      <q-btn
        class="q-mr-md"
        color="indigo-6"
        size="sm"
        label="Conectar RDP (.rdp)"
        icon="desktop_windows"
        :loading="rdpConnecting"
        @click="connectNativeRDP"
      />
      <q-btn
        class="q-mr-md"
        color="primary"
        size="sm"
        label="Restart Connection"
        icon="refresh"
        @click="restartMeshService"
      />
      <q-checkbox
        v-if="isWorkstation"
        v-model="autoPauseOnExit"
        dense
        dark
        color="teal-4"
        class="q-mr-md text-caption"
        label="Auto-pausar Mesh ao sair"
      >
        <q-tooltip max-width="340px">
          <b>Modo Banco automático ao encerrar:</b><br />
          Quando você fechar esta tela, o serviço <b>Mesh Agent</b> volta para repouso para não ativar bloqueios de bancos (Warsaw / Topaz / GBPlugin). O agente <b>Tactical RMM permanece 100% online</b>.
        </q-tooltip>
      </q-checkbox>
      <q-btn-dropdown
        class="q-mr-md"
        color="teal-7"
        size="sm"
        label="Modo Banco (Mesh)"
        icon="account_balance"
        split
        @click="pauseMeshForBanking"
      >
        <q-list dense dark style="min-width: 265px; background: #0f172a">
          <q-item clickable v-close-popup @click="pauseMeshForBanking">
            <q-item-section avatar>
              <q-icon name="pause_circle_outline" color="amber-5" />
            </q-item-section>
            <q-item-section>
              <q-item-label>Pausar Mesh Temporariamente</q-item-label>
              <q-item-label caption class="text-grey-4">Manual • religa no Controle Remoto</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="pauseMeshPermanent">
            <q-item-section avatar>
              <q-icon name="account_balance" color="red-4" />
            </q-item-section>
            <q-item-section>
              <q-item-label>Pausar Mesh Permanentemente</q-item-label>
              <q-item-label caption class="text-grey-4">Disabled • Financeiro (não volta ao reiniciar)</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="resumeMeshContinuous">
            <q-item-section avatar>
              <q-icon name="play_circle_outline" color="positive" />
            </q-item-section>
            <q-item-section>
              <q-item-label>Reativar Mesh (Modo Contínuo)</q-item-label>
              <q-item-label caption class="text-grey-4">Remove pausa e volta Automático</q-item-label>
            </q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>
      <q-btn
        :color="dash_negative_color"
        size="sm"
        label="Recover Connection"
        icon="fas fa-first-aid"
        @click="repairMeshCentral"
      />
      <q-space />
    </q-bar>
    <div class="q-video relative-position" :style="{ height: `${$q.screen.height - 26}px` }">
      <iframe
        v-if="control && (meshConnected !== false || forceShowIframe)"
        :key="iframeKey"
        :src="control"
        allow="clipboard-read; clipboard-write"
        allowfullscreen
        frameborder="0"
      ></iframe>
      <div
        v-else-if="!loadingConn"
        class="column flex-center fit q-pa-lg text-center"
        style="background: #111827; color: #f8fafc"
      >
        <q-icon
          :name="meshPauseMode === 'permanent' ? 'account_balance' : natsOnline ? 'sync_problem' : 'cloud_off'"
          size="56px"
          :color="meshPauseMode === 'permanent' ? 'deep-orange-5' : natsOnline ? 'warning' : 'negative'"
          class="q-mb-md"
        />
        <div class="text-h6 q-mb-sm">
          {{
            meshPauseMode === "permanent"
              ? "Mesh em Pausa Permanente (Modo Banco Fixo)"
              : natsOnline
                ? "Agente Tactical Online — Mesh Agent ainda não conectado"
                : "Computador inacessível via NATS neste momento"
          }}
        </div>
        <div class="text-body2 text-grey-4 q-mb-md" style="max-width: 640px; line-height: 1.5">
          {{
            diagnosticReason ||
            "Não foi possível estabelecer a sessão MeshCentral automaticamente para este computador."
          }}
        </div>
        <div v-if="meshPauseNote" class="q-px-md q-py-xs q-mb-md" style="background: rgba(234, 88, 12, 0.2); border: 1px solid rgba(251, 146, 60, 0.45); border-radius: 8px; max-width: 640px">
          <span class="text-caption text-orange-3 text-weight-bold">Nota da equipe de TI: </span>
          <span class="text-body2 text-white">{{ meshPauseNote }}</span>
        </div>
        <div v-if="meshServiceStatus && meshServiceStatus !== 'Unknown'" class="text-caption text-grey-5 q-mb-md">
          Serviço Mesh no endpoint: <b>{{ meshServiceStatus }}</b>
        </div>
        <div class="row q-gutter-sm justify-center">
          <q-btn
            v-if="meshPauseMode === 'permanent'"
            color="amber-8"
            icon="bolt"
            label="Acordar Mesh Só Agora (Re-desativa ao Sair)"
            no-caps
            @click="wakeTemporarilyFromPermanent"
          />
          <q-btn
            v-if="meshPauseMode === 'permanent'"
            color="positive"
            icon="play_circle_outline"
            label="Reativar Mesh (Modo Contínuo)"
            no-caps
            @click="resumeMeshContinuous"
          />
          <q-btn
            v-else
            color="primary"
            icon="refresh"
            label="Testar e Reconectar"
            no-caps
            @click="getMeshURLs()"
          />
          <q-btn
            v-if="meshPauseMode !== 'permanent'"
            color="negative"
            icon="fas fa-first-aid"
            label="Recuperar / Reinstalar Mesh"
            no-caps
            @click="repairMeshCentral"
          />
          <q-btn
            v-if="agentPlat === 'windows'"
            color="indigo-6"
            icon="desktop_windows"
            label="Conectar RDP (.rdp)"
            no-caps
            :loading="rdpConnecting"
            @click="connectNativeRDP"
          />
          <q-btn
            v-if="control && meshPauseMode !== 'permanent'"
            flat
            color="grey-4"
            label="Abrir Iframe Mesh assim mesmo"
            no-caps
            @click="forceShowIframe = true"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script>
// composition imports
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";
import { useStore } from "vuex";
import { useRoute } from "vue-router";
import { useMeta, useQuasar } from "quasar";
import { fetchAgentMeshCentralURLs, sendAgentRecoverMesh, fetchAgent } from "@/api/agents";
import { fetchDashboardInfo } from "@/api/core";
import { sendAgentServiceAction } from "@/api/services";
import {
  manageAgentRDP,
  downloadNativeRDPFile,
  pauseAgentMeshForBanking,
  controlAgentMeshPause,
  resolveFirstReachableHost,
} from "@/api/enhanced";
import { syncDarkModeWithSavedPalette } from "@/utils/themePalettes";
import { notifySuccess, notifyError, notifyWarning } from "@/utils/notify";

export default {
  name: "TakeControl",
  setup() {
    // vue router
    const { params } = useRoute();
    const autoPauseStorageKey = `trmm_autopause_mesh_${String(params.agent_id || "")}`;
    const readSavedAutoPause = () => {
      try {
        return typeof window !== "undefined" && window.localStorage.getItem(autoPauseStorageKey) === "1";
      } catch {
        return false;
      }
    };

    const isWorkstation = ref(false);
    // Default OFF so regular workstations keep Mesh continuously connected (avoids StopPending / cold-wake latency);
    // users can still opt-in per banking workstation or click "Modo Banco (Mesh)" on demand.
    const autoPauseOnExit = ref(readSavedAutoPause());
    const returnToPermanentOnExit = ref(false);
    let didPauseOnExit = false;

    watch(autoPauseOnExit, (val) => {
      try {
        if (typeof window !== "undefined") {
          if (val) {
            window.localStorage.setItem(autoPauseStorageKey, "1");
          } else {
            window.localStorage.removeItem(autoPauseStorageKey);
          }
        }
      } catch {
        // ignore storage errors
      }
    });

    function handlePageHide() {
      if (didPauseOnExit) return;
      if (returnToPermanentOnExit.value) {
        didPauseOnExit = true;
        pauseAgentMeshForBanking(String(params.agent_id), true, true).catch(() => {});
        return;
      }
      if (isWorkstation.value && autoPauseOnExit.value) {
        didPauseOnExit = true;
        pauseAgentMeshForBanking(String(params.agent_id), true, false).catch(() => {});
      }
    }

    // vue lifecycle hooks
    onMounted(() => {
      dashInfo();
      getDashInfo();
      getMeshURLs();
      if (typeof window !== "undefined") {
        window.addEventListener("pagehide", handlePageHide);
      }
    });

    onBeforeUnmount(() => {
      if (typeof window !== "undefined") {
        window.removeEventListener("pagehide", handlePageHide);
      }
      handlePageHide();
    });

    // quasar setup
    const $q = useQuasar();
    const store = useStore();
    const dash_positive_color = computed(() => store.state.dash_positive_color);
    const dash_negative_color = computed(() => store.state.dash_negative_color);
    const dash_warning_color = computed(() => store.state.dash_warning_color);

    // take control setup
    const control = ref("");
    const status = ref(null);
    const agentHostname = ref("");
    const agentPlat = ref("windows");
    const rdpConnecting = ref(false);
    const natsOnline = ref(null);
    const meshConnected = ref(null);
    const meshServiceStatus = ref("");
    const meshPauseMode = ref("");
    const meshPauseNote = ref("");
    const diagnosticReason = ref("");
    const loadingConn = ref(true);
    const forceShowIframe = ref(false);
    const iframeKey = ref(0);
    let autoRepairTried = false;

    const statusColor = computed(() => {
      switch (status.value) {
        case "online":
          return dash_positive_color.value;
        case "offline":
          return dash_warning_color.value;
        default:
          return dash_negative_color.value;
      }
    });

    // TODO refactor this so we're not calling the api twice
    const dashInfo = () => {
      store.dispatch("getDashInfo", false);
    };

    async function getMeshURLs(options = {}) {
      const forceWake = Boolean(options && options.forceWake);
      didPauseOnExit = false;
      loadingConn.value = true;
      forceShowIframe.value = false;
      $q.loading.show({
        message: forceWake
          ? "Acordando Mesh temporariamente (será re-desativado ao fechar)..."
          : "Verificando NATS e conectando ao Mesh Agent...",
      });
      try {
        const data = await fetchAgentMeshCentralURLs(
          params.agent_id,
          forceWake ? { force_wake: 1 } : {},
        );
        if (!data) {
          diagnosticReason.value = "Falha ao consultar o servidor Tactical RMM / MeshCentral.";
          meshConnected.value = false;
          return;
        }
        control.value = data.control;
        status.value = data.status;
        isWorkstation.value = data.monitoring_type === "workstation" && data.plat === "windows";
        agentHostname.value = data.hostname || "";
        agentPlat.value = data.plat || "windows";
        natsOnline.value = typeof data.nats_online === "boolean" ? data.nats_online : null;
        meshConnected.value = typeof data.mesh_connected === "boolean" ? data.mesh_connected : null;
        meshServiceStatus.value = data.mesh_service_status || "";
        meshPauseMode.value = data.mesh_pause_mode || "";
        meshPauseNote.value = data.mesh_pause_info?.note || "";
        diagnosticReason.value = data.diagnostic_reason || "";
        if (forceWake && data.mesh_pause_mode === "permanent") {
          returnToPermanentOnExit.value = true;
          autoPauseOnExit.value = true;
        }
        iframeKey.value += 1;

        useMeta({
          title: `${data.hostname} - ${data.client} - ${data.site} | Take Control`,
        });

        // If NATS is reachable but Mesh binary/registration is broken/missing, attempt 1 auto-repair seamlessly
        // (never auto-repair when intentionally in permanent banking pause)
        if (
          data.nats_online &&
          data.mesh_connected === false &&
          data.needs_recovery &&
          data.mesh_pause_mode !== "permanent" &&
          !autoRepairTried
        ) {
          autoRepairTried = true;
          $q.loading.show({ message: "Mesh Agent dessincronizado — executando reparo automático..." });
          try {
            await sendAgentRecoverMesh(params.agent_id);
            const retried = await fetchAgentMeshCentralURLs(params.agent_id);
            if (retried) {
              control.value = retried.control;
              status.value = retried.status;
              natsOnline.value = typeof retried.nats_online === "boolean" ? retried.nats_online : null;
              meshConnected.value = typeof retried.mesh_connected === "boolean" ? retried.mesh_connected : null;
              meshServiceStatus.value = retried.mesh_service_status || "";
              diagnosticReason.value = retried.diagnostic_reason || "";
              iframeKey.value += 1;
            }
          } catch (recErr) {
            console.error(recErr);
          }
        }
      } catch (e) {
        console.error(e);
        meshConnected.value = false;
        diagnosticReason.value = "Erro ao conectar ao endpoint de Controle Remoto.";
      } finally {
        loadingConn.value = false;
        $q.loading.hide();
      }
    }

    async function getDashInfo() {
      const { dark_mode, loading_bar_color } = await fetchDashboardInfo();
      syncDarkModeWithSavedPalette(dark_mode);
      $q.loadingBar.setDefaults({ color: loading_bar_color });
    }

    async function repairMeshCentral() {
      didPauseOnExit = false;
      control.value = "";
      $q.loading.show({ message: "Reparando e sincronizando Mesh Agent..." });
      try {
        const data = await sendAgentRecoverMesh(params.agent_id);
        await getMeshURLs();
        setTimeout(() => {
          notifySuccess(data);
        }, 300);
      } catch (e) {
        console.error(e);
        notifyError("Não foi possível contatar o agente via NATS para recuperar o Mesh.");
      }
      $q.loading.hide();
    }

    async function restartMeshService() {
      didPauseOnExit = false;
      $q.loading.show({ message: "Reiniciando serviço Mesh Agent..." });
      try {
        if (agentPlat.value === "windows") {
          try {
            await sendAgentServiceAction(params.agent_id, "mesh agent", { sv_action: "restart" });
          } catch (restartErr) {
            // If service was stuck in StopPending, let getMeshURLs() force-unstick & wake it cleanly
            console.warn("Windows SCM restart returned error; falling back to force-wake:", restartErr);
          }
        } else {
          await sendAgentRecoverMesh(params.agent_id);
        }
        control.value = "";
        await new Promise((resolve) => setTimeout(resolve, 1200));
        await getMeshURLs();
        if (meshConnected.value !== false) {
          notifySuccess("Serviço Mesh Agent reiniciado e conectado!");
        }
      } catch (e) {
        console.error(e);
        notifyError("Falha ao reiniciar o Mesh Agent.");
      }
      $q.loading.hide();
    }

    async function connectNativeRDP() {
      rdpConnecting.value = true;
      let rdpConfirmed = false;
      try {
        await manageAgentRDP(params.agent_id, "enable_rdp", false);
        rdpConfirmed = true;
      } catch (e) {
        rdpConfirmed = false;
      }
      try {
        const agentData = await fetchAgent(params.agent_id);
        const targetHost = resolveFirstReachableHost(
          agentData?.local_ips || agentData?.local_ip,
          agentData?.hostname || agentHostname.value,
          agentData?.public_ip,
        );
        const hostLabel = agentData?.hostname || agentHostname.value || "workstation";
        downloadNativeRDPFile(hostLabel, targetHost, 3389);
        if (rdpConfirmed) {
          notifySuccess(`RDP habilitado em ${hostLabel} (${targetHost}) e arquivo .rdp baixado!`);
        } else {
          notifyWarning(
            `Agente não respondeu via NATS para ativar o TermService; arquivo ${hostLabel}.rdp baixado com IP ${targetHost}.`,
          );
        }
      } catch (e) {
        if (agentHostname.value) {
          downloadNativeRDPFile(agentHostname.value, agentHostname.value, 3389);
        } else {
          notifyError("Não foi possível obter o IP do computador para conexão RDP.");
        }
      } finally {
        rdpConnecting.value = false;
      }
    }

    async function pauseMeshForBanking() {
      $q.loading.show({ message: "Pausando Mesh temporariamente (Modo Banco)..." });
      try {
        const res = await controlAgentMeshPause(String(params.agent_id), "pause_mesh_temp", false);
        didPauseOnExit = true;
        returnToPermanentOnExit.value = false;
        meshPauseMode.value = "temporary";
        meshConnected.value = false;
        meshServiceStatus.value = res.service_status || "Stopped";
        diagnosticReason.value =
          "Mesh Agent pausado temporariamente em Modo Banco (Manual). Clique em 'Testar e Reconectar' quando desejar reassumir a tela.";
        notifySuccess(res.message);
      } catch (e) {
        notifyError(e?.response?.data || "Falha ao pausar Mesh temporariamente.");
      } finally {
        $q.loading.hide();
      }
    }

    async function pauseMeshPermanent() {
      $q.loading.show({ message: "Pausando Mesh permanentemente (Disabled / Modo Banco)..." });
      try {
        const res = await controlAgentMeshPause(String(params.agent_id), "pause_mesh_permanent", false);
        didPauseOnExit = true;
        returnToPermanentOnExit.value = false;
        meshPauseMode.value = "permanent";
        meshConnected.value = false;
        meshServiceStatus.value = "Disabled (Pausa Permanente - Modo Banco)";
        diagnosticReason.value =
          "Mesh Agent pausado PERMANENTEMENTE neste computador (Disabled). Não voltará ao reiniciar nem ao abrir Controle Remoto até clicar em 'Reativar Mesh'.";
        notifySuccess(res.message);
      } catch (e) {
        notifyError(e?.response?.data || "Falha ao pausar Mesh permanentemente.");
      } finally {
        $q.loading.hide();
      }
    }

    async function resumeMeshContinuous() {
      $q.loading.show({ message: "Reativando Mesh Agent em modo contínuo (Automático)..." });
      try {
        const res = await controlAgentMeshPause(String(params.agent_id), "resume_mesh", false);
        returnToPermanentOnExit.value = false;
        autoPauseOnExit.value = false;
        meshPauseMode.value = "active";
        notifySuccess(res.message);
        await getMeshURLs();
      } catch (e) {
        notifyError(e?.response?.data || "Falha ao reativar Mesh Agent.");
      } finally {
        $q.loading.hide();
      }
    }

    async function wakeTemporarilyFromPermanent() {
      returnToPermanentOnExit.value = true;
      autoPauseOnExit.value = true;
      await getMeshURLs({ forceWake: true });
    }

    return {
      // reactive data
      control,
      status,
      statusColor,
      dash_negative_color,
      rdpConnecting,
      isWorkstation,
      autoPauseOnExit,
      natsOnline,
      meshConnected,
      meshServiceStatus,
      meshPauseMode,
      meshPauseNote,
      diagnosticReason,
      loadingConn,
      forceShowIframe,
      iframeKey,
      agentPlat,

      // methods
      getMeshURLs,
      repairMeshCentral,
      restartMeshService,
      connectNativeRDP,
      pauseMeshForBanking,
      pauseMeshPermanent,
      resumeMeshContinuous,
      wakeTemporarilyFromPermanent,
    };
  },
};
</script>
