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
      <q-btn-dropdown
        v-if="agentPlat === 'windows'"
        dense
        unelevated
        class="q-mr-md"
        size="sm"
        no-caps
        split
        :loading="overlayBusy"
        :style="
          overlayActive
            ? 'background: #283F3B; color: #FFFFFF; border: 1px solid #99DDC8; height: 24px; min-height: 24px; padding: 0 6px'
            : 'background: #3C504D; color: #FFFFFF; height: 24px; min-height: 24px; padding: 0 6px'
        "
        @click="toggleOverlayChat"
      >
        <template v-slot:label>
          <div class="row items-center no-wrap" style="gap: 6px">
            <span
              style="width: 8px; height: 8px; border-radius: 50%; display: inline-block"
              :style="{ background: overlayActive ? '#95BF74' : '#94a3b8' }"
            />
            <q-icon name="forum" size="14px" style="color: #99DDC8" />
            <span class="text-weight-bold">Chat Suporte CRD</span>
            <q-badge v-if="overlayUnreadCount > 0" color="positive" text-color="white" rounded>
              {{ overlayUnreadCount }}
            </q-badge>
          </div>
        </template>
        <q-list dense dark style="min-width: 265px; background: #283F3B">
          <q-item clickable v-close-popup @click="toggleOverlayChat">
            <q-item-section avatar>
              <q-icon name="forum" style="color: #99DDC8" />
            </q-item-section>
            <q-item-section>
              <q-item-label>{{ showOverlayChat ? "Ocultar Chat ao Vivo" : "Abrir Chat ao Vivo" }}</q-item-label>
              <q-item-label caption style="color: #CFE0DC">Conversar direto com o cliente do outro lado</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="relaunchSupportOverlay">
            <q-item-section avatar>
              <q-icon name="open_in_new" style="color: #95BF74" />
            </q-item-section>
            <q-item-section>
              <q-item-label>Reexibir Atalho no PC</q-item-label>
              <q-item-label caption style="color: #CFE0DC">Mostra o painel Suporte CRD no canto da tela</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="dismissSupportOverlay">
            <q-item-section avatar>
              <q-icon name="visibility_off" color="red-3" />
            </q-item-section>
            <q-item-section>
              <q-item-label>Ocultar Atalho no PC</q-item-label>
              <q-item-label caption style="color: #CFE0DC">Esconde o atalho (volta ao reconectar)</q-item-label>
            </q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>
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

      <!-- Floating Suporte CRD Live Chat Drawer (docked bottom-left so it never overlaps the remote bottom-right widget) -->
      <div
        v-if="showOverlayChat"
        class="column no-wrap shadow-14"
        style="
          position: fixed;
          left: 16px;
          bottom: 16px;
          width: 356px;
          max-height: 460px;
          z-index: 3500;
          border-radius: 12px;
          overflow: hidden;
          border: 1px solid #354C48;
          background: #FFFFFF;
        "
      >
        <div
          class="row items-center justify-between q-px-sm q-py-xs"
          style="
            background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%);
            color: #FFFFFF;
          "
        >
          <div class="row items-center no-wrap" style="gap: 8px">
            <div
              class="row flex-center"
              style="width: 28px; height: 28px; border-radius: 8px; background: #182A26; border: 1px solid #99DDC8"
            >
              <q-icon name="forum" size="16px" style="color: #99DDC8" />
            </div>
            <div>
              <div class="text-subtitle2 text-weight-bold" style="line-height: 1.15">Chat ao Vivo — Suporte CRD</div>
              <div class="text-caption" style="font-size: 10.5px; color: #99DDC8">
                {{
                  overlayActive
                    ? `Conectado com ${agentHostname || "PC remoto"}`
                    : overlayDesktopConnected
                      ? "Tela conectada (atalho oculto)"
                      : `Pronto em standby • ${agentHostname || "PC remoto"}`
                }}
              </div>
            </div>
          </div>
          <div class="row items-center no-wrap" style="gap: 2px">
            <q-btn
              v-if="!overlayActive"
              dense
              flat
              round
              size="xs"
              icon="open_in_new"
              style="color: #95BF74"
              @click="relaunchSupportOverlay"
            >
              <q-tooltip>Exibir Atalho Suporte CRD no PC</q-tooltip>
            </q-btn>
            <q-btn dense flat round size="xs" icon="close" style="color: #99DDC8" @click="showOverlayChat = false" />
          </div>
        </div>
        <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

        <div
          ref="chatScrollRef"
          class="col q-pa-sm"
          style="background: #F4F8F6; overflow-y: auto; min-height: 205px; max-height: 270px"
        >
          <div v-if="overlayMessages.length === 0" class="text-center q-pa-md" style="color: #3C504D; font-size: 12px">
            Envie uma mensagem abaixo ou use um atalho rápido — ela aparece na hora no <b>Suporte CRD</b> da tela do usuário com alerta sonoro.
          </div>
          <div
            v-for="msg in overlayMessages"
            :key="msg.id"
            class="q-mb-xs row"
            :class="msg.sender === 'tech' ? 'justify-end' : 'justify-start'"
          >
            <div
              class="q-px-sm q-py-xs"
              style="max-width: 85%; border-radius: 10px; font-size: 12.5px; line-height: 1.35"
              :style="
                msg.sender === 'tech'
                  ? 'background: #283F3B; color: #FFFFFF'
                  : 'background: #99DDC8; color: #090C0B'
              "
            >
              <div
                class="text-weight-bold"
                style="font-size: 10px"
                :style="{ color: msg.sender === 'tech' ? '#99DDC8' : '#1E332F' }"
              >
                {{ msg.sender === "tech" ? `TI (${msg.author})` : msg.author }} • {{ msg.ts }}
              </div>
              <div style="white-space: pre-wrap; word-break: break-word">{{ msg.text }}</div>
            </div>
          </div>
        </div>

        <!-- Quick IT Reply Chips -->
        <div
          class="row q-px-xs q-pt-xs q-pb-none"
          style="background: #FFFFFF; border-top: 1px solid #E2ECE7; gap: 4px; flex-wrap: wrap"
        >
          <q-btn
            v-for="qr in quickChatReplies"
            :key="qr"
            dense
            outline
            no-caps
            size="xs"
            :label="qr"
            style="color: #283F3B; border-color: #BDDAC9; background: #F4F9F6; font-size: 10.5px; padding: 1px 7px; border-radius: 12px"
            @click="sendQuickReply(qr)"
          />
        </div>

        <div class="row items-center no-wrap q-pa-xs" style="background: #FFFFFF; gap: 6px">
          <q-input
            ref="chatInputRef"
            v-model="overlayChatInput"
            dense
            outlined
            placeholder="Responder ao usuário..."
            class="col"
            bg-color="white"
            input-style="color: #090C0B; font-size: 12.5px"
            @keyup.enter="sendOverlayMessage"
          />
          <q-btn
            dense
            unelevated
            no-caps
            icon="send"
            label="Enviar"
            size="sm"
            :loading="overlaySending"
            style="background: #283F3B; color: #FFFFFF; padding: 5px 11px; border-radius: 7px"
            @click="sendOverlayMessage"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script>
