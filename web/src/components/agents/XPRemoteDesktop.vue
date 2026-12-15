<template>
  <div
    ref="containerRef"
    class="column no-wrap"
    style="background: #0b1110; color: #f8fafc; width: 100vw; height: 100vh; overflow: hidden"
  >
    <!-- Top Control Bar (CRD Palette) -->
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
        <q-list dense dark style="background: #1E332F; min-width: 210px">
          <q-item clickable v-close-popup @click="setQuality(42, 1024)">
            <q-item-section>Turbo / Ultra Fluido (42% • 1024px)</q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="setQuality(58, 1280)">
            <q-item-section>Equilibrado (58% • 1280px)</q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="setQuality(82, 1600)">
            <q-item-section>Alta Nitidez (82% • 1600px)</q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>

      <q-space />

      <q-btn
        v-if="connected"
        dense
        flat
        no-caps
        size="sm"
        icon="apps"
        label="Iniciar"
        style="color: #99DDC8"
        @click="sendSpecial('win')"
      >
        <q-tooltip>Enviar tecla Menu Iniciar (Win)</q-tooltip>
      </q-btn>
      <q-btn
        v-if="connected"
        dense
        flat
        no-caps
        size="sm"
        icon="tab"
        label="Alt+Tab"
        style="color: #99DDC8"
        @click="sendSpecial('alt_tab')"
      />
      <q-btn
        v-if="connected"
        dense
        flat
        no-caps
        size="sm"
        icon="memory"
        label="TaskMgr"
        style="color: #99DDC8"
        @click="sendSpecial('taskmgr')"
      >
        <q-tooltip>Abrir Gerenciador de Tarefas no XP</q-tooltip>
      </q-btn>
      <q-btn
        v-if="connected"
        dense
        flat
        no-caps
        size="sm"
        icon="keyboard"
        label="Enviar Texto"
        style="color: #99DDC8"
        @click="showTypeDialog = true"
      >
        <q-tooltip>Digitar texto ou senha com acentos no XP</q-tooltip>
      </q-btn>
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
        class="q-ml-xs q-mr-xs q-px-sm"
        style="background: #3C504D; color: #99DDC8; height: 24px"
        @click="showCmdDrawer = !showCmdDrawer"
      />
      <q-btn
        dense
        flat
        round
        size="sm"
        icon="fullscreen"
        style="color: #99DDC8"
        @click="toggleFullscreen"
      >
        <q-tooltip>Tela Cheia</q-tooltip>
      </q-btn>
    </q-bar>

    <!-- Main Viewport -->
    <div
      ref="viewportRef"
      class="col relative-position flex flex-center"
      style="overflow: hidden; background: #090C0B; width: 100%; height: calc(100vh - 34px)"
    >
      <canvas
        v-show="connected && hasFrame"
        ref="canvasRef"
        tabindex="0"
        :style="canvasDisplayStyle"
        @mousemove="onMouseMove"
        @mousedown="onMouseDown"
        @mouseup="onMouseUp"
        @dblclick="onDoubleClick"
        @contextmenu.prevent
        @wheel.prevent="onWheel"
        @keydown="onKeyDown"
        @keyup="onKeyUp"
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
              : `${operatingSystem || "Microsoft Windows XP"} • Clique em Conectar para visualizar e controlar mouse, teclado e terminal CMD.`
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
          background: rgba(30, 51, 47, 0.85);
          border: 1px solid #4A7E6E;
          color: #99DDC8;
          padding: 3px 10px;
          border-radius: 14px;
          font-size: 11px;
          pointer-events: none;
        "
      >
        {{ screenWidth }}×{{ screenHeight }} • Frame #{{ frameSeq }} • Clique na tela para digitar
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
      <q-card style="min-width: 360px">
        <q-card-section class="q-pb-xs">
          <div class="text-subtitle1 text-weight-bold">Enviar Texto para {{ hostname }}</div>
          <div class="text-caption text-grey-6">Digita o texto diretamente onde o cursor estiver no Windows XP (com suporte a acentos).</div>
        </q-card-section>
        <q-card-section>
          <q-input v-model="typeTextVal" outlined dense autofocus placeholder="Digite ou cole o texto aqui..." @keyup.enter="submitSendText" />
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
import { notifyError, notifySuccess } from "@/utils/notify";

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
const quality = ref(62);
const maxWidth = ref(1280);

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
let lastMoveTs = 0;

