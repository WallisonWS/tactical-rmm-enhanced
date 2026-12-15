<template>
  <div
    ref="containerRef"
    class="column no-wrap"
    style="background: #0b1110; color: #f8fafc; width: 100vw; height: 100vh; overflow: hidden"
  >
    <!-- Top Control Bar (CRD Palette — parity with TakeControl.vue / TeamViewer) -->
    <q-bar
      class="q-px-sm"
      style="background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%); color: #FFFFFF; height: 34px"
    >
      <span class="text-caption q-mr-sm">
        Agente XP:
        <q-badge :color="isOnline ? 'positive' : 'warning'" :label="isOnline ? 'Online' : 'Offline'" />
      </span>
      <q-badge
        class="q-mr-sm text-caption"
        style="background: #1B3C33; color: #99DDC8; border: 1px solid #4A7E6E"
        :label="`${hostname || 'Windows XP'} • Nativo GDI / TLS 1.2`"
      />

      <q-btn
        dense
        unelevated
        no-caps
        size="sm"
        class="q-mr-sm q-px-sm"
        :icon="connected ? 'link_off' : 'desktop_windows'"
        :label="connected ? 'Desconectar' : 'Conectar'"
        :loading="connecting"
        :style="
          connected
            ? 'background: #C83E3E; color: #FFFFFF; height: 24px'
            : 'background: #659B5E; color: #FFFFFF; height: 24px'
        "
        @click="connected ? disconnect() : connect()"
      />

      <q-btn-dropdown
        dense
        unelevated
        no-caps
        size="sm"
        class="q-mr-sm"
        icon="tune"
        :label="`Qualidade: ${qualityLabel}`"
        style="background: #3C504D; color: #FFFFFF; height: 24px"
      >
        <q-list dense dark style="background: #1E332F; min-width: 230px">
          <q-item clickable v-close-popup @click="setQuality(45, 1024)">
            <q-item-section>Turbo / Ultra Fluido (45% • 1024px)</q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="setQuality(55, 1280)">
            <q-item-section>Fluido / Recomendado (55% • 1280px)</q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="setQuality(82, 1600)">
            <q-item-section>Alta Nitidez (82% • 1600px)</q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>

      <q-checkbox
        v-if="connected"
        v-model="allowInput"
        dense
        dark
        size="xs"
        color="teal-4"
        class="q-mr-sm text-caption text-weight-medium"
        label="Entrada"
        @update:model-value="onAllowInputToggle"
      >
        <q-tooltip>
          <b>{{ allowInput ? "Entrada Liberada" : "Modo Somente Visualização" }}</b><br />
          Marcado: mouse, scroll e teclado controlam o Windows XP.<br />
          Desmarcado: apenas observa sem risco de clicar ou digitar.
        </q-tooltip>
      </q-checkbox>

      <q-space />

      <!-- Modo TeamViewer (Fullscreen + Keyboard Lock) -->
      <q-btn
        v-if="connected"
        dense
        unelevated
        no-caps
        size="sm"
        class="q-mr-sm q-px-sm"
        :icon="isFullscreenKeyboardLock ? 'fullscreen_exit' : 'fullscreen'"
        :label="isFullscreenKeyboardLock ? 'Sair Tela Cheia (Teclado Travado)' : 'Modo TeamViewer (Teclado)'"
        :style="
          isFullscreenKeyboardLock
            ? 'background: #16a34a; color: #FFFFFF; height: 24px; min-height: 24px; font-weight: 700'
            : 'background: #0f766e; color: #FFFFFF; height: 24px; min-height: 24px; font-weight: 600'
        "
        @click="toggleTeamViewerFullscreen"
      >
        <q-tooltip max-width="340px">
          <b>Modo TeamViewer (Tela Cheia + Trava de Teclado):</b><br />
          Envia <b>Win+R, Alt+Tab, Ctrl+T, Ctrl+W, F5, Esc</b> direto para o Windows XP sem abrir no seu computador.
          Segure <b>ESC</b> por 2s para sair.
        </q-tooltip>
      </q-btn>

      <!-- Win+R Split Dropdown (identical to TakeControl.vue) -->
      <q-btn-dropdown
        v-if="connected"
        dense
        unelevated
        no-caps
        split
        size="sm"
        class="q-mr-sm"
        icon="keyboard"
        label="Win+R"
        style="background: #334155; color: #FFFFFF; height: 24px; min-height: 24px; padding: 0 6px"
        @click="sendSpecial('win_r')"
      >
        <q-list dense dark style="min-width: 265px; background: #0f172a">
          <q-item-label header class="text-caption text-teal-3 q-py-xs">
            Enviar atalho direto ao Windows XP (sem abrir no seu PC)
          </q-item-label>
          <q-item clickable v-close-popup @click="sendSpecial('win_r')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="terminal" color="teal-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + R</q-item-label>
              <q-item-label caption class="text-grey-4">Abrir Executar</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendSpecial('win_e')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="folder" color="amber-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + E</q-item-label>
              <q-item-label caption class="text-grey-4">Meu Computador / Explorador</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendSpecial('win_d')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="desktop_windows" color="light-blue-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + D</q-item-label>
              <q-item-label caption class="text-grey-4">Mostrar Área de Trabalho</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendSpecial('win')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="apps" color="cyan-3" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Tecla Windows</q-item-label>
              <q-item-label caption class="text-grey-4">Abrir Menu Iniciar</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="sendSpecial('alt_tab')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="tab" color="teal-2" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Alt + Tab</q-item-label>
              <q-item-label caption class="text-grey-4">Alternar Janelas no XP</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendSpecial('alt_f4')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="close" color="red-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Alt + F4</q-item-label>
              <q-item-label caption class="text-grey-4">Fechar Janela Ativa</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendSpecial('taskmgr')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="memory" color="orange-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Gerenciador de Tarefas</q-item-label>
              <q-item-label caption class="text-grey-4">Abrir TaskMgr (Ctrl+Shift+Esc)</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="pasteLocalClipboardToXP">
            <q-item-section avatar style="min-width: 30px"><q-icon name="content_paste" color="green-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Colar do Meu PC</q-item-label>
              <q-item-label caption class="text-grey-4">Digita sua área de transferência no XP</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="showTypeDialog = true">
            <q-item-section avatar style="min-width: 30px"><q-icon name="text_fields" color="indigo-3" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Enviar Texto / Senha</q-item-label>
              <q-item-label caption class="text-grey-4">Janela para digitar texto longo ou com acentos</q-item-label>
            </q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>

      <q-btn
        v-if="connected"
        dense
        flat
        no-caps
        size="sm"
        icon="photo_camera"
        label="Print"
        style="color: #99DDC8"
        @click="downloadScreenshot"
      />
      <q-btn
        dense
        unelevated
        no-caps
        size="sm"
        icon="terminal"
        label="CMD XP"
        class="q-ml-xs q-px-sm"
        style="background: #3C504D; color: #99DDC8; height: 24px"
        @click="toggleCmdDrawer"
      />
    </q-bar>

    <!-- Main Viewport -->
    <div
      ref="viewportRef"
      class="col relative-position flex flex-center"
      style="overflow: hidden; background: #090C0B; width: 100%; height: calc(100vh - 34px)"
      @mousedown="onViewportBackgroundMouseDown"
    >
      <canvas
        v-show="connected && hasFrame"
        ref="canvasRef"
        tabindex="0"
        :style="canvasDisplayStyle"
        @mousemove="onMouseMove"
        @mousedown.stop="onMouseDown"
        @mouseup="onMouseUp"
        @dblclick="onDoubleClick"
        @contextmenu.prevent
        @wheel.prevent.stop="onWheel"
        @focus="onCanvasFocus"
        @blur="onCanvasBlur"
      />

      <!-- Disconnected / Waiting Placeholder -->
      <div
        v-if="!connected || !hasFrame"
        class="column flex-center text-center q-pa-lg"
        style="max-width: 520px"
      >
        <q-icon
          :name="connected ? 'sync' : 'desktop_windows'"
          size="60px"
          style="color: #99DDC8"
          class="q-mb-md"
        />
        <div class="text-h6 text-weight-bold q-mb-xs">
          {{
            connected
              ? `Aguardando imagem de ${hostname}...`
              : `Controle Remoto Windows XP — ${hostname}`
          }}
        </div>
        <div class="text-body2 q-mb-md" style="color: #B4C8C2">
          {{
            connected
              ? "Conectado via TLS 1.2 nativo. O primeiro quadro aparecerá em até 2 segundos."
              : `${operatingSystem || "Microsoft Windows XP"} • Clique em Conectar para visualizar e controlar mouse, scroll, teclado e terminal CMD.`
          }}
        </div>
        <div class="row q-gutter-sm justify-center">
          <q-btn
            v-if="!connected"
            unelevated
            no-caps
            icon="play_arrow"
            label="Conectar Agora"
            :loading="connecting"
            style="background: #659B5E; color: #FFFFFF; padding: 6px 18px; border-radius: 8px"
            @click="connect"
          />
          <q-btn
            outline
            no-caps
            icon="terminal"
            label="Abrir Terminal CMD"
            style="color: #99DDC8; border-color: #99DDC8"
            @click="showCmdDrawer = true"
          />
        </div>
      </div>

      <!-- Status Pill bottom-right -->
      <div
        v-if="connected && hasFrame"
        style="
          position: absolute;
          right: 12px;
          bottom: 10px;
          background: rgba(20, 36, 33, 0.88);
          border: 1px solid #4A7E6E;
          color: #99DDC8;
          padding: 3px 10px;
          border-radius: 14px;
          font-size: 11px;
          pointer-events: none;
        "
      >
        {{ screenWidth }}×{{ screenHeight }} • Frame #{{ frameSeq }} •
        <span :style="{ color: !allowInput ? '#fbbf24' : canvasFocused ? '#86efac' : '#cbd5e1', fontWeight: 700 }">
          {{
            !allowInput
              ? "Somente Visualização"
              : canvasFocused
                ? "Teclado e Scroll: Ativos no XP"
                : "Clique na tela XP para digitar"
          }}
        </span>
      </div>

      <!-- Slide-up Remote CMD Drawer -->
      <div
        v-if="showCmdDrawer"
        class="column no-wrap shadow-14"
        style="
          position: absolute;
          left: 14px;
          bottom: 14px;
          width: 560px;
          max-width: 92vw;
          max-height: 360px;
          z-index: 30;
          border-radius: 10px;
          overflow: hidden;
          border: 1px solid #99DDC8;
          background: #101716;
        "
        @mousedown.stop
      >
        <div
          class="row items-center justify-between q-px-sm q-py-xs"
          style="background: #1E332F; color: #FFFFFF"
        >
          <div class="row items-center no-wrap" style="gap: 6px">
            <q-icon name="terminal" size="16px" style="color: #99DDC8" />
            <span class="text-caption text-weight-bold">Terminal CMD Remoto — {{ hostname }} (Windows XP)</span>
          </div>
          <q-btn dense flat round size="xs" icon="close" style="color: #99DDC8" @click="showCmdDrawer = false" />
        </div>
        <div
          ref="cmdScrollRef"
          class="col q-pa-sm"
          style="
            font-family: Consolas, monospace;
            font-size: 11.5px;
            color: #d1fae5;
            background: #090C0B;
            overflow-y: auto;
            min-height: 180px;
            max-height: 240px;
            white-space: pre-wrap;
            word-break: break-word;
          "
        >
          <div v-if="cmdLogs.length === 0" style="color: #6b877f">
            Digite qualquer comando Windows XP (ex.: ipconfig /all, tasklist, systeminfo, dir C:\).
          </div>
          <div v-for="(entry, idx) in cmdLogs" :key="idx" class="q-mb-sm">
            <div style="color: #99DDC8; font-weight: bold">&gt; {{ entry.cmd }}</div>
            <div v-if="entry.stdout" style="color: #e2e8f0">{{ entry.stdout }}</div>
            <div v-if="entry.stderr" style="color: #fca5a5">{{ entry.stderr }}</div>
          </div>
        </div>
        <div class="row items-center no-wrap q-pa-xs" style="background: #162220; gap: 6px">
          <q-input
            v-model="cmdInput"
            dense
            dark
            outlined
            placeholder="Digite um comando CMD..."
            class="col"
            @keyup.enter="runRemoteCmd"
          />
          <q-btn
            dense
            unelevated
            no-caps
            icon="play_arrow"
            label="Executar"
            :loading="cmdRunning"
            style="background: #659B5E; color: #FFFFFF; padding: 4px 12px"
            @click="runRemoteCmd"
          />
        </div>
      </div>
    </div>

    <!-- Send Text Dialog (full Unicode / accents) -->
    <q-dialog v-model="showTypeDialog">
      <q-card style="min-width: 380px">
        <q-card-section class="q-pb-xs">
          <div class="text-subtitle1 text-weight-bold">Enviar Texto para {{ hostname }}</div>
          <div class="text-caption text-grey-6">
            Digita o texto diretamente onde o cursor estiver no Windows XP (com suporte a acentos e símbolos).
          </div>
        </q-card-section>
        <q-card-section>
          <q-input
            v-model="typeTextVal"
            outlined
            dense
            autofocus
            placeholder="Digite ou cole o texto aqui..."
            @keyup.enter="submitSendText"
          />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn unelevated no-caps label="Digitar no XP" style="background: #283F3B; color: #FFFFFF" @click="submitSendText" />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { fetchXPRemoteFrame, xpRemoteAction, type XPRemoteEvent } from "@/api/enhanced";
