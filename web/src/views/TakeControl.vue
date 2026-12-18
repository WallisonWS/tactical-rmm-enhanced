<template>
  <XPRemoteDesktop
    v-if="xpNativeMode"
    :agent-id="String(agentIdParam)"
    :hostname="agentHostname"
    :operating-system="xpOperatingSystem"
    :initial-online="status === 'online'"
  />
  <div v-else ref="takeControlRootRef" style="background: #0b1110">
    <q-bar
      style="flex-wrap: nowrap; overflow-x: auto; overflow-y: hidden; white-space: nowrap; height: 32px; min-height: 32px; padding: 0 6px"
    >
      <span class="text-caption q-mr-xs" style="flex-shrink: 0">
        Status do Agente TRMM:
        <q-badge :color="statusColor" :label="status || '...'" />
      </span>
      <q-badge
        v-if="natsOnline !== null"
        :color="natsOnline ? 'positive' : 'negative'"
        class="q-mr-xs text-caption"
        style="flex-shrink: 0"
        :label="natsOnline ? 'NATS: Online' : 'NATS: Inacessível'"
      />
      <q-badge
        v-if="meshConnected !== null"
        :color="meshPauseMode === 'permanent' && !meshConnected ? 'deep-orange-7' : meshConnected ? 'teal-7' : 'warning'"
        class="q-mr-xs text-caption"
        style="flex-shrink: 0"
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
        class="q-mr-xs"
        size="sm"
        no-caps
        split
        :loading="overlayBusy"
        :style="
          overlayActive
            ? 'background: #283F3B; color: #FFFFFF; border: 1px solid #99DDC8; height: 24px; min-height: 24px; padding: 0 6px; flex-shrink: 0'
            : 'background: #3C504D; color: #FFFFFF; height: 24px; min-height: 24px; padding: 0 6px; flex-shrink: 0'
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
            <q-tooltip>
              {{
                overlayActive
                  ? "Atalho Suporte CRD VISÍVEL na tela do PC remoto"
                  : "Atalho OCULTO no PC remoto (clique na seta para exibir quando quiser)"
              }}
            </q-tooltip>
          </div>
        </template>
        <q-list dense dark style="min-width: 300px; background: #283F3B">
          <q-item style="background: rgba(15, 29, 26, 0.72); border-bottom: 1px solid rgba(153, 221, 200, 0.18)">
            <q-item-section avatar style="min-width: 28px">
              <span
                style="width: 10px; height: 10px; border-radius: 50%; display: inline-block"
                :style="{ background: overlayActive ? '#95BF74' : '#94a3b8' }"
              />
            </q-item-section>
            <q-item-section>
              <q-item-label class="text-weight-bold" style="font-size: 12px; color: #FFFFFF">
                {{ overlayActive ? "Atalho VISÍVEL no PC remoto" : "Atalho OCULTO no PC remoto" }}
              </q-item-label>
              <q-item-label caption style="color: #B6CEC8; font-size: 10.5px">
                {{
                  overlayAutoShowOnConnect
                    ? "Modo automático: abre ao conectar"
                    : "Modo silencioso: só abre se você selecionar"
                }}
              </q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="toggleOverlayChat">
            <q-item-section avatar>
              <q-icon name="forum" style="color: #99DDC8" />
            </q-item-section>
            <q-item-section>
              <q-item-label>{{ showOverlayChat ? "Ocultar Chat ao Vivo" : "Abrir Chat ao Vivo" }}</q-item-label>
              <q-item-label caption style="color: #CFE0DC">Conversar direto com o cliente do outro lado</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="relaunchSupportOverlay">
            <q-item-section avatar>
              <q-icon name="visibility" style="color: #95BF74" />
            </q-item-section>
            <q-item-section>
              <q-item-label class="text-weight-bold" style="color: #DDF3DF">
                {{ overlayActive ? "Reexibir / Trazer Atalho para Frente" : "Exibir Atalho no PC Agora" }}
              </q-item-label>
              <q-item-label caption style="color: #CFE0DC">Mostra o painel Suporte CRD na tela do cliente</q-item-label>
            </q-item-section>
          </q-item>
          <q-item
            clickable
            v-close-popup
            :disable="!overlayActive && !overlaySessionId"
            @click="dismissSupportOverlay"
          >
            <q-item-section avatar>
              <q-icon name="visibility_off" color="red-3" />
            </q-item-section>
            <q-item-section>
              <q-item-label class="text-weight-bold" :style="{ color: overlayActive ? '#fecaca' : '#94a3b8' }">
                Não Exibir / Ocultar Atalho no PC
              </q-item-label>
              <q-item-label caption style="color: #CFE0DC">
                Esconde o painel da máquina (não reabre sozinho)
              </q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item tag="label" clickable @click.stop>
            <q-item-section>
              <q-item-label style="font-size: 12.5px">Exibir atalho automaticamente ao acessar</q-item-label>
              <q-item-label caption style="color: #CFE0DC; font-size: 10.5px">
                {{
                  overlayAutoShowOnConnect
                    ? "Ativado: mostra o painel sempre que conectar"
                    : "Desativado (padrão): só aparece se você clicar acima"
                }}
              </q-item-label>
            </q-item-section>
            <q-item-section side>
              <q-toggle
                :model-value="overlayAutoShowOnConnect"
                dense
                color="light-green-5"
                @update:model-value="toggleOverlayAutoShowOnConnect"
              />
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="toggleOverlayNotifications">
            <q-item-section avatar>
              <q-icon
                :name="overlayNotificationsEnabled ? 'notifications_active' : 'notifications_off'"
                :style="{ color: overlayNotificationsEnabled ? '#95BF74' : '#94a3b8' }"
              />
            </q-item-section>
            <q-item-section>
              <q-item-label>
                {{ overlayNotificationsEnabled ? "Silenciar Notificações" : "Liberar Notificações" }}
              </q-item-label>
              <q-item-label caption style="color: #CFE0DC">
                {{ overlayNotificationsEnabled ? "Alertas e som ativados ao receber msg" : "Alertas e som pausados" }}
              </q-item-label>
            </q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>
      <q-btn
        v-if="agentPlat === 'windows'"
        dense
        unelevated
        round
        size="sm"
        class="q-mr-md"
        :icon="overlayNotificationsEnabled ? 'notifications_active' : 'notifications_off'"
        :style="
          overlayNotificationsEnabled
            ? 'background: #283F3B; color: #95BF74; border: 1px solid #99DDC8; width: 24px; height: 24px; min-height: 24px; min-width: 24px'
            : 'background: #3C504D; color: #94a3b8; width: 24px; height: 24px; min-height: 24px; min-width: 24px'
        "
        @click="toggleOverlayNotifications"
      >
        <q-badge v-if="overlayUnreadCount > 0" color="positive" floating rounded style="font-size: 9px; padding: 1px 4px">
          {{ overlayUnreadCount }}
        </q-badge>
        <q-tooltip>
          {{
            overlayNotificationsEnabled
              ? "Notificações do chat liberadas — clique para fechar/silenciar"
              : "Notificações do chat fechadas — clique para liberar"
          }}
        </q-tooltip>
      </q-btn>
      <q-btn
        dense
        unelevated
        no-caps
        size="sm"
        class="q-mr-sm q-px-sm"
        :style="
          showFileTransfer && !fileTransferMinimized
            ? 'background: #0369a1; color: #FFFFFF; border: 1px solid #99DDC8; height: 24px; min-height: 24px; font-weight: 700; white-space: nowrap'
            : 'background: #0284c7; color: #FFFFFF; height: 24px; min-height: 24px; font-weight: 600; white-space: nowrap'
        "
        @click="toggleFileTransferModal"
      >
        <div class="row items-center no-wrap" style="gap: 5px">
          <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true" style="flex-shrink: 0">
            <path
              d="M9 3h6l4 4v12a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"
              fill="none"
              stroke="#FFFFFF"
              stroke-width="1.9"
            />
            <path d="M15 3v4h4" fill="none" stroke="#FFFFFF" stroke-width="1.9" />
            <circle cx="8.5" cy="15.5" r="5.3" fill="#0f172a" stroke="#FFFFFF" stroke-width="1.1" />
            <path
              d="M5.7 15.5h5.6M9.6 13.5l2 2-2 2M7.4 13.5l-2 2 2 2"
              fill="none"
              stroke="#99DDC8"
              stroke-width="1.45"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          <span>Transferir Arquivos</span>
          <q-badge
            v-if="fileTransferActiveCount > 0"
            color="positive"
            text-color="white"
            rounded
            style="font-size: 9px; padding: 1px 5px"
          >
            {{ fileTransferActiveCount }}
          </q-badge>
        </div>
        <q-tooltip max-width="320px">
          <b>Transferência de Arquivos (Estilo TeamViewer):</b><br />
          Abre janela duplo painel (<b>Computador local ↔ Computador remoto</b>) para enviar e receber arquivos/pastas com fila de trabalho e registro de eventos.
        </q-tooltip>
      </q-btn>
      <q-btn
        v-if="control && (meshConnected !== false || forceShowIframe)"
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
          Trava atalhos do teclado (<b>Win+R, Alt+Tab, Ctrl+T, Ctrl+W, F5, Esc</b>) diretamente na máquina remota para não abrirem no seu computador. Segure <b>ESC</b> por 2s para sair.
        </q-tooltip>
      </q-btn>
      <q-btn-dropdown
        v-if="agentPlat === 'windows' && control && (meshConnected !== false || forceShowIframe)"
        dense
        unelevated
        no-caps
        split
        size="sm"
        class="q-mr-xs"
        icon="keyboard"
        label="Win+R"
        style="background: #334155; color: #FFFFFF; height: 24px; min-height: 24px; padding: 0 6px; flex-shrink: 0; white-space: nowrap"
        @click="sendRemoteCombo('win_r')"
      >
        <q-list dense dark style="min-width: 245px; background: #0f172a">
          <q-item-label header class="text-caption text-teal-3 q-py-xs">
            Enviar atalho direto ao PC remoto (sem abrir no seu)
          </q-item-label>
          <q-item clickable v-close-popup @click="sendRemoteCombo('win_r')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="terminal" color="teal-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + R</q-item-label>
              <q-item-label caption class="text-grey-4">Abrir Executar</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('win_e')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="folder" color="amber-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + E</q-item-label>
              <q-item-label caption class="text-grey-4">Explorador de Arquivos</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('win_d')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="desktop_windows" color="light-blue-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + D</q-item-label>
              <q-item-label caption class="text-grey-4">Mostrar Área de Trabalho</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('win_x')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="build" color="purple-3" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Win + X</q-item-label>
              <q-item-label caption class="text-grey-4">Menu Admin / Gerenciador</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('win')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="apps" color="cyan-3" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Tecla Windows</q-item-label>
              <q-item-label caption class="text-grey-4">Abrir Menu Iniciar</q-item-label>
            </q-item-section>
          </q-item>
          <q-separator dark />
          <q-item clickable v-close-popup @click="sendRemoteCombo('alt_tab')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="tab" color="green-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Alt + Tab</q-item-label>
              <q-item-label caption class="text-grey-4">Alternar janelas no PC remoto</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('ctrl_shift_esc')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="memory" color="orange-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Ctrl + Shift + Esc</q-item-label>
              <q-item-label caption class="text-grey-4">Gerenciador de Tarefas</q-item-label>
            </q-item-section>
          </q-item>
          <q-item clickable v-close-popup @click="sendRemoteCombo('ctrl_alt_del')">
            <q-item-section avatar style="min-width: 30px"><q-icon name="security" color="red-4" size="18px" /></q-item-section>
            <q-item-section>
              <q-item-label>Ctrl + Alt + Del</q-item-label>
              <q-item-label caption class="text-grey-4">Tela de Segurança Windows</q-item-label>
            </q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>
      <q-btn
        class="q-mr-xs"
        color="indigo-6"
        size="sm"
        label="Conectar RDP (.rdp)"
        icon="desktop_windows"
        style="flex-shrink: 0; white-space: nowrap"
        :loading="rdpConnecting"
        @click="connectNativeRDP"
      />
      <q-btn
        class="q-mr-xs"
        color="primary"
        size="sm"
        label="Restart Connection"
        icon="refresh"
        style="flex-shrink: 0; white-space: nowrap"
        @click="restartMeshService"
      />
      <q-checkbox
        v-if="isWorkstation"
        v-model="autoPauseOnExit"
        dense
        dark
        color="teal-4"
        class="q-mr-xs text-caption"
        style="flex-shrink: 0; white-space: nowrap"
        label="Auto-pausar Mesh ao sair"
      >
        <q-tooltip max-width="340px">
          <b>Modo Banco automático ao encerrar:</b><br />
          Quando você fechar esta tela, o serviço <b>Mesh Agent</b> volta para repouso para não ativar bloqueios de bancos (Warsaw / Topaz / GBPlugin). O agente <b>Tactical RMM permanece 100% online</b>.
        </q-tooltip>
      </q-checkbox>
      <q-btn-dropdown
        class="q-mr-xs"
        color="teal-7"
        size="sm"
        label="Modo Banco (Mesh)"
        icon="account_balance"
        style="flex-shrink: 0; white-space: nowrap"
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
        style="flex-shrink: 0; white-space: nowrap"
        @click="repairMeshCentral"
      />
      <q-space />
    </q-bar>
    <div class="q-video relative-position" style="height: calc(100vh - 32px)">
      <iframe
        v-if="control && (meshConnected !== false || forceShowIframe)"
        ref="meshIframeRef"
        :key="iframeKey"
        :src="control"
        tabindex="0"
        allow="clipboard-read; clipboard-write; keyboard-map; keyboard-lock; fullscreen"
        allowfullscreen
        frameborder="0"
        @load="onMeshIframeLoad"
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
            v-if="agentPlat === 'windows' && !natsOnline && meshPauseMode !== 'permanent'"
            style="background: #659B5E; color: #fff; font-weight: 700"
            icon="healing"
            label="Recuperar via Rede (AD / SMB)"
            no-caps
            @click="showAccessShieldModal = true"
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

      <!-- Floating Suporte CRD Live Chat Drawer (docked bottom-left above Mesh footer so it never overlaps remote widget) -->
      <div
        v-if="showOverlayChat && !overlayChatMinimized"
        class="column no-wrap shadow-14"
        style="
          position: fixed;
          left: 16px;
          bottom: 36px;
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
              dense
              flat
              round
              size="xs"
              :icon="overlayNotificationsEnabled ? 'notifications_active' : 'notifications_off'"
              :style="{ color: overlayNotificationsEnabled ? '#95BF74' : '#94a3b8' }"
              @click="toggleOverlayNotifications"
            >
              <q-tooltip>
                {{ overlayNotificationsEnabled ? "Notificações liberadas (clique para silenciar)" : "Notificações fechadas (clique para liberar)" }}
              </q-tooltip>
            </q-btn>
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
            <q-btn
              dense
              flat
              round
              size="xs"
              icon="remove"
              style="color: #99DDC8"
              @click="minimizeOverlayChat"
            >
              <q-tooltip>Minimizar chat</q-tooltip>
            </q-btn>
            <q-btn
              dense
              flat
              round
              size="xs"
              icon="close"
              style="color: #99DDC8"
              @click="closeOverlayChatPanel"
            >
              <q-tooltip>Fechar chat</q-tooltip>
            </q-btn>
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
                {{ msg.sender === "tech" ? `TI (${msg.author})` : msg.author }} • {{ formatChatTime(msg) }}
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

      <!-- Minimized Floating Chat Pill + Instant Incoming Message Notification Card -->
      <div
        v-if="overlayChatMinimized || overlayNotificationPreview"
        class="column items-start"
        style="position: fixed; left: 16px; bottom: 36px; z-index: 3500; gap: 8px; max-width: 340px"
      >
        <!-- Rich Notification Bubble when user sends a message while minimized/closed -->
        <div
          v-if="overlayNotificationPreview"
          class="shadow-12 cursor-pointer"
          style="
            width: 320px;
            border-radius: 11px;
            overflow: hidden;
            border: 1.5px solid #659B5E;
            background: #FFFFFF;
          "
          @click="openOverlayChatWithFocus"
        >
          <div
            class="row items-center justify-between q-px-sm q-py-xs"
            style="background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%); color: #FFFFFF"
          >
            <div class="row items-center no-wrap" style="gap: 6px">
              <span style="width: 8px; height: 8px; border-radius: 50%; background: #95BF74; display: inline-block" />
              <span class="text-caption text-weight-bold" style="color: #99DDC8">
                Nova mensagem • {{ overlayNotificationPreview.author }}
              </span>
            </div>
            <q-btn
              dense
              flat
              round
              size="xs"
              icon="close"
              style="color: #99DDC8"
              @click.stop="overlayNotificationPreview = null"
            />
          </div>
          <div class="q-px-sm q-py-xs row items-center justify-between no-wrap" style="gap: 8px">
            <div style="color: #090C0B; font-size: 12.5px; line-height: 1.3; word-break: break-word">
              {{ overlayNotificationPreview.text }}
            </div>
            <q-btn
              dense
              unelevated
              no-caps
              size="xs"
              label="Responder"
              style="background: #283F3B; color: #FFFFFF; padding: 3px 9px; border-radius: 6px; flex-shrink: 0"
              @click.stop="openOverlayChatWithFocus"
            />
          </div>
        </div>

        <!-- Compact Minimized Pill (with mini bell toggle!) -->
        <div
          v-if="overlayChatMinimized"
          class="row items-center no-wrap shadow-10 cursor-pointer q-pl-sm q-pr-sm q-py-xs"
          style="
            background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%);
            color: #FFFFFF;
            border: 1.5px solid #99DDC8;
            border-radius: 22px;
            gap: 6px;
          "
          @click="openOverlayChatWithFocus"
        >
          <span
            style="width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-left: 4px"
            :style="{ background: overlayUnreadCount > 0 ? '#95BF74' : overlayActive ? '#99DDC8' : '#94a3b8' }"
          />
          <q-icon name="forum" size="15px" style="color: #99DDC8" />
          <span class="text-caption text-weight-bold">Chat Suporte CRD</span>
          <q-badge
            v-if="overlayUnreadCount > 0"
            color="positive"
            text-color="white"
            rounded
            class="text-weight-bold"
          >
            {{ overlayUnreadCount }}
          </q-badge>
          <q-btn
            dense
            flat
            round
            size="xs"
            :icon="overlayNotificationsEnabled ? 'notifications_active' : 'notifications_off'"
            :style="{ color: overlayNotificationsEnabled ? '#95BF74' : '#94a3b8' }"
            @click.stop="toggleOverlayNotifications"
          >
            <q-tooltip>
              {{ overlayNotificationsEnabled ? "Notificações liberadas (clique para silenciar)" : "Notificações fechadas (clique para liberar)" }}
            </q-tooltip>
          </q-btn>
          <q-icon name="expand_less" size="18px" style="color: #99DDC8" />
        </div>
      </div>
    </div>
    <!-- TeamViewer-style Dual-Pane File Transfer Window -->
    <TakeControlFileTransferModal
      v-model="showFileTransfer"
      v-model:minimized="fileTransferMinimized"
      :agent-id="agentIdParam"
      :hostname="agentHostname"
      :platform="agentPlat"
      :mesh-file-url="meshFileUrl"
      @update:active-count="fileTransferActiveCount = $event"
      @update:minimized="onFileTransferMinimized"
      @closed="onFileTransferClosed"
    />
    <!-- Direct LAN AD Recovery & HA Watchdog Modal when NATS is unreachable -->
    <q-dialog v-model="showAccessShieldModal">
      <FleetAccessShieldModal
        :initialAgentId="agentIdParam"
        @close="showAccessShieldModal = false"
        @recovered="onAccessShieldRecovered"
      />
    </q-dialog>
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
import XPRemoteDesktop from "@/components/agents/XPRemoteDesktop.vue";
import FleetAccessShieldModal from "@/components/modals/agents/FleetAccessShieldModal.vue";
import TakeControlFileTransferModal from "@/components/modals/agents/TakeControlFileTransferModal.vue";