// composition imports
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from "vue";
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
  launchSupportOverlay,
  hideSupportOverlay,
  syncSupportOverlay,
  sendSupportOverlayChat,
  closeSupportOverlay,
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

    // Suporte CRD floating overlay & live chat state
    const overlaySessionId = ref("");
    const overlayActive = ref(false);
    const overlayDesktopConnected = ref(false);
    const overlayBusy = ref(false);
    const overlaySending = ref(false);
    const showOverlayChat = ref(false);
    const overlayChatInput = ref("");
    const overlayMessages = ref([]);
    const overlayUnreadCount = ref(0);
    const chatScrollRef = ref(null);
    const chatInputRef = ref(null);
    const quickChatReplies = [
      "Olá! Já estou verificando.",
      "Pode testar agora?",
      "Tudo certo! Posso encerrar?",
    ];
    let overlayLastMsgId = 0;
    let overlayLastChatOpenSeq = 0;
    let overlayPollTimer = null;
    let overlaySyncInFlight = false;
    let suppressAutoLaunchUntilDisconnect = false;
    let didCloseOverlayOnExit = false;

    function playChatChime() {
      try {
        if (typeof window === "undefined") return;
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const now = ctx.currentTime;
        [587.33, 880].forEach((freq, idx) => {
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = "sine";
          osc.frequency.setValueAtTime(freq, now + idx * 0.09);
          gain.gain.setValueAtTime(0.0001, now + idx * 0.09);
          gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.09 + 0.015);
          gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.09 + 0.14);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start(now + idx * 0.09);
          osc.stop(now + idx * 0.09 + 0.15);
        });
        setTimeout(() => {
          ctx.close().catch(() => {});
        }, 450);
      } catch {
        // ignore Web Audio restrictions
      }
    }

    function openOverlayChatWithFocus() {
      showOverlayChat.value = true;
      overlayUnreadCount.value = 0;
      scrollOverlayChatBottom();
      nextTick(() => {
        if (chatInputRef.value && typeof chatInputRef.value.focus === "function") {
          chatInputRef.value.focus();
        }
      });
    }

    function stopOverlayPolling() {
      if (overlayPollTimer) {
        clearInterval(overlayPollTimer);
        overlayPollTimer = null;
      }
    }

    function scrollOverlayChatBottom() {
      nextTick(() => {
        const el = chatScrollRef.value;
        if (el) el.scrollTop = el.scrollHeight;
      });
    }

    function appendOverlayMessages(list) {
      if (!Array.isArray(list) || list.length === 0) return;
      let addedUserMsg = false;
      for (const m of list) {
        const id = Number(m?.id || 0);
        if (id > overlayLastMsgId) {
          overlayLastMsgId = id;
          overlayMessages.value.push(m);
          if (m.sender === "user") addedUserMsg = true;
        }
      }
      if (addedUserMsg) {
        playChatChime();
        if (!showOverlayChat.value) {
          openOverlayChatWithFocus();
          notifySuccess(`Nova mensagem no chat Suporte CRD (${agentHostname.value || "usuário"})!`);
        }
      }
      if (showOverlayChat.value) scrollOverlayChatBottom();
    }

    async function runOverlaySyncTick() {
      if (overlaySyncInFlight) return;
      if (agentPlat.value !== "windows") return;
      if (!control.value && !overlayActive.value && !overlaySessionId.value) return;
      if (meshConnected.value === false && !forceShowIframe.value && !overlayActive.value && !overlaySessionId.value) return;
      overlaySyncInFlight = true;
      try {
        const res = await syncSupportOverlay(
          String(params.agent_id),
          overlaySessionId.value,
          overlayLastMsgId,
          {
            auto_launch: !suppressAutoLaunchUntilDisconnect,
            auto_close: true,
          },
        );
        overlayDesktopConnected.value = Boolean(res.desktop_connected);
        if (res.mesh_desktop_authoritative && !res.desktop_connected) {
          suppressAutoLaunchUntilDisconnect = false;
        }
        if (res.status === "disconnected_by_user") {
          overlayActive.value = false;
          overlaySessionId.value = "";
          didCloseOverlayOnExit = true;
          stopOverlayPolling();
          control.value = "";
          meshConnected.value = false;
          forceShowIframe.value = false;
          diagnosticReason.value =
            "Sessão encerrada pelo botão × do atalho Suporte CRD no computador remoto. Clique em 'Testar e Reconectar' para iniciar uma nova sessão.";
          notifyWarning(`Sessão encerrada pelo atalho Suporte CRD em ${agentHostname.value || "computador remoto"}.`);
          return;
        }
        if (res.session_id && (res.status === "active" || res.status === "standby")) {
          if (res.session_id !== overlaySessionId.value) {
            attachSupportSession(res, false);
          } else {
            overlayActive.value = res.status === "active";
            didCloseOverlayOnExit = false;
            appendOverlayMessages(res.messages);
          }
          const seq = Number(res.chat_open_seq || 0);
          if (seq > overlayLastChatOpenSeq) {
            overlayLastChatOpenSeq = seq;
            if (!showOverlayChat.value) {
              playChatChime();
              openOverlayChatWithFocus();
            }
          }
          return;
        }
        if (overlayActive.value) {
          overlayActive.value = false;
        }
      } catch {
        // ignore transient sync errors
      } finally {
        overlaySyncInFlight = false;
      }
    }

    function startOverlayPolling() {
      stopOverlayPolling();
      if (agentPlat.value !== "windows") return;
      overlayPollTimer = setInterval(() => {
        runOverlaySyncTick();
      }, 1000);
    }

    function attachSupportSession(sess, restartTimer = true) {
      if (!sess || !sess.session_id) return;
      overlaySessionId.value = sess.session_id;
      overlayActive.value = sess.status === "active";
      didCloseOverlayOnExit = false;
      overlayMessages.value = [];
      overlayLastMsgId = 0;
      overlayLastChatOpenSeq = Number(sess.chat_open_seq || 0);
      overlayUnreadCount.value = 0;
      if (Array.isArray(sess.messages) && sess.messages.length > 0) {
        appendOverlayMessages(sess.messages);
      }
      if (restartTimer && !overlayPollTimer) {
        startOverlayPolling();
      }
    }

    function toggleOverlayChat() {
      if (showOverlayChat.value) {
        showOverlayChat.value = false;
      } else {
        openOverlayChatWithFocus();
      }
    }

    async function relaunchSupportOverlay() {
      overlayBusy.value = true;
      suppressAutoLaunchUntilDisconnect = false;
      try {
        const res = await launchSupportOverlay(String(params.agent_id), {
          async: false,
          mode: "manual",
          session_id: overlaySessionId.value || undefined,
        });
        if (res.status === "unsupported") {
          notifyWarning(res.message || "Atalho Suporte CRD disponível apenas para Windows.");
          return;
        }
        if (res.session_id && res.session_id === overlaySessionId.value) {
          overlayActive.value = true;
        } else {
          attachSupportSession(res);
        }
        notifySuccess(res.message || "Atalho Suporte CRD exibido no canto da tela do computador!");
      } catch (e) {
        notifyError(e?.response?.data || "Não foi possível exibir o atalho Suporte CRD.");
      } finally {
        overlayBusy.value = false;
      }
    }

    async function dismissSupportOverlay() {
      if (!overlaySessionId.value && !overlayActive.value) return;
      overlayBusy.value = true;
      if (overlayDesktopConnected.value) {
        suppressAutoLaunchUntilDisconnect = true;
      }
      try {
        await hideSupportOverlay(String(params.agent_id), overlaySessionId.value);
        overlayActive.value = false;
        notifySuccess("Atalho Suporte CRD ocultado (voltará instantaneamente ao reconectar).");
      } catch {
        notifyError("Falha ao ocultar o atalho Suporte CRD.");
      } finally {
        overlayBusy.value = false;
      }
    }

    async function sendOverlayMessage() {
      const txt = String(overlayChatInput.value || "").trim();
      if (!txt) return;
      overlaySending.value = true;
      suppressAutoLaunchUntilDisconnect = false;
      try {
        if (!overlaySessionId.value) {
          const launched = await launchSupportOverlay(String(params.agent_id), { async: false, mode: "manual" });
          attachSupportSession(launched);
        }
        const res = await sendSupportOverlayChat(String(params.agent_id), overlaySessionId.value, txt);
        overlayActive.value = true;
        overlayChatInput.value = "";
        if (res.message) {
          appendOverlayMessages([res.message]);
        }
        scrollOverlayChatBottom();
      } catch (e) {
        notifyError(e?.response?.data || "Não foi possível enviar a mensagem no chat.");
      } finally {
        overlaySending.value = false;
      }
    }

    async function sendQuickReply(text) {
      overlayChatInput.value = text;
      await sendOverlayMessage();
    }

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
      stopOverlayPolling();
      if (!didCloseOverlayOnExit && overlaySessionId.value) {
        didCloseOverlayOnExit = true;
        closeSupportOverlay(String(params.agent_id), overlaySessionId.value, true).catch(() => {});
      }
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
        window.addEventListener("beforeunload", handlePageHide);
      }
    });

    onBeforeUnmount(() => {
      if (typeof window !== "undefined") {
        window.removeEventListener("pagehide", handlePageHide);
        window.removeEventListener("beforeunload", handlePageHide);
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
      suppressAutoLaunchUntilDisconnect = false;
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
          forceWake ? { force_wake: 1, overlay: 1 } : { overlay: 1 },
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
        overlayDesktopConnected.value = Boolean(data.desktop_connected);
        meshServiceStatus.value = data.mesh_service_status || "";
        meshPauseMode.value = data.mesh_pause_mode || "";
        meshPauseNote.value = data.mesh_pause_info?.note || "";
        diagnosticReason.value = data.diagnostic_reason || "";
        if (data.support_session && data.support_session.session_id) {
          attachSupportSession(data.support_session);
        } else {
          overlayActive.value = false;
          overlaySessionId.value = "";
        }
        if (agentPlat.value === "windows" && control.value) {
          startOverlayPolling();
        }
        if (forceWake && data.mesh_pause_mode === "permanent") {
          returnToPermanentOnExit.value = true;
          autoPauseOnExit.value = true;
        }
        iframeKey.value += 1;

        useMeta({
          title: `${data.hostname} - ${data.client} - ${data.site} | Suporte CRD`,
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
            const retried = await fetchAgentMeshCentralURLs(params.agent_id, { overlay: 1 });
            if (retried) {
              control.value = retried.control;
              status.value = retried.status;
              natsOnline.value = typeof retried.nats_online === "boolean" ? retried.nats_online : null;
              meshConnected.value = typeof retried.mesh_connected === "boolean" ? retried.mesh_connected : null;
              overlayDesktopConnected.value = Boolean(retried.desktop_connected);
              meshServiceStatus.value = retried.mesh_service_status || "";
              diagnosticReason.value = retried.diagnostic_reason || "";
              if (retried.support_session && retried.support_session.session_id) {
                attachSupportSession(retried.support_session);
              }
              if (agentPlat.value === "windows" && control.value && meshConnected.value !== false) {
                startOverlayPolling();
              }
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
        if (overlaySessionId.value) {
          closeSupportOverlay(String(params.agent_id), overlaySessionId.value, false).catch(() => {});
          overlayActive.value = false;
          overlaySessionId.value = "";
          overlayDesktopConnected.value = false;
          didCloseOverlayOnExit = true;
          stopOverlayPolling();
        }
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
        if (overlaySessionId.value) {
          closeSupportOverlay(String(params.agent_id), overlaySessionId.value, false).catch(() => {});
          overlayActive.value = false;
          overlaySessionId.value = "";
          overlayDesktopConnected.value = false;
          didCloseOverlayOnExit = true;
          stopOverlayPolling();
        }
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
      agentHostname,
      overlayActive,
      overlayDesktopConnected,
      overlayBusy,
      overlaySending,
      showOverlayChat,
      overlayChatInput,
      overlayMessages,
      overlayUnreadCount,
      chatScrollRef,
      chatInputRef,
      quickChatReplies,

      // methods
      getMeshURLs,
      repairMeshCentral,
      restartMeshService,
      connectNativeRDP,
      pauseMeshForBanking,
      pauseMeshPermanent,
      resumeMeshContinuous,
      wakeTemporarilyFromPermanent,
      toggleOverlayChat,
      relaunchSupportOverlay,
      dismissSupportOverlay,
      sendOverlayMessage,
      sendQuickReply,
    };
  },
};
</script>