import { notifyError, notifySuccess, notifyWarning } from "@/utils/notify";

const props = defineProps<{
  agentId: string;
  hostname: string;
  operatingSystem?: string;
  initialOnline?: boolean;
}>();

const containerRef = ref<HTMLElement | null>(null);
const viewportRef = ref<HTMLElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);
const cmdScrollRef = ref<HTMLElement | null>(null);
const vpWidth = ref(typeof window !== "undefined" ? window.innerWidth : 1280);
const vpHeight = ref(typeof window !== "undefined" ? Math.max(300, window.innerHeight - 34) : 768);

const isOnline = ref(Boolean(props.initialOnline));
const connected = ref(false);
const connecting = ref(false);
const hasFrame = ref(false);
const frameSeq = ref(0);
const screenWidth = ref(1024);
const screenHeight = ref(768);
const quality = ref(55);
const maxWidth = ref(1280);

const allowInput = ref(true);
const canvasFocused = ref(false);
const isFullscreenKeyboardLock = ref(false);

const showTypeDialog = ref(false);
const typeTextVal = ref("");
const showCmdDrawer = ref(false);
const cmdInput = ref("");
const cmdRunning = ref(false);
const cmdLogs = ref<Array<{ cmd: string; stdout: string; stderr: string }>>([]);