const qualityLabel = computed(() => {
  if (quality.value <= 48) return "Turbo";
  if (quality.value >= 75) return "Alta";
  return "Equilibrado";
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
    cursor: "default",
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

function queueInput(ev: XPRemoteEvent, immediate = false) {
  if (!connected.value) return;
  // Coalesce consecutive mouse moves so cursor never lags behind on Windows XP
  if (ev.type === "move" && pendingInputs.length > 0 && pendingInputs[pendingInputs.length - 1].type === "move") {
    pendingInputs[pendingInputs.length - 1] = ev;
  } else {
    pendingInputs.push(ev);
  }
  if (immediate) {
    flushInputs();
    return;
  }
  if (!inputFlushTimer) {
    inputFlushTimer = setTimeout(() => {
      inputFlushTimer = null;
      flushInputs();
    }, 22);
  }
}

async function flushInputs() {
  if (pendingInputs.length === 0) return;
  const batch = pendingInputs.splice(0, pendingInputs.length);
  try {
    await xpRemoteAction(props.agentId, { action: "input", events: batch });
  } catch {
    // ignore transient input errors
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
  if (!connected.value) return;
  const now = Date.now();
  if (now - lastMoveTs < 35) return;
  lastMoveTs = now;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "move", x, y });
}

function onMouseDown(e: MouseEvent) {
  if (!connected.value) return;
  canvasRef.value?.focus();
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "mousedown", x, y, button: mouseBtnName(e.button) }, true);
}

function onMouseUp(e: MouseEvent) {
  if (!connected.value) return;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "mouseup", x, y, button: mouseBtnName(e.button) }, true);
}

function onDoubleClick(e: MouseEvent) {
  if (!connected.value) return;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "dblclick", x, y }, true);
}

function onWheel(e: WheelEvent) {
  if (!connected.value) return;
  const { x, y } = normalizedCoords(e);
  queueInput({ type: "wheel", x, y, delta_y: e.deltaY }, true);
}

const SPECIAL_VK_MAP: Record<string, number> = {
  Backspace: 0x08,
  Tab: 0x09,
  Enter: 0x0d,
  Shift: 0x10,
  Control: 0x11,
  Alt: 0x12,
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
  Insert: 0x2d,
  Delete: 0x2e,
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

function onKeyDown(e: KeyboardEvent) {
  if (!connected.value || showTypeDialog.value) return;
  e.preventDefault();

  // Ctrl/Alt combos (e.g. Ctrl+C, Ctrl+V, Ctrl+A) -> use VK
  if ((e.ctrlKey || e.altKey) && e.key.length === 1) {
    const code = e.key.toUpperCase().charCodeAt(0);
    if (code >= 0x30 && code <= 0x5a) {
      queueInput({ type: "keydown", vk: code }, true);
      return;
    }
  }

  const vk = SPECIAL_VK_MAP[e.key];
  if (vk) {
    queueInput({ type: "keydown", vk }, true);
    return;
  }

  // Printable Unicode character (including Portuguese accents ç, ã, é, ô)
  if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) {
    queueInput({ type: "text", text: e.key }, true);
  }
}

function onKeyUp(e: KeyboardEvent) {
  if (!connected.value || showTypeDialog.value) return;
  e.preventDefault();
  if ((e.ctrlKey || e.altKey) && e.key.length === 1) {
    const code = e.key.toUpperCase().charCodeAt(0);
    if (code >= 0x30 && code <= 0x5a) {
      queueInput({ type: "keyup", vk: code }, true);
      return;
    }
  }
  const vk = SPECIAL_VK_MAP[e.key];
  if (vk) {
    queueInput({ type: "keyup", vk }, true);
  }
}

function sendSpecial(special: "win" | "alt_tab" | "taskmgr" | "ctrl_esc") {
  queueInput({ type: "special", special }, true);
}

function submitSendText() {
  const txt = typeTextVal.value;
  if (!txt) return;
  queueInput({ type: "text", text: txt }, true);
  typeTextVal.value = "";
  showTypeDialog.value = false;
}

function setQuality(q: number, mw: number) {
  quality.value = q;
  maxWidth.value = mw;
  if (connected.value) {
    xpRemoteAction(props.agentId, { action: "heartbeat", quality: q, max_width: mw }).catch(() => {});
  }
}

async function drawBlobToCanvas(blob: Blob) {
  const canvas = canvasRef.value;
  if (!canvas) return;
  const ctx = canvas.getContext("2d", { alpha: false });
  if (!ctx) return;

  // Prefer hardware-accelerated off-thread createImageBitmap when available (smoother & faster than Image())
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
      return;
    } catch {
      // fallback to HTMLImageElement below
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
    // Adaptive interval: ultra-fast 25ms when actively streaming changes, 65ms when screen is idle
    await new Promise((r) => setTimeout(r, gotNewFrame ? 25 : 65));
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

function toggleFullscreen() {
  const el = containerRef.value;
  if (!el) return;
  if (document.fullscreenElement) {
    document.exitFullscreen().catch(() => {});
  } else {
    el.requestFullscreen?.().catch(() => {});
  }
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

function handleUnload() {
  if (connected.value) {
    disconnect(true);
  }
}

onMounted(() => {
  updateViewportSize();
  window.addEventListener("resize", updateViewportSize);
  document.addEventListener("fullscreenchange", updateViewportSize);
  window.addEventListener("pagehide", handleUnload);
  window.addEventListener("beforeunload", handleUnload);
  if (props.initialOnline) {
    connect();
  }
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", updateViewportSize);
  document.removeEventListener("fullscreenchange", updateViewportSize);
  window.removeEventListener("pagehide", handleUnload);
  window.removeEventListener("beforeunload", handleUnload);
  handleUnload();
});
</script>