export default {
  name: "TakeControl",
  components: { XPRemoteDesktop, FleetAccessShieldModal, TakeControlFileTransferModal },
  setup() {
    // vue router
    const { params } = useRoute();
    const agentIdParam = String(params.agent_id || "");
    const xpNativeMode = ref(false);
    const xpOperatingSystem = ref("");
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
    const chatNotifStorageKey = "suporte_crd_chat_notifications";
    const overlayAutoShowStorageKey = "suporte_crd_overlay_auto_show";
    const readSavedChatNotif = () => {
      try {
        if (typeof window === "undefined") return true;
        const raw = window.localStorage.getItem(chatNotifStorageKey);
        return raw === null ? true : raw === "1";
      } catch {
        return true;
      }
    };
    // Default FALSE: shortcut overlay NEVER pops up on the remote PC when accessing unless the technician explicitly enables it!
    const readSavedOverlayAutoShow = () => {
      try {
        if (typeof window === "undefined") return false;
        return window.localStorage.getItem(overlayAutoShowStorageKey) === "1";
      } catch {
        return false;
      }
    };
    const takeControlRootRef = ref(null);
    const meshIframeRef = ref(null);
    const isFullscreenKeyboardLock = ref(false);
    const overlaySessionId = ref("");
    const overlayActive = ref(false);
    const overlayAutoShowOnConnect = ref(readSavedOverlayAutoShow());
    const overlayDesktopConnected = ref(false);
    const overlayBusy = ref(false);
    const overlaySending = ref(false);
    const showOverlayChat = ref(false);
    const overlayChatMinimized = ref(false);
    const overlayNotificationsEnabled = ref(readSavedChatNotif());
    const overlayNotificationPreview = ref(null);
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
    let overlayNotifTimer = null;
    let overlaySyncInFlight = false;
    let suppressAutoLaunchUntilDisconnect = false;
    let didCloseOverlayOnExit = false;
    let basePageTitle = "";

    function formatChatTime(msg) {
      if (msg && msg.ts_iso) {
        try {
          const d = new Date(msg.ts_iso);
          if (!Number.isNaN(d.getTime())) {
            return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          }
        } catch {
          // fallback to server ts
        }
      }
      return msg?.ts || "";
    }

    function syncUnreadTabTitle() {
      try {
        if (typeof document === "undefined") return;
        if (!basePageTitle && document.title) {
          basePageTitle = document.title.replace(/^\(\d+\)\s*/, "");
        }
        if (overlayUnreadCount.value > 0) {
          document.title = `(${overlayUnreadCount.value}) ${basePageTitle || "Suporte CRD"}`;
        } else if (basePageTitle) {
          document.title = basePageTitle;
        }
      } catch {
        // ignore title errors
      }
    }

    function playChatChime() {
      if (!overlayNotificationsEnabled.value) return;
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

    function toggleOverlayNotifications() {
      const next = !overlayNotificationsEnabled.value;
      overlayNotificationsEnabled.value = next;
      try {
        if (typeof window !== "undefined") {
          window.localStorage.setItem(chatNotifStorageKey, next ? "1" : "0");
          if (next && "Notification" in window && window.Notification.permission === "default") {
            window.Notification.requestPermission().catch(() => {});
          }
        }
      } catch {
        // ignore storage/notification errors
      }
      if (!next) {
        overlayNotificationPreview.value = null;
        if (overlayNotifTimer) {
          clearTimeout(overlayNotifTimer);
          overlayNotifTimer = null;
        }
        notifyWarning("Notificações do chat fechadas/silenciadas (clique no sino para liberar novamente).");
      } else {
        playChatChime();
        notifySuccess("Notificações do chat liberadas!");
      }
    }

    function triggerIncomingUserNotification(author, text, ts) {
      if (!overlayNotificationsEnabled.value) return;
      playChatChime();
      overlayNotificationPreview.value = { author, text, ts };
      if (!showOverlayChat.value) {
        overlayChatMinimized.value = true;
      }
      if (overlayNotifTimer) clearTimeout(overlayNotifTimer);
      overlayNotifTimer = setTimeout(() => {
        overlayNotificationPreview.value = null;
        overlayNotifTimer = null;
      }, 12000);
      try {
        if (
          typeof window !== "undefined" &&
          typeof document !== "undefined" &&
          document.hidden &&
          "Notification" in window &&
          window.Notification.permission === "granted"
        ) {
          const n = new window.Notification(`Suporte CRD — ${author}`, { body: text });
          n.onclick = () => {
            window.focus();
            openOverlayChatWithFocus();
            n.close();
          };
        }
      } catch {
        // ignore native notification errors
      }
    }

    function openOverlayChatWithFocus() {
      showOverlayChat.value = true;
      overlayChatMinimized.value = false;
      overlayNotificationPreview.value = null;
      if (overlayNotifTimer) {
        clearTimeout(overlayNotifTimer);
        overlayNotifTimer = null;
      }
      overlayUnreadCount.value = 0;
      syncUnreadTabTitle();
      scrollOverlayChatBottom();
      nextTick(() => {
        if (chatInputRef.value && typeof chatInputRef.value.focus === "function") {
          chatInputRef.value.focus();
        }
      });
    }

    function getMeshOrigin() {
      try {
        return control.value ? new URL(control.value).origin : "*";
      } catch {
        return "*";
      }
    }

    function focusMeshIframe(notifyChild = true) {
      try {
        const frame = meshIframeRef.value;
        if (!frame) return;
        frame.focus();
        if (notifyChild && frame.contentWindow && control.value) {
          frame.contentWindow.postMessage({ type: "suporte_crd_focus_desk" }, getMeshOrigin());
        }
      } catch {
        // ignore cross-origin focus restrictions
      }
    }

    function sendRemoteCombo(combo) {
      try {
        const frame = meshIframeRef.value;
        if (!frame || !frame.contentWindow || !control.value) return;
        frame.focus();
        frame.contentWindow.postMessage({ type: "suporte_crd_send_combo", combo }, getMeshOrigin());
        setTimeout(() => focusMeshIframe(false), 120);
      } catch {
        notifyError("Não foi possível enviar o atalho ao computador remoto.");
      }
    }

    async function lockKeyboardIfSupported() {
      try {
        if (typeof navigator !== "undefined" && navigator.keyboard && typeof navigator.keyboard.lock === "function") {
          await navigator.keyboard.lock();
        }
      } catch {
        // Keyboard Lock API may be unavailable on non-Chromium browsers
      }
    }

    function unlockKeyboardIfSupported() {
      try {
        if (typeof navigator !== "undefined" && navigator.keyboard && typeof navigator.keyboard.unlock === "function") {
          navigator.keyboard.unlock();
        }
      } catch {
        // ignore unlock errors
      }
    }

    async function toggleTeamViewerFullscreen() {
      try {
        if (typeof document === "undefined") return;
        if (document.fullscreenElement) {
          unlockKeyboardIfSupported();
          await document.exitFullscreen();
          isFullscreenKeyboardLock.value = false;
          return;
        }
        const target = takeControlRootRef.value || document.documentElement;
        if (target && typeof target.requestFullscreen === "function") {
          await target.requestFullscreen();
          await lockKeyboardIfSupported();
          isFullscreenKeyboardLock.value = true;
          notifySuccess("Modo TeamViewer ativo: teclado travado no PC remoto! (Segure ESC 2s para sair)");
          setTimeout(() => focusMeshIframe(true), 120);
        }
      } catch {
        notifyWarning("Seu navegador bloqueou a Tela Cheia. Use o botão Win+R na barra ou clique novamente.");
      }
    }

    function handleWindowBlur() {
      unlockKeyboardIfSupported();
    }

    function handleWindowFocus() {
      if (typeof document !== "undefined" && document.fullscreenElement) {
        lockKeyboardIfSupported();
      }
    }

    function handleFullscreenChange() {
      const inFs = typeof document !== "undefined" && Boolean(document.fullscreenElement);
      isFullscreenKeyboardLock.value = inFs;
      if (inFs) {
        lockKeyboardIfSupported();
        setTimeout(() => focusMeshIframe(true), 100);
      } else {
        unlockKeyboardIfSupported();
      }
    }

    function handleChildMessage(ev) {
      if (!ev || !ev.data || typeof ev.data !== "object") return;
      if (ev.data.type === "suporte_crd_input_disabled") {
        notifyWarning("Marque a caixinha [✓] Entrada no rodapé da tela remota antes de enviar comandos de teclado.");
      } else if (ev.data.type === "suporte_crd_combo_error") {
        const reason = ev.data.reason || "";
        if (reason === "not_connected") {
          notifyWarning("Aguarde a tela remota terminar de conectar antes de enviar atalhos.");
        } else if (reason === "no_controller") {
          notifyError("Não foi possível localizar o controlador de teclado do MeshCentral nesta sessão.");
        } else {
          notifyError("Falha ao enviar o atalho ao computador remoto.");
        }
      }
    }

    function onMeshIframeLoad() {
      setTimeout(() => {
        if (!showOverlayChat.value || overlayChatMinimized.value) {
          focusMeshIframe(true);
        }
      }, 400);
    }

    function toggleOverlayAutoShowOnConnect(nextVal) {
      const enabled = Boolean(nextVal);
      overlayAutoShowOnConnect.value = enabled;
      try {
        if (typeof window !== "undefined") {
          window.localStorage.setItem(overlayAutoShowStorageKey, enabled ? "1" : "0");
        }
      } catch {
        // ignore storage errors
      }
      if (enabled) {
        suppressAutoLaunchUntilDisconnect = false;
        notifySuccess("Atalho Suporte CRD ativado para aparecer automaticamente ao conectar.");
        if (!overlayActive.value && agentPlat.value === "windows" && control.value) {
          relaunchSupportOverlay();
        }
      } else {
        suppressAutoLaunchUntilDisconnect = true;
        notifyWarning("Modo silencioso ativado: o atalho só aparecerá no PC quando você clicar em 'Exibir Atalho no PC Agora'.");
      }
    }

    function minimizeOverlayChat() {
      showOverlayChat.value = true;
      overlayChatMinimized.value = true;
      overlayNotificationPreview.value = null;
      nextTick(() => focusMeshIframe(true));
    }

    function closeOverlayChatPanel() {
      showOverlayChat.value = false;
      overlayChatMinimized.value = false;
      overlayNotificationPreview.value = null;
      nextTick(() => focusMeshIframe(true));
    }

    function stopOverlayPolling() {
      if (overlayPollTimer) {
        clearInterval(overlayPollTimer);
        overlayPollTimer = null;
      }
      if (overlayNotifTimer) {
        clearTimeout(overlayNotifTimer);
        overlayNotifTimer = null;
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
      let lastUserMsg = null;
      for (const m of list) {
        const id = Number(m?.id || 0);
        if (id > overlayLastMsgId) {
          overlayLastMsgId = id;
          overlayMessages.value.push(m);
          if (m.sender === "user") lastUserMsg = m;
        }
      }
      const isExpanded = showOverlayChat.value && !overlayChatMinimized.value;
      if (lastUserMsg) {
        if (isExpanded) {
          playChatChime();
          scrollOverlayChatBottom();
        } else {
          overlayUnreadCount.value += 1;
          syncUnreadTabTitle();
          triggerIncomingUserNotification(
            lastUserMsg.author || agentHostname.value || "Usuário",
            lastUserMsg.text || "",
            formatChatTime(lastUserMsg),
          );
        }
      } else if (isExpanded) {
        scrollOverlayChatBottom();
      }
    }

    async function runOverlaySyncTick() {
      if (overlaySyncInFlight) return;
      if (agentPlat.value !== "windows") return;
      // Do not poll or auto-spawn the overlay when silent mode is active and no session was explicitly opened
      if (!overlayAutoShowOnConnect.value && !overlayActive.value && !overlaySessionId.value) return;
      if (!control.value && !overlayActive.value && !overlaySessionId.value) return;
      if (meshConnected.value === false && !forceShowIframe.value && !overlayActive.value && !overlaySessionId.value) return;
      overlaySyncInFlight = true;
      try {
        const res = await syncSupportOverlay(
          String(params.agent_id),
          overlaySessionId.value,
          overlayLastMsgId,
          {
            auto_launch: overlayAutoShowOnConnect.value && !suppressAutoLaunchUntilDisconnect,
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
          const hadMessagesBefore = overlayLastMsgId;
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
            const noNewUserMsgJustHandled = overlayLastMsgId === hadMessagesBefore;
            if (!showOverlayChat.value && !overlayChatMinimized.value) {
              if (overlayNotificationsEnabled.value) {
                playChatChime();
                openOverlayChatWithFocus();
              } else {
                overlayChatMinimized.value = true;
              }
            } else if (overlayChatMinimized.value && noNewUserMsgJustHandled && overlayNotificationsEnabled.value) {
              triggerIncomingUserNotification(
                agentHostname.value || "Usuário",
                "Abriu o chat Suporte CRD e aguarda contato.",
                new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
              );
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
      syncUnreadTabTitle();
      if (Array.isArray(sess.messages) && sess.messages.length > 0) {
        appendOverlayMessages(sess.messages);
      }
      if (restartTimer && !overlayPollTimer) {
        startOverlayPolling();
      }
    }

    function toggleOverlayChat() {
      if (showOverlayChat.value && !overlayChatMinimized.value) {
        minimizeOverlayChat();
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
      suppressAutoLaunchUntilDisconnect = true;
      try {
        await hideSupportOverlay(String(params.agent_id), overlaySessionId.value);
        overlayActive.value = false;
        notifySuccess("Atalho Suporte CRD ocultado na máquina (só reaparecerá se você escolher exibir).");
      } catch {
        notifyError("Falha ao ocultar o atalho Suporte CRD.");
      } finally {
        overlayBusy.value = false;
        nextTick(() => focusMeshIframe(true));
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
        window.addEventListener("message", handleChildMessage);
        window.addEventListener("blur", handleWindowBlur);
        window.addEventListener("focus", handleWindowFocus);
      }
      if (typeof document !== "undefined") {
        document.addEventListener("fullscreenchange", handleFullscreenChange);
      }
    });

    onBeforeUnmount(() => {
      unlockKeyboardIfSupported();
      if (typeof window !== "undefined") {
        window.removeEventListener("pagehide", handlePageHide);
        window.removeEventListener("beforeunload", handlePageHide);
        window.removeEventListener("message", handleChildMessage);
        window.removeEventListener("blur", handleWindowBlur);
        window.removeEventListener("focus", handleWindowFocus);
      }
      if (typeof document !== "undefined") {
        document.removeEventListener("fullscreenchange", handleFullscreenChange);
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
    const meshFileUrl = ref("");
    const showFileTransfer = ref(false);
    const fileTransferMinimized = ref(false);
    const fileTransferActiveCount = ref(0);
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
    const showAccessShieldModal = ref(false);
    const iframeKey = ref(0);
    let autoRepairTried = false;
    let autoAdRecoverTried = false;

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
        const wantOverlayParam = overlayAutoShowOnConnect.value ? 1 : 0;
        const data = await fetchAgentMeshCentralURLs(
          params.agent_id,
          forceWake ? { force_wake: 1, overlay: wantOverlayParam } : { overlay: wantOverlayParam },
        );
        if (!data) {
          diagnosticReason.value = "Falha ao consultar o servidor Tactical RMM / MeshCentral.";
          meshConnected.value = false;
          return;
        }
        if (data.xp_native) {
          xpNativeMode.value = true;
          xpOperatingSystem.value = data.operating_system || "Microsoft Windows XP";
          agentHostname.value = data.hostname || "";
          status.value = data.status;
          useMeta({
            title: `${data.hostname} - ${data.client} - ${data.site} (XP) | Suporte CRD`,
          });
          return;
        }
        xpNativeMode.value = false;
        control.value = data.control;
        meshFileUrl.value = data.file || "";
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
        basePageTitle = `${data.hostname} - ${data.client} - ${data.site} | Suporte CRD`;

        // If NATS is offline on Windows and AD Autopilot is configured, auto-recover over LAN AD with zero clicks!
        if (
          data.plat === "windows" &&
          data.nats_online === false &&
          data.mesh_connected === false &&
          data.mesh_pause_mode !== "permanent" &&
          data.ad_autopilot_ready &&
          !autoAdRecoverTried
        ) {
          autoAdRecoverTried = true;
          $q.loading.show({
            message: "Agente offline no NATS — reativando automaticamente via Rede AD (SMB/WinRM)...",
          });
          try {
            const recMsg = await sendAgentRecoverMesh(params.agent_id);
            notifySuccess(typeof recMsg === "string" ? recMsg : "Agente reativado via Rede AD! Reconectando...");
            await new Promise((resolve) => setTimeout(resolve, 9000));
            const retriedAd = await fetchAgentMeshCentralURLs(params.agent_id, {
              overlay: overlayAutoShowOnConnect.value ? 1 : 0,
            });
            if (retriedAd) {
              control.value = retriedAd.control;
              meshFileUrl.value = retriedAd.file || meshFileUrl.value;
              status.value = retriedAd.status;
              natsOnline.value = typeof retriedAd.nats_online === "boolean" ? retriedAd.nats_online : null;
              meshConnected.value = typeof retriedAd.mesh_connected === "boolean" ? retriedAd.mesh_connected : null;
              overlayDesktopConnected.value = Boolean(retriedAd.desktop_connected);
              meshServiceStatus.value = retriedAd.mesh_service_status || "";
              diagnosticReason.value = retriedAd.diagnostic_reason || "";
              if (retriedAd.support_session && retriedAd.support_session.session_id) {
                attachSupportSession(retriedAd.support_session);
              }
              if (agentPlat.value === "windows" && control.value && meshConnected.value !== false) {
                startOverlayPolling();
              }
              iframeKey.value += 1;
            }
          } catch (adErr) {
            console.warn("Auto LAN AD recovery failed:", adErr);
          }
        }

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
            const retried = await fetchAgentMeshCentralURLs(params.agent_id, {
              overlay: overlayAutoShowOnConnect.value ? 1 : 0,
            });
            if (retried) {
              control.value = retried.control;
              meshFileUrl.value = retried.file || meshFileUrl.value;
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

    async function toggleFileTransferModal() {
      if (showFileTransfer.value && !fileTransferMinimized.value) {
        fileTransferMinimized.value = true;
        nextTick(() => focusMeshIframe(true));
        return;
      }
      unlockKeyboardIfSupported();
      try {
        if (typeof document !== "undefined" && document.fullscreenElement) {
          await document.exitFullscreen();
          isFullscreenKeyboardLock.value = false;
        }
      } catch {
        // ignore fullscreen exit errors
      }
      showFileTransfer.value = true;
      fileTransferMinimized.value = false;
    }

    function onFileTransferClosed() {
      nextTick(() => focusMeshIframe(true));
    }

    function onFileTransferMinimized(isMin) {
      if (isMin) {
        nextTick(() => focusMeshIframe(true));
      }
    }

    function onAccessShieldRecovered() {
      showAccessShieldModal.value = false;
      setTimeout(() => {
        getMeshURLs();
      }, 3000);
    }

    return {
      // reactive data
      agentIdParam,
      xpNativeMode,
      xpOperatingSystem,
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
      showAccessShieldModal,
      showFileTransfer,
      fileTransferMinimized,
      fileTransferActiveCount,
      meshFileUrl,
      iframeKey,
      agentPlat,
      agentHostname,
      takeControlRootRef,
      meshIframeRef,
      isFullscreenKeyboardLock,
      overlayActive,
      overlayAutoShowOnConnect,
      overlayDesktopConnected,
      overlayBusy,
      overlaySending,
      showOverlayChat,
      overlayChatMinimized,
      overlayNotificationsEnabled,
      overlayNotificationPreview,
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
      onAccessShieldRecovered,
      toggleFileTransferModal,
      onFileTransferMinimized,
      onFileTransferClosed,
      toggleOverlayChat,
      openOverlayChatWithFocus,
      minimizeOverlayChat,
      closeOverlayChatPanel,
      toggleOverlayNotifications,
      toggleOverlayAutoShowOnConnect,
      focusMeshIframe,
      sendRemoteCombo,
      toggleTeamViewerFullscreen,
      onMeshIframeLoad,
      formatChatTime,
      relaunchSupportOverlay,
      dismissSupportOverlay,
      sendOverlayMessage,
      sendQuickReply,
    };
  },
};
</script>