let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
let frameLoopActive = false;
let pendingInputs: XPRemoteEvent[] = [];
let inputFlushTimer: ReturnType<typeof setTimeout> | null = null;
let inputInFlight = false;
let lastMoveTs = 0;

const qualityLabel = computed(() => {
  if (quality.value <= 48) return "Turbo";
  if (quality.value >= 75) return "Alta";
  return "Fluido";
});

const canvasDisplayStyle = computed(() => {
  const sw = Math.max(1, screenWidth.value || 1024);
  const sh = Math.max(1, screenHeight.value || 768);
  const availW = Math.max(320, vpWidth.value - 12);
  const availH = Math.max(240, vpHeight.value - 12);
  const scale = Math.min(availW / sw, availH / sh);
  return {
    width: `${Math.max(1, Math.round(sw * scale))}px`,
    height: `${Math.max(1, Math.round(sh * scale))}px`,
    outline: "none",
    cursor: allowInput.value ? "default" : "not-allowed",
    border: allowInput.value && canvasFocused.value ? "1px solid rgba(153, 221, 200, 0.55)" : "1px solid transparent",
    boxShadow: "0 8px 32px rgba(0, 0, 0, 0.55)",
    display: "block",
  };
});

function updateViewportSize() {
  if (viewportRef.value) {
    vpWidth.value = viewportRef.value.clientWidth || window.innerWidth;
    vpHeight.value = viewportRef.value.clientHeight || Math.max(300, window.innerHeight - 34);
  } else if (typeof window !== "undefined") {
    vpWidth.value = window.innerWidth;
    vpHeight.value = Math.max(300, window.innerHeight - 34);
  }
}

function focusRemoteCanvas() {
  if (!connected.value || !allowInput.value || showTypeDialog.value || showCmdDrawer.value) return;
  canvasFocused.value = true;
  nextTick(() => {
    canvasRef.value?.focus({ preventScroll: true });
  });
}

function releaseRemoteKeyboard(sendRelease = true) {
  if (canvasFocused.value) {
    canvasFocused.value = false;
    if (sendRelease && connected.value) {
      queueInput({ type: "special", special: "release_modifiers" }, true);
    }
  }
}

function onCanvasFocus() {
  if (connected.value && allowInput.value && !showTypeDialog.value && !showCmdDrawer.value) {
    canvasFocused.value = true;
  }
}

function onCanvasBlur() {
  releaseRemoteKeyboard(true);
}

function onViewportBackgroundMouseDown() {
  // Clicking outside the remote XP screen releases keyboard back to local PC (TeamViewer style)
  releaseRemoteKeyboard(true);
}

function onAllowInputToggle(enabled: boolean) {
  if (!enabled) {
    releaseRemoteKeyboard(true);
  } else {
    focusRemoteCanvas();
  }
}

function toggleCmdDrawer() {
  showCmdDrawer.value = !showCmdDrawer.value;
  if (showCmdDrawer.value) {
    releaseRemoteKeyboard(true);
  } else {
    focusRemoteCanvas();
  }
}

function isLocalEditableTarget(target: EventTarget | null): boolean {
  if (!target || !(target instanceof HTMLElement)) return false;
  if (target === canvasRef.value) return false;
  const tag = target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  return Boolean(target.isContentEditable);
}

// Strict serialized FIFO input queue: eliminates parallel HTTP race conditions and dropped keys/scrolls!
function queueInput(ev: XPRemoteEvent, immediate = false) {
  if (!connected.value) return;

  const last = pendingInputs.length > 0 ? pendingInputs[pendingInputs.length - 1] : null;
  if (ev.type === "move" && last && last.type === "move") {
    pendingInputs[pendingInputs.length - 1] = ev;
  } else if (ev.type === "wheel" && last && last.type === "wheel") {
    // Accumulate rapid scroll wheel ticks cleanly without flooding HTTP
    last.x = ev.x;
    last.y = ev.y;
    last.delta_y = Math.round((last.delta_y || 0) + (ev.delta_y || 0));
  } else if (ev.type === "text" && last && last.type === "text" && (last.text?.length || 0) < 32) {
    // Coalesce rapid consecutive typed characters into one ordered text event
    last.text = (last.text || "") + (ev.text || "");
  } else {
    pendingInputs.push(ev);
  }

  if (immediate && !inputInFlight) {
    if (inputFlushTimer) {
      clearTimeout(inputFlushTimer);
      inputFlushTimer = null;
    }
    flushInputs();
    return;
  }
  if (!inputFlushTimer && !inputInFlight) {
    inputFlushTimer = setTimeout(() => {
      inputFlushTimer = null;
      flushInputs();
    }, 12);
  }
}

async function flushInputs() {
  if (inputInFlight || pendingInputs.length === 0) return;
  inputInFlight = true;
  try {
    while (pendingInputs.length > 0 && connected.value) {
      const batch = pendingInputs.splice(0, 40);
      try {
        await xpRemoteAction(props.agentId, { action: "input", events: batch });
      } catch {
        // ignore transient network errors
        break;
      }
    }
  } finally {
    inputInFlight = false;
    if (pendingInputs.length > 0 && connected.value && !inputFlushTimer) {
      inputFlushTimer = setTimeout(() => {
        inputFlushTimer = null;
        flushInputs();
      }, 12);
    }
  }
}

function normalizedCoords(e: MouseEvent): { x: number; y: number } {
  const c = canvasRef.value;
  if (!c) return { x: 0, y: 0 };
  const rect = c.getBoundingClientRect();
  const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
  const y = Math.max(0, Math.min(1, (e.clientY - rect.top) / Math.max(1, rect.height)));
  return { x, y };
}

function mouseBtnName(btn: number): "left" | "right" | "middle" {
  if (btn === 2) return "right";
  if (btn === 1) return "middle";
  return "left";
}

function onMouseMove(e: MouseEvent) {
  if (!connected.value || !allowInput.value) return;
  const now = Date.now();
  if (now - lastMoveTs < 28) return;
  lastMoveTs = now;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "move", x, y });
}

function onMouseDown(e: MouseEvent) {
  if (!connected.value || !allowInput.value) return;
  focusRemoteCanvas();
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "mousedown", x, y, button: mouseBtnName(e.button) }, true);
}

function onMouseUp(e: MouseEvent) {
  if (!connected.value || !allowInput.value) return;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "mouseup", x, y, button: mouseBtnName(e.button) }, true);
}

function onDoubleClick(e: MouseEvent) {
  if (!connected.value || !allowInput.value) return;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "dblclick", x, y }, true);
}

function onWheel(e: WheelEvent) {
  if (!connected.value || !allowInput.value) return;
  e.preventDefault();
  e.stopPropagation();
  const { x, y } = normalizedCoords(e);
  // Normalize deltaMode (0=pixels, 1=lines, 2=pages) and always send an integer delta_y!
  let rawDelta = e.deltaY;
  if (e.deltaMode === 1) rawDelta *= 40;
  else if (e.deltaMode === 2) rawDelta *= 300;
  if (!rawDelta) return;
  const intDelta = rawDelta > 0 ? Math.max(100, Math.round(rawDelta)) : Math.min(-100, Math.round(rawDelta));
  queueInput({ type: "wheel", x, y, delta_y: intDelta }, true);
}

const SPECIAL_VK_MAP: Record<string, number> = {
  Backspace: 0x08,
  Tab: 0x09,
  Enter: 0x0d,
  Pause: 0x13,
  Escape: 0x1b,
  " ": 0x20,
  PageUp: 0x21,
  PageDown: 0x22,
  End: 0x23,
  Home: 0x24,
  ArrowLeft: 0x25,
  ArrowUp: 0x26,
  ArrowRight: 0x27,
  ArrowDown: 0x28,
  PrintScreen: 0x2c,
  Insert: 0x2d,
  Delete: 0x2e,
  ContextMenu: 0x5d,
  F1: 0x70,
  F2: 0x71,
  F3: 0x72,
  F4: 0x73,
  F5: 0x74,
  F6: 0x75,
  F7: 0x76,
  F8: 0x77,
  F9: 0x78,
  F10: 0x79,
  F11: 0x7a,
  F12: 0x7b,
};

const MODIFIER_KEYS = new Set(["Shift", "Control", "Alt", "AltGraph", "Meta", "CapsLock", "NumLock", "ScrollLock"]);

function resolveComboVK(e: KeyboardEvent): number {
  const sp = SPECIAL_VK_MAP[e.key];
  if (sp) return sp;
  if (e.code) {
    if (/^Key[A-Z]$/.test(e.code)) return e.code.charCodeAt(3);
    if (/^Digit[0-9]$/.test(e.code)) return e.code.charCodeAt(5);
  }
  if (e.key && e.key.length === 1) {
    const ch = e.key.toUpperCase().charCodeAt(0);
    if ((ch >= 0x30 && ch <= 0x39) || (ch >= 0x41 && ch <= 0x5a)) return ch;
  }
  return 0;
}

function shouldHandleRemoteKeyboard(e: KeyboardEvent): boolean {
  if (!connected.value || !allowInput.value) return false;
  if (showTypeDialog.value || showCmdDrawer.value) return false;
  if (isLocalEditableTarget(e.target)) return false;
  return canvasFocused.value || isFullscreenKeyboardLock.value;
}

function onWindowKeyDown(e: KeyboardEvent) {
  if (!shouldHandleRemoteKeyboard(e)) return;

  // Ignore IME/dead-key prefix (e.g. pressing ´ or ~ on PT-BR ABNT2); the composed char arrives on next keydown!
  if (e.key === "Dead" || e.key === "Process" || e.isComposing) return;

  // Bare modifier keys: let combos handle them atomically so modifiers can NEVER stick on XP
  if (MODIFIER_KEYS.has(e.key)) {
    if (e.key === "Alt" || e.key === "Meta") {
      e.preventDefault();
    }
    return;
  }

  e.preventDefault();
  e.stopPropagation();

  const lowerKey = e.key.toLowerCase();

  // TeamViewer / Windows Meta shortcuts (work natively when Modo TeamViewer Fullscreen Keyboard Lock is active)
  if (e.metaKey) {
    if (lowerKey === "r") {
      sendSpecial("win_r");
      return;
    }
    if (lowerKey === "e") {
      sendSpecial("win_e");
      return;
    }
    if (lowerKey === "d") {
      sendSpecial("win_d");
      return;
    }
    if (lowerKey === "x") {
      sendSpecial("win_x");
      return;
    }
    const mvk = resolveComboVK(e);
    if (mvk) {
      queueInput({ type: "combo", vk: mvk, meta: true, shift: e.shiftKey, ctrl: e.ctrlKey, alt: e.altKey }, true);
    }
    return;
  }

  // PT-BR ABNT2 AltGr printable symbols (e.g. AltGr+Q = '/', AltGr+W = '?', AltGr+E = '°', AltGr+] = 'º')
  const isAltGrPrintable =
    e.key.length === 1 &&
    (e.getModifierState?.("AltGraph") || (e.ctrlKey && e.altKey && !/^[a-zA-Z]$/.test(e.key)));
  if (isAltGrPrintable) {
    queueInput({ type: "text", text: e.key }, true);
    return;
  }

  // Dedicated high-frequency Windows shortcuts
  if (e.ctrlKey && e.shiftKey && e.key === "Escape") {
    sendSpecial("taskmgr");
    return;
  }
  if (e.altKey && !e.ctrlKey && e.key === "F4") {
    sendSpecial("alt_f4");
    return;
  }
  if (e.altKey && !e.ctrlKey && e.key === "Tab") {
    sendSpecial("alt_tab");
    return;
  }

  // Ctrl / Alt combos (Ctrl+C, Ctrl+V, Ctrl+A, Ctrl+Z, Ctrl+X, Ctrl+S, Ctrl+F, Ctrl+Arrow, Alt+letter, etc.)
  if (e.ctrlKey || e.altKey) {
    const cvk = resolveComboVK(e);
    if (cvk) {
      queueInput(
        { type: "combo", vk: cvk, ctrl: e.ctrlKey, alt: e.altKey, shift: e.shiftKey },
        true,
      );
    }
    return;
  }

  // Special / Navigation / Function keys (with optional Shift for selection: Shift+Arrow, Shift+Home, Shift+Tab)
  const spVk = SPECIAL_VK_MAP[e.key];
  if (spVk) {
    if (e.shiftKey && e.key !== " ") {
      queueInput({ type: "combo", vk: spVk, shift: true }, true);
    } else {
      queueInput({ type: "keydown", vk: spVk }, true);
    }
    return;
  }

  // Any printable character (letters, digits, punctuation, Portuguese accents á/é/í/ó/ú/ã/õ/ç/â/ê/ô)
  if (e.key.length === 1) {
    queueInput({ type: "text", text: e.key }, true);
  }
}

function onWindowKeyUp(e: KeyboardEvent) {
  if (!shouldHandleRemoteKeyboard(e)) return;
  if (MODIFIER_KEYS.has(e.key) || e.key === "Dead" || e.key === "Process") return;
  if (e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;

  const spVk = SPECIAL_VK_MAP[e.key];
  if (spVk) {
    e.preventDefault();
    e.stopPropagation();
    queueInput({ type: "keyup", vk: spVk }, true);
  }
}

function sendSpecial(
  special:
    | "win"
    | "win_r"
    | "win_e"
    | "win_d"
    | "win_x"
    | "win_l"
    | "alt_tab"
    | "alt_f4"
    | "taskmgr"
    | "ctrl_shift_esc"
    | "ctrl_esc"
    | "release_modifiers",
) {
  if (!allowInput.value && special !== "release_modifiers") {
    notifyWarning("Marque [✓] Entrada na barra superior para enviar comandos ao Windows XP.");
    return;
  }
  queueInput({ type: "special", special }, true);
  if (special !== "release_modifiers") {
    focusRemoteCanvas();
  }
}

async function pasteLocalClipboardToXP() {
  if (!allowInput.value) {
    notifyWarning("Marque [✓] Entrada na barra superior antes de colar no Windows XP.");
    return;
  }
  try {
    const txt = await navigator.clipboard.readText();
    if (!txt) {
      notifyWarning("Sua área de transferência está vazia.");
      return;
    }
    queueInput({ type: "text", text: txt.slice(0, 2000) }, true);
    focusRemoteCanvas();
    notifySuccess("Texto enviado para o Windows XP!");
  } catch {
    showTypeDialog.value = true;
  }
}

function submitSendText() {
  const txt = typeTextVal.value;
  if (!txt) return;
  queueInput({ type: "text", text: txt }, true);
  typeTextVal.value = "";
  showTypeDialog.value = false;
  focusRemoteCanvas();
}

function setQuality(q: number, mw: number) {
  quality.value = q;
  maxWidth.value = mw;
  if (connected.value) {
    xpRemoteAction(props.agentId, { action: "heartbeat", quality: q, max_width: mw }).catch(() => {});
  }
  focusRemoteCanvas();
}

async function toggleTeamViewerFullscreen() {
  const el = containerRef.value;
  if (!el) return;
  const navKb = (navigator as unknown as { keyboard?: { lock?: (keys?: string[]) => Promise<void>; unlock?: () => void } }).keyboard;
  if (document.fullscreenElement) {
    try {
      navKb?.unlock?.();
    } catch {
      // ignore
    }
    await document.exitFullscreen().catch(() => {});
    return;
  }
  try {
    await el.requestFullscreen();
    if (navKb && typeof navKb.lock === "function") {
      await navKb
        .lock([
          "MetaLeft",
          "MetaRight",
          "AltLeft",
          "AltRight",
          "Tab",
          "Escape",
          "KeyR",
          "KeyE",
          "KeyD",
          "KeyW",
          "KeyT",
          "KeyN",
          "F5",
        ])
        .catch(() => {});
    }
    focusRemoteCanvas();
  } catch {
    notifyWarning("Não foi possível ativar o Modo Tela Cheia no navegador.");
  }
}

function handleFullscreenChange() {
  const active = Boolean(document.fullscreenElement);
  isFullscreenKeyboardLock.value = active;
  if (!active) {
    const navKb = (navigator as unknown as { keyboard?: { unlock?: () => void } }).keyboard;
    try {
      navKb?.unlock?.();
    } catch {
      // ignore
    }
  } else {
    focusRemoteCanvas();
  }
  updateViewportSize();
}

async function drawBlobToCanvas(blob: Blob) {
  const canvas = canvasRef.value;
  if (!canvas) return;
  const ctx = canvas.getContext("2d", { alpha: false });
  if (!ctx) return;

  const wasFirstFrame = !hasFrame.value;

  if (typeof createImageBitmap === "function") {
    let bmp: ImageBitmap | null = null;
    try {
      bmp = await createImageBitmap(blob);
      if (canvas.width !== bmp.width || canvas.height !== bmp.height) {
        canvas.width = bmp.width;
        canvas.height = bmp.height;
      }
      ctx.drawImage(bmp, 0, 0);
      hasFrame.value = true;
      if (wasFirstFrame && allowInput.value) focusRemoteCanvas();
      return;
    } catch {
      // fallback below
    } finally {
      bmp?.close();
    }
  }

  const url = URL.createObjectURL(blob);
  try {
    await new Promise<void>((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        if (canvas.width !== img.naturalWidth || canvas.height !== img.naturalHeight) {
          canvas.width = img.naturalWidth;
          canvas.height = img.naturalHeight;
        }
        ctx.drawImage(img, 0, 0);
        hasFrame.value = true;
        if (wasFirstFrame && allowInput.value) focusRemoteCanvas();
        resolve();
      };
      img.onerror = reject;
      img.src = url;
    });
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function runFrameLoop() {
  frameLoopActive = true;
  while (frameLoopActive && connected.value) {
    let gotNewFrame = false;
    try {
      const res = await fetchXPRemoteFrame(props.agentId, frameSeq.value);
      if (!frameLoopActive || !connected.value) break;
      if (res.status === 200 && res.blob) {
        gotNewFrame = true;
        frameSeq.value = res.seq;
        if (res.width > 0) screenWidth.value = res.width;
        if (res.height > 0) screenHeight.value = res.height;
        await drawBlobToCanvas(res.blob);
      }
    } catch {
      // ignore transient poll errors
    }
    await new Promise((r) => setTimeout(r, gotNewFrame ? 20 : 50));
  }
}

async function connect() {
  connecting.value = true;
  try {
    const res = await xpRemoteAction(props.agentId, {
      action: "connect",
      quality: quality.value,
      max_width: maxWidth.value,
    });
    connected.value = true;
    isOnline.value = Boolean(res.online ?? true);
    frameSeq.value = 0;
    hasFrame.value = false;

    if (heartbeatTimer) clearInterval(heartbeatTimer);
    heartbeatTimer = setInterval(async () => {
      if (!connected.value) return;
      try {
        const hb = await xpRemoteAction(props.agentId, {
          action: "heartbeat",
          quality: quality.value,
          max_width: maxWidth.value,
        });
        isOnline.value = Boolean(hb.online ?? true);
      } catch {
        // ignore transient hb errors
      }
    }, 5000);

    runFrameLoop();
  } catch {
    notifyError("Não foi possível iniciar o controle remoto Windows XP.");
  } finally {
    connecting.value = false;
  }
}

async function disconnect(keepalive = false) {
  frameLoopActive = false;
  connected.value = false;
  hasFrame.value = false;
  canvasFocused.value = false;
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
  if (inputFlushTimer) {
    clearTimeout(inputFlushTimer);
    inputFlushTimer = null;
  }
  pendingInputs = [];
  try {
    await xpRemoteAction(props.agentId, { action: "disconnect" }, keepalive);
  } catch {
    // ignore
  }
}

function downloadScreenshot() {
  const c = canvasRef.value;
  if (!c) return;
  const url = c.toDataURL("image/png");
  const a = document.createElement("a");
  a.href = url;
  a.download = `Captura_${props.hostname || "WinXP"}_${Date.now()}.png`;
  a.click();
  notifySuccess("Captura de tela salva!");
}

async function runRemoteCmd() {
  const cmd = cmdInput.value.trim();
  if (!cmd) return;
  cmdRunning.value = true;
  try {
    const q = await xpRemoteAction(props.agentId, { action: "run_cmd", command: cmd });
    const cmdId = String(q.cmd_id || "");
    cmdInput.value = "";
    const deadline = Date.now() + 35000;
    while (Date.now() < deadline) {
      await new Promise((r) => setTimeout(r, 850));
      const st = await xpRemoteAction(props.agentId, { action: "cmd_status", cmd_id: cmdId });
      if (st.done) {
        cmdLogs.value.push({
          cmd,
          stdout: String(st.stdout || ""),
          stderr: String(st.stderr || ""),
        });
        nextTick(() => {
          if (cmdScrollRef.value) cmdScrollRef.value.scrollTop = cmdScrollRef.value.scrollHeight;
        });
        return;
      }
    }
    cmdLogs.value.push({ cmd, stdout: "", stderr: "Timeout aguardando resposta do agente Windows XP." });
  } catch {
    notifyError("Erro ao executar comando CMD no Windows XP.");
  } finally {
    cmdRunning.value = false;
  }
}

function handleWindowBlur() {
  releaseRemoteKeyboard(true);
}

function handleVisibilityChange() {
  if (document.hidden) {
    releaseRemoteKeyboard(true);
  }
}

function handleUnload() {
  if (connected.value) {
    disconnect(true);
  }
}

onMounted(() => {
  updateViewportSize();
  window.addEventListener("resize", updateViewportSize);
  window.addEventListener("keydown", onWindowKeyDown, true);
  window.addEventListener("keyup", onWindowKeyUp, true);
  window.addEventListener("blur", handleWindowBlur);
  document.addEventListener("visibilitychange", handleVisibilityChange);
  document.addEventListener("fullscreenchange", handleFullscreenChange);
  window.addEventListener("pagehide", handleUnload);
  window.addEventListener("beforeunload", handleUnload);
  if (props.initialOnline) {
    connect();
  }
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", updateViewportSize);
  window.removeEventListener("keydown", onWindowKeyDown, true);
  window.removeEventListener("keyup", onWindowKeyUp, true);
  window.removeEventListener("blur", handleWindowBlur);
  document.removeEventListener("visibilitychange", handleVisibilityChange);
  document.removeEventListener("fullscreenchange", handleFullscreenChange);
  window.removeEventListener("pagehide", handleUnload);
  window.removeEventListener("beforeunload", handleUnload);
  handleUnload();
});
</script>
