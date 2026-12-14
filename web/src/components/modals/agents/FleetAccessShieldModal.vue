<template>
  <q-card
    class="trmm-shield-card column no-wrap"
    :class="$q.dark.isActive ? 'trmm-shield-card--dark' : 'trmm-shield-card--light'"
  >
    <!-- Executive Corporate Header (Suporte CRD Palette) -->
    <div class="trmm-shield-header row items-center justify-between q-px-md q-py-sm wrap">
      <div class="row items-center no-wrap" style="gap: 10px; min-width: 0">
        <div class="trmm-shield-hdr-badge">
          <q-icon name="verified_user" size="22px" style="color: #99DDC8" />
        </div>
        <div style="min-width: 0">
          <div class="row items-center no-wrap" style="gap: 8px">
            <span class="text-subtitle1 text-weight-bold text-white ellipsis">
              Blindagem &amp; Recuperação de Sinal (NATS + Mesh)
            </span>
            <q-chip
              v-if="report"
              dense
              square
              size="sm"
              class="q-ma-none text-weight-bold"
              :style="
                report.mesh_reachable
                  ? 'background: rgba(153, 221, 200, 0.16); color: #99DDC8; border: 1px solid rgba(153, 221, 200, 0.35)'
                  : 'background: rgba(239, 68, 68, 0.22); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.45)'
              "
            >
              {{ report.mesh_reachable ? "MeshCentral Online" : "MeshCentral Inacessível" }}
            </q-chip>
          </div>
          <div class="text-caption ellipsis" style="color: rgba(255, 255, 255, 0.72)">
            Diagnostica bloqueios, recupera máquinas vermelhas (Overdue) via Rede AD e instala Watchdog HA de 5 min em toda a frota
          </div>
        </div>
      </div>

      <div class="row items-center no-wrap" style="gap: 6px">
        <q-btn
          dense
          outline
          no-caps
          size="sm"
          style="color: #99DDC8; border-color: rgba(153, 221, 200, 0.45)"
          icon="tune"
          label="Aplicar NATS HA"
          :loading="natsReloading"
          @click="onReloadNatsHA"
        >
          <q-tooltip>Aplica keepalive ping 30s, max_pings_out 5 e write_deadline 15s no servidor NATS</q-tooltip>
        </q-btn>

        <q-btn
          dense
          unelevated
          no-caps
          size="sm"
          style="background: #659B5E; color: #fff; font-weight: 600"
          icon="refresh"
          label="Atualizar Status"
          :loading="loading"
          @click="loadReport"
        />

        <q-btn dense flat round icon="close" color="white" @click="$emit('close')" />
      </div>
    </div>

    <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%); flex: 0 0 auto" />

    <!-- Loading -->
    <div v-if="loading && !report" class="col flex flex-center column q-pa-xl">
      <q-spinner-orbit style="color: #659B5E" size="56px" />
      <div class="text-subtitle1 q-mt-md text-weight-medium">
        Auditando sinal NATS + MeshCentral em tempo real...
      </div>
    </div>

    <!-- Error -->
    <div v-else-if="errorMsg && !report" class="col flex flex-center column q-pa-xl">
      <q-icon name="error_outline" color="negative" size="52px" />
      <div class="text-subtitle1 text-negative q-mt-sm text-center">{{ errorMsg }}</div>
      <q-btn
        class="q-mt-md"
        unelevated
        no-caps
        style="background: #659B5E; color: #fff"
        icon="refresh"
        label="Tentar Novamente"
        @click="loadReport"
      />
    </div>

    <template v-else-if="report">
      <!-- KPI Strip + Filter Controls -->
      <div
        class="q-px-md q-pt-sm q-pb-xs"
        :class="$q.dark.isActive ? 'trmm-shield-controls--dark' : 'trmm-shield-controls--light'"
        style="flex: 0 0 auto"
      >
        <div class="row q-col-gutter-xs q-mb-sm">
          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active': viewFilter === 'all' }]"
              @click="viewFilter = 'all'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">TOTAL NA FROTA</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold">{{ report.counts.total }}</span>
                <span class="text-caption text-grey-5">{{ report.counts.online }} online</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active': viewFilter === 'healthy' }]"
              @click="viewFilter = 'healthy'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">NATS + MESH OK</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold" style="color: #95BF74">{{ report.counts.healthy_both }}</span>
                <span class="text-caption" style="color: #659B5E">verdes</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active-red': viewFilter === 'overdue' }]"
              @click="viewFilter = 'overdue'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">VERMELHOS (OVERDUE)</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold text-red-4">{{ report.counts.overdue }}</span>
                <span class="text-caption text-red-3">recuperar AD</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active-amber': viewFilter === 'offline' }]"
              @click="viewFilter = 'offline'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">OFFLINE (AMARELO)</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold text-amber-4">{{ report.counts.offline }}</span>
                <span class="text-caption text-grey-5">desconectados</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active-amber': viewFilter === 'mesh_down' }]"
              @click="viewFilter = 'mesh_down'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">ONLINE SEM MESH</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold text-orange-4">{{ report.counts.mesh_disconnected_online }}</span>
                <span class="text-caption text-orange-3">religar agora</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-shield-kpi cursor-pointer"
              :class="[kpiCardClass, { 'trmm-shield-kpi--active': viewFilter === 'mesh_up_overdue' }]"
              @click="viewFilter = 'mesh_up_overdue'"
            >
              <div class="text-caption text-grey-5" style="font-size: 10px; font-weight: 700">RECUPERÁVEIS VIA MESH</div>
              <div class="row items-baseline justify-between">
                <span class="text-h6 text-weight-bold" style="color: #99DDC8">{{ report.counts.mesh_recoverable_overdue }}</span>
                <span class="text-caption text-grey-5">1 clique</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Zero-Touch 5-Minute Autopilot Banner -->
        <div
          class="row items-center justify-between wrap q-px-sm q-py-xs q-mb-sm"
          style="border-radius: 8px; gap: 8px"
          :style="
            report.autopilot?.ad_configured && report.autopilot?.enabled
              ? 'background: rgba(101, 155, 94, 0.16); border: 1px solid rgba(153, 221, 200, 0.38)'
              : 'background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.4)'
          "
        >
          <div class="row items-center wrap" style="gap: 8px">
            <q-icon
              :name="report.autopilot?.ad_configured && report.autopilot?.enabled ? 'smart_toy' : 'bolt'"
              size="20px"
              :style="report.autopilot?.ad_configured && report.autopilot?.enabled ? 'color: #99DDC8' : 'color: #fbbf24'"
            />
            <div class="text-caption" style="line-height: 1.35">
              <b>Piloto Automático 5 min:</b>
              <span style="color: #95BF74; font-weight: 700"> Online + Mesh ATIVO</span>
              ({{ report.autopilot?.shielded_count ?? 0 }}/{{ report.counts.total }} com Watchdog HA)
              <span
                v-if="meshDisabledProtectedCount > 0"
                class="q-ml-xs q-px-xs"
                style="background: rgba(234, 88, 12, 0.25); color: #fdba74; border: 1px solid rgba(251, 146, 60, 0.5); border-radius: 4px; font-weight: 700"
              >
                &#128737; {{ meshDisabledProtectedCount }} "Mesh Desativado" (Bancos) 100% protegidas (NUNCA religa Mesh)
              </span>
              &bull;
              <template v-if="report.autopilot?.ad_configured && report.autopilot?.enabled">
                <span style="color: #99DDC8; font-weight: 700">
                  Auto-Cura de Vermelhos (AD) ATIVA ({{ report.autopilot.ad_username }})
                </span>
                <span v-if="report.autopilot.last_run" class="text-grey-4">
                  &bull; Último ciclo: {{ formatBrDateTime(report.autopilot.last_run) }}
                </span>
              </template>
              <template v-else>
                <span class="text-amber-3 text-weight-bold">
                  Salve 1x sua conta Admin AD (criptografada) para recuperar PCs vermelhos e abrir Controle Remoto 100% no automático.
                </span>
              </template>
            </div>
          </div>

          <div class="row items-center no-wrap" style="gap: 6px">
            <q-btn
              dense
              unelevated
              no-caps
              size="sm"
              style="background: #659B5E; color: #fff; font-weight: 700"
              icon="vpn_key"
              :label="report.autopilot?.ad_configured ? 'Configurar Piloto AD' : 'Ativar Piloto Automático AD (1x)'"
              @click="openAutopilotConfig"
            />
            <q-btn
              v-if="report.autopilot?.ad_configured"
              dense
              flat
              no-caps
              size="sm"
              color="negative"
              icon="delete_outline"
              label="Remover"
              :loading="autopilotSaving"
              @click="onClearAutopilot"
            />
          </div>
        </div>

        <!-- Search + Filter + Options -->
        <div class="row items-center q-col-gutter-xs">
          <div class="col-12 col-md-4">
            <q-input
              v-model="search"
              dense
              outlined
              clearable
              debounce="120"
              placeholder="Buscar PC, IP, usuário, cliente/site ou diagnóstico..."
              @clear="search = ''"
            >
              <template v-slot:prepend>
                <q-icon name="search" style="color: #659B5E" />
              </template>
            </q-input>
          </div>

          <div class="col-12 col-md-4">
            <q-btn-toggle
              v-model="viewFilter"
              dense
              no-caps
              unelevated
              spread
              toggle-color="positive"
              :options="[
                { label: `Problemas (${problemsCount})`, value: 'problems' },
                { label: `Vermelhos (${report.counts.overdue})`, value: 'overdue' },
                { label: `Sem Mesh (${report.counts.mesh_disconnected_online})`, value: 'mesh_down' },
                { label: `Todos (${report.counts.total})`, value: 'all' },
              ]"
            />
          </div>

          <div class="col-12 col-md-4 row items-center justify-end wrap" style="gap: 10px">
            <q-checkbox v-model="disableSleep" dense size="sm" label="Sem suspensão (AC)">
              <q-tooltip>Impede estações ligadas na tomada de hibernar/suspender e perder o sinal</q-tooltip>
            </q-checkbox>
            <q-checkbox v-model="forceUnpauseMesh" dense size="sm" label="Ignorar proteção Mesh Desativado (Bancos)">
              <q-tooltip>Deixe DESMARCADO para proteger as máquinas de bancos (Warsaw/Topaz). Só marque se quiser religar o Mesh delas manualmente.</q-tooltip>
            </q-checkbox>
          </div>
        </div>

        <div class="row items-center justify-between q-mt-xs">
          <div class="text-caption" style="color: #99DDC8">
            Exibindo <b>{{ filteredRows.length }}</b> computador(es) &bull; Watchdog HA monitora Tactical + Mesh a cada <b>5 min</b> e no <b>Boot</b> (sem criar duplicados).
          </div>
          <div class="text-caption text-grey-5">
            Ponte LAN AD: <b>{{ activeProbeLabel }}</b>
          </div>
        </div>
      </div>

      <q-separator />

      <!-- Main Table -->
      <div class="col q-px-md q-py-xs overflow-hidden" style="flex: 1 1 0%; min-height: 0; display: flex; flex-direction: column">
        <q-table
          dense
          flat
          bordered
          row-key="agent_id"
          selection="multiple"
          v-model:selected="selectedRows"
          :rows="filteredRows"
          :columns="columns"
          v-model:pagination="tablePagination"
          :rows-per-page-options="[25, 50, 100, 0]"
          class="trmm-shield-table col"
          style="min-height: 0"
          rows-per-page-label="Linhas por página:"
          no-data-label="Nenhum computador encontrado neste filtro — todos os sinais estão saudáveis!"
        >
          <template v-slot:body-cell-hostname="props">
            <q-td :props="props">
              <div class="row items-center no-wrap" style="gap: 6px">
                <span class="text-weight-bold">{{ props.row.hostname }}</span>
                <q-badge
                  v-if="props.row.shielded"
                  dense
                  style="background: rgba(101, 155, 94, 0.22); color: #99DDC8; border: 1px solid rgba(153, 221, 200, 0.35); font-size: 10px"
                >
                  Watchdog 5m
                </q-badge>
              </div>
              <div class="text-caption text-grey-5" style="font-size: 11px">
                {{ props.row.client }} / {{ props.row.site }}
                <span v-if="props.row.local_ip"> &bull; {{ props.row.local_ip }}</span>
                <span v-if="props.row.logged_in_username"> &bull; {{ props.row.logged_in_username }}</span>
              </div>
            </q-td>
          </template>

          <template v-slot:body-cell-status="props">
            <q-td :props="props">
              <q-badge
                :color="props.row.status === 'online' ? 'positive' : props.row.status === 'overdue' ? 'negative' : 'amber-8'"
                :text-color="props.row.status === 'offline' ? 'black' : 'white'"
                class="q-pa-xs text-weight-bold"
              >
                <q-icon
                  :name="props.row.status === 'online' ? 'signal_cellular_4_bar' : 'signal_cellular_connected_no_internet_0_bar'"
                  size="13px"
                  class="q-mr-xs"
                />
                {{ props.row.status === "online" ? "Online" : props.row.status === "overdue" ? "Vermelho (Overdue)" : "Offline" }}
              </q-badge>
            </q-td>
          </template>

          <template v-slot:body-cell-mesh_connected="props">
            <q-td :props="props">
              <q-badge
                v-if="props.row.mesh_connected"
                color="positive"
                class="q-pa-xs text-weight-bold"
              >
                Mesh Verde
              </q-badge>
              <q-badge
                v-else-if="props.row.mesh_pause_mode === 'permanent'"
                color="deep-orange-8"
                class="q-pa-xs"
              >
                Pausa Fixa (Banco)
              </q-badge>
              <q-badge
                v-else-if="props.row.mesh_pause_mode === 'temporary'"
                color="amber-9"
                text-color="black"
                class="q-pa-xs text-weight-bold"
              >
                Pausado (Temp.)
              </q-badge>
              <q-badge v-else color="negative" class="q-pa-xs text-weight-bold">
                Desconectado
              </q-badge>
            </q-td>
          </template>

          <template v-slot:body-cell-issue="props">
            <q-td :props="props" style="white-space: normal; max-width: 340px">
              <span
                class="text-caption"
                :class="
                  props.row.severity === 'critical'
                    ? 'text-red-3 text-weight-medium'
                    : props.row.severity === 'mesh_down'
                      ? 'text-amber-3'
                      : props.row.severity === 'healthy'
                        ? 'text-green-4'
                        : ''
                "
              >
                {{ props.row.issue }}
              </span>
            </q-td>
          </template>

          <template v-slot:body-cell-last_seen="props">
            <q-td :props="props">
              <span class="text-caption text-grey-4">{{ formatBrDateTime(props.row.last_seen) }}</span>
            </q-td>
          </template>

          <template v-slot:body-cell-actions="props">
            <q-td :props="props" class="text-right">
              <q-btn
                v-if="props.row.status === 'online'"
                dense
                unelevated
                no-caps
                size="sm"
                style="background: #659B5E; color: #fff; font-weight: 600"
                icon="verified_user"
                label="Blindar"
                :loading="actionLoading && actionRowId === props.row.agent_id"
                :disable="actionLoading || props.row.plat !== 'windows'"
                @click="onShieldOnline([props.row])"
              />
              <q-btn
                v-else-if="props.row.mesh_connected"
                dense
                unelevated
                no-caps
                size="sm"
                color="teal-7"
                icon="bolt"
                label="Via Mesh"
                :loading="actionLoading && actionRowId === props.row.agent_id"
                :disable="actionLoading"
                @click="onRecoverViaMesh([props.row])"
              />
              <q-btn
                v-else
                dense
                unelevated
                no-caps
                size="sm"
                color="deep-orange-7"
                icon="healing"
                label="Recuperar AD"
                :loading="actionLoading && actionRowId === props.row.agent_id"
                :disable="actionLoading || props.row.plat !== 'windows'"
                @click="onRecoverViaAD([props.row])"
              />
            </q-td>
          </template>
        </q-table>
      </div>

      <q-separator />

      <!-- Compact Action Bar -->
      <div
        class="q-px-md q-py-sm"
        :class="$q.dark.isActive ? 'trmm-shield-footer--dark' : 'trmm-shield-footer--light'"
        style="flex: 0 0 auto"
      >
        <div class="row items-center justify-between wrap" style="gap: 8px">
          <!-- AD Bridge & Credentials (in memory only) -->
          <div class="row items-center wrap" style="gap: 6px">
            <q-select
              v-model="selectedProbeId"
              dense
              outlined
              emit-value
              map-options
              use-input
              input-debounce="0"
              :options="filteredProbeOptions"
              label="Agente Ponte AD"
              style="min-width: 195px; max-width: 240px"
              @filter="filterProbeOptions"
            />
            <q-input
              v-model="adUsername"
              dense
              outlined
              clearable
              autocomplete="one-time-code"
              autocapitalize="off"
              spellcheck="false"
              name="shield_ad_user_nocache"
              :placeholder="`Admin AD (ex: ${report.domain_hint || 'DOMINIO\\\\'}admin)`"
              style="width: 185px"
            />
            <q-input
              v-model="adPassword"
              dense
              outlined
              autocomplete="new-password"
              name="shield_ad_pass_nocache"
              :type="showPassword ? 'text' : 'password'"
              placeholder="Senha Admin AD"
              style="width: 150px"
            >
              <template v-slot:append>
                <q-icon
                  :name="showPassword ? 'visibility_off' : 'visibility'"
                  class="cursor-pointer"
                  size="16px"
                  @click="showPassword = !showPassword"
                />
              </template>
            </q-input>
          </div>

          <!-- Mass Action Buttons -->
          <div class="row items-center wrap" style="gap: 6px">
            <q-btn
              v-if="actionLoading"
              dense
              outline
              no-caps
              color="negative"
              icon="stop_circle"
              label="Parar"
              @click="actionCancelled = true"
            />

            <q-btn
              dense
              unelevated
              no-caps
              style="background: #659B5E; color: #fff; font-weight: 700; border-radius: 7px"
              icon="verified_user"
              :label="selectedOnlineTargets.length ? `Blindar Selecionados (${selectedOnlineTargets.length})` : `Blindar Todos Online (${allOnlineWinTargets.length})`"
              class="q-px-sm"
              :loading="actionLoading && activeMode === 'shield_online'"
              :disable="actionLoading || (!selectedOnlineTargets.length && !allOnlineWinTargets.length)"
              @click="onShieldOnline(selectedOnlineTargets.length ? selectedOnlineTargets : allOnlineWinTargets)"
            />

            <q-btn
              v-if="report.counts.mesh_recoverable_overdue > 0"
              dense
              unelevated
              no-caps
              color="teal-7"
              style="font-weight: 700; border-radius: 7px"
              icon="bolt"
              :label="`Ressuscitar via Mesh (${report.counts.mesh_recoverable_overdue})`"
              class="q-px-sm"
              :loading="actionLoading && activeMode === 'recover_via_mesh'"
              :disable="actionLoading"
              @click="onRecoverViaMesh([])"
            />

            <q-btn
              dense
              unelevated
              no-caps
              color="deep-orange-7"
              style="font-weight: 700; border-radius: 7px"
              icon="healing"
              :label="selectedOfflineTargets.length ? `Recuperar Selecionados AD (${selectedOfflineTargets.length})` : `Recuperar Vermelhos/Offline AD (${allOfflineWinTargets.length})`"
              class="q-px-sm"
              :loading="actionLoading && activeMode === 'recover_via_ad'"
              :disable="actionLoading || (!selectedOfflineTargets.length && !allOfflineWinTargets.length)"
              @click="onRecoverViaAD(selectedOfflineTargets.length ? selectedOfflineTargets : allOfflineWinTargets)"
            />

            <q-btn
              v-if="runResults.length"
              dense
              outline
              no-caps
              color="amber-4"
              icon="fact_check"
              :label="`Relatório (${runSucceeded}/${runResults.length})`"
              @click="showResultsDialog = true"
            />
          </div>
        </div>

        <div v-if="progressMsg" class="text-caption text-amber-4 q-mt-xs">
          <q-spinner-dots size="14px" class="q-mr-xs" />
          {{ progressMsg }}
        </div>
      </div>
    </template>

    <!-- Results & Root-Cause Diagnostics Sub-Dialog -->
    <q-dialog v-model="showResultsDialog">
      <q-card style="width: 1160px; max-width: 96vw; border-radius: 10px; overflow: hidden">
        <q-bar style="background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff">
          <q-icon name="fact_check" style="color: #99DDC8" class="q-mr-xs" />
          <div class="text-weight-bold">
            Diagnóstico &amp; Resultado da Blindagem ({{ runSucceeded }} sucesso / {{ runResults.length }} processados)
          </div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>
        <q-card-section class="q-pa-sm q-gutter-y-xs">
          <q-table
            dense
            flat
            bordered
            row-key="hostname"
            :rows="runResults"
            :columns="resultColumns"
            :pagination="{ rowsPerPage: 15 }"
          >
            <template v-slot:body-cell-success="props">
              <q-td :props="props">
                <q-badge :color="props.row.success ? 'positive' : 'negative'">
                  {{ props.row.status }}
                </q-badge>
              </q-td>
            </template>
            <template v-slot:body-cell-causes="props">
              <q-td :props="props" style="white-space: normal; max-width: 320px">
                <div v-for="(c, idx) in props.row.causes || []" :key="idx" class="text-caption">
                  &bull; {{ c }}
                </div>
                <span v-if="!(props.row.causes || []).length" class="text-caption text-grey-5">{{ props.row.detail }}</span>
              </q-td>
            </template>
            <template v-slot:body-cell-fixes="props">
              <q-td :props="props" style="white-space: normal; max-width: 320px">
                <div v-for="(f, idx) in props.row.fixes || []" :key="idx" class="text-caption text-green-4">
                  &check; {{ f }}
                </div>
                <div v-if="props.row.detail" class="text-caption text-grey-5">{{ props.row.detail }}</div>
              </q-td>
            </template>
          </q-table>
        </q-card-section>
      </q-card>
    </q-dialog>

    <!-- Automatic AD Credential Prompt Dialog -->
    <q-dialog v-model="showCredPromptDialog" persistent>
      <q-card style="width: 480px; max-width: 94vw; border-radius: 10px; overflow: hidden">
        <q-bar style="background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff">
          <q-icon name="vpn_key" style="color: #99DDC8" class="q-mr-xs" />
          <div class="text-weight-bold">Credencial Admin do AD (Recuperação LAN)</div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>
        <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

        <q-card-section class="q-pa-md q-gutter-y-sm">
          <div class="text-caption" style="line-height: 1.45">
            Para conectar pela rede LAN em <b>{{ pendingAdTargets.length }} máquina(s) vermelha(s)/offline</b>
            e reiniciar Tactical + Mesh + instalar o Watchdog de 5 min, informe sua conta <b>Administrador do Domínio (AD)</b>
            (não o login do painel web).
          </div>
          <q-input
            v-model="adUsername"
            dense
            outlined
            autofocus
            autocomplete="off"
            name="shield_modal_ad_user"
            label="Usuário Admin do AD"
            :placeholder="`${report?.domain_hint || 'DOMINIO\\\\'}usuario.admin`"
            @keyup.enter="confirmCredPromptAndRun"
          >
            <template v-slot:prepend>
              <q-icon name="admin_panel_settings" style="color: #659B5E" />
            </template>
          </q-input>
          <q-input
            v-model="adPassword"
            dense
            outlined
            autocomplete="new-password"
            name="shield_modal_ad_pass"
            :type="showPassword ? 'text' : 'password'"
            label="Senha do Active Directory (fica só em memória)"
            @keyup.enter="confirmCredPromptAndRun"
          >
            <template v-slot:prepend>
              <q-icon name="lock" style="color: #659B5E" />
            </template>
            <template v-slot:append>
              <q-icon
                :name="showPassword ? 'visibility_off' : 'visibility'"
                class="cursor-pointer"
                @click="showPassword = !showPassword"
              />
            </template>
          </q-input>
          <q-checkbox
            v-model="saveCredAsAutopilot"
            dense
            size="sm"
            label="Salvar criptografado no servidor (Piloto Automático 5 min — nunca mais pedir senha)"
          />
        </q-card-section>

        <q-separator />
        <q-card-actions align="right" class="q-pa-sm">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn
            unelevated
            no-caps
            style="background: #659B5E; color: #fff; font-weight: 700"
            icon="healing"
            :label="autopilotConfigOnly ? 'Salvar e Ativar Piloto Automático' : 'Recuperar e Blindar Agora'"
            :loading="autopilotSaving"
            :disable="!adUsername.trim() || !adPassword"
            @click="confirmCredPromptAndRun"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </q-card>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useStore } from "vuex";
import { useQuasar } from "quasar";
import {
  fetchFleetAccessShield,
  runFleetAccessShield,
  type FleetAccessShieldReport,
  type FleetAccessShieldAgentRow,
  type FleetAccessShieldResultItem,
} from "@/api/enhanced";
import { notifySuccess, notifyError } from "@/utils/notify";

const props = defineProps<{
  initialAgentId?: string;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "recovered"): void;
}>();

const store = useStore();
const $q = useQuasar();

const loading = ref(false);
const natsReloading = ref(false);
const errorMsg = ref("");
const report = ref<FleetAccessShieldReport | null>(null);

const search = ref("");
const viewFilter = ref<"problems" | "overdue" | "offline" | "mesh_down" | "mesh_up_overdue" | "healthy" | "all">("problems");
const disableSleep = ref(true);
const forceUnpauseMesh = ref(false);
const selectedRows = ref<FleetAccessShieldAgentRow[]>([]);

const selectedProbeId = ref("");
const probeSearchTerm = ref("");
const adUsername = ref("");
const adPassword = ref("");
const showPassword = ref(false);

const actionLoading = ref(false);
const activeMode = ref("");
const actionRowId = ref("");
const actionCancelled = ref(false);
const progressMsg = ref("");
const runResults = ref<FleetAccessShieldResultItem[]>([]);
const showResultsDialog = ref(false);

const showCredPromptDialog = ref(false);
const pendingAdTargets = ref<FleetAccessShieldAgentRow[]>([]);
const saveCredAsAutopilot = ref(true);
const autopilotConfigOnly = ref(false);
const autopilotSaving = ref(false);

const tablePagination = ref({
  sortBy: "",
  descending: false,
  page: 1,
  rowsPerPage: 25,
});

const kpiCardClass = computed(() =>
  $q.dark.isActive ? "trmm-shield-kpi--dark" : "trmm-shield-kpi--light",
);

const probeOptions = computed(() => {
  const list = report.value?.available_probes || [];
  return list.map((p) => ({
    label: `${p.hostname} (${p.is_dc ? "DC AD" : p.monitoring_type === "server" ? "Server" : "PC"} - ${p.client}/${p.site})`,
    value: p.agent_id,
  }));
});

const filteredProbeOptions = computed(() => {
  const q = probeSearchTerm.value.trim().toLowerCase();
  if (!q) return probeOptions.value;
  return probeOptions.value.filter((o) => o.label.toLowerCase().includes(q));
});

function filterProbeOptions(val: string, update: (fn: () => void) => void) {
  update(() => {
    probeSearchTerm.value = val;
  });
}

const activeProbeLabel = computed(() => {
  const opt = probeOptions.value.find((o) => o.value === selectedProbeId.value);
  return opt ? opt.label : report.value?.probe_agent?.hostname || "—";
});

const problemsCount = computed(() => {
  if (!report.value) return 0;
  return report.value.agents.filter((a) => a.needs_action).length;
});

const meshDisabledProtectedCount = computed(() => {
  if (!report.value) return 0;
  return (report.value.counts.mesh_paused_perm || 0) + (report.value.counts.mesh_paused_temp || 0);
});

const filteredRows = computed(() => {
  if (!report.value) return [];
  const q = search.value.trim().toLowerCase();
  return report.value.agents.filter((r) => {
    if (q) {
      const hay = `${r.hostname} ${r.local_ip} ${r.client} ${r.site} ${r.logged_in_username} ${r.issue}`.toLowerCase();
      if (!hay.includes(q)) return false;
      return true;
    }
    if (viewFilter.value === "problems") return r.needs_action;
    if (viewFilter.value === "overdue") return r.status === "overdue";
    if (viewFilter.value === "offline") return r.status === "offline";
    if (viewFilter.value === "mesh_down") return r.status === "online" && !r.mesh_connected && !r.mesh_pause_mode;
    if (viewFilter.value === "mesh_up_overdue") return r.status !== "online" && r.mesh_connected;
    if (viewFilter.value === "healthy") return r.severity === "healthy" || r.severity === "banking_perm";
    return true;
  });
});

const allOnlineWinTargets = computed(() =>
  (report.value?.agents || []).filter((a) => a.plat === "windows" && a.status === "online"),
);

const allOfflineWinTargets = computed(() =>
  (report.value?.agents || []).filter((a) => a.plat === "windows" && a.status !== "online"),
);

const selectedOnlineTargets = computed(() =>
  selectedRows.value.filter((a) => a.plat === "windows" && a.status === "online"),
);

const selectedOfflineTargets = computed(() =>
  selectedRows.value.filter((a) => a.plat === "windows" && a.status !== "online"),
);

const runSucceeded = computed(() => runResults.value.filter((r) => r.success).length);

const columns = [
  { name: "hostname", label: "Computador / Unidade", field: "hostname", align: "left" as const, sortable: true },
  { name: "status", label: "Sinal Tactical (NATS)", field: "status", align: "left" as const, sortable: true },
  { name: "mesh_connected", label: "Sinal MeshCentral", field: "mesh_connected", align: "left" as const, sortable: true },
  { name: "issue", label: "Diagnóstico / Ação Recomendada", field: "issue", align: "left" as const, sortable: true },
  { name: "last_seen", label: "Último Sinal", field: "last_seen", align: "left" as const, sortable: true },
  { name: "actions", label: "Ação", field: "agent_id", align: "right" as const, sortable: false },
];

const resultColumns = [
  { name: "hostname", label: "Computador", field: "hostname", align: "left" as const, sortable: true },
  { name: "ip", label: "IP", field: "ip", align: "left" as const, sortable: true },
  { name: "method", label: "Método", field: "method", align: "left" as const, sortable: true },
  { name: "success", label: "Resultado", field: "success", align: "left" as const, sortable: true },
  { name: "causes", label: "Causa Encontrada", field: "causes", align: "left" as const },
  { name: "fixes", label: "Correções Aplicadas", field: "fixes", align: "left" as const },
];

function formatBrDateTime(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function extractApiError(e: unknown, fallback: string): string {
  const err = e as { response?: { data?: unknown }; message?: string };
  if (typeof err?.response?.data === "string" && err.response.data.trim()) {
    return err.response.data;
  }
  if (err?.response?.data && typeof err.response.data === "object") {
    const obj = err.response.data as Record<string, unknown>;
    if (typeof obj.detail === "string") return obj.detail;
    if (typeof obj.message === "string") return obj.message;
  }
  return err?.message || fallback;
}

async function loadReport() {
  loading.value = true;
  errorMsg.value = "";
  try {
    const data = await fetchFleetAccessShield();
    report.value = data;
    if (!selectedProbeId.value && data.probe_agent?.agent_id) {
      selectedProbeId.value = data.probe_agent.agent_id;
    }
    if (props.initialAgentId) {
      const target = data.agents.find((a) => a.agent_id === props.initialAgentId);
      if (target) {
        search.value = target.hostname;
        selectedRows.value = [target];
      }
    }
  } catch (e: unknown) {
    errorMsg.value = extractApiError(e, "Falha ao carregar diagnóstico de sinal NATS + Mesh.");
  } finally {
    loading.value = false;
  }
}

async function onReloadNatsHA() {
  natsReloading.value = true;
  try {
    const res = await runFleetAccessShield({ mode: "reload_nats_ha" });
    notifySuccess(res.message);
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao recarregar configuração NATS HA."));
  } finally {
    natsReloading.value = false;
  }
}

async function onShieldOnline(targets: FleetAccessShieldAgentRow[]) {
  if (!targets.length) return;
  actionLoading.value = true;
  activeMode.value = "shield_online";
  actionRowId.value = targets.length === 1 ? targets[0].agent_id : "";
  actionCancelled.value = false;
  runResults.value = [];

  const batchSize = 25;
  try {
    for (let i = 0; i < targets.length; i += batchSize) {
      if (actionCancelled.value) break;
      const batch = targets.slice(i, i + batchSize);
      const batchNum = Math.floor(i / batchSize) + 1;
      const totalBatches = Math.ceil(targets.length / batchSize);
      progressMsg.value = `Blindando online via NATS (lote ${batchNum}/${totalBatches}, ${batch.length} computador(es))...`;
      const res = await runFleetAccessShield({
        mode: "shield_online",
        agent_ids: batch.map((b) => b.agent_id),
        force_unpause_mesh: forceUnpauseMesh.value,
        disable_sleep: disableSleep.value,
      });
      runResults.value = [...runResults.value, ...(res.results || [])];
    }
    const okCnt = runResults.value.filter((r) => r.success).length;
    if (okCnt > 0) {
      notifySuccess(`Blindagem concluída: ${okCnt} de ${runResults.value.length} protegido(s) com Watchdog 5min + Mesh Automático!`);
      emit("recovered");
    } else {
      notifyError(`Nenhum computador concluiu a blindagem (0 de ${runResults.value.length}).`);
    }
    showResultsDialog.value = true;
    await Promise.all([loadReport(), store.dispatch("refreshDashboard")]);
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao executar blindagem nos agentes online."));
  } finally {
    actionLoading.value = false;
    activeMode.value = "";
    actionRowId.value = "";
    progressMsg.value = "";
  }
}

async function onRecoverViaMesh(targets: FleetAccessShieldAgentRow[]) {
  actionLoading.value = true;
  activeMode.value = "recover_via_mesh";
  actionRowId.value = targets.length === 1 ? targets[0].agent_id : "";
  runResults.value = [];
  progressMsg.value = "Enviando ressuscitação do Tactical Agent via túnel MeshCentral...";
  try {
    const res = await runFleetAccessShield({
      mode: "recover_via_mesh",
      agent_ids: targets.length ? targets.map((t) => t.agent_id) : undefined,
      force_unpause_mesh: forceUnpauseMesh.value,
      disable_sleep: disableSleep.value,
    });
    runResults.value = res.results || [];
    if ((res.succeeded || 0) > 0) {
      notifySuccess(res.message);
      emit("recovered");
    } else {
      notifyError(res.message);
    }
    if (runResults.value.length) showResultsDialog.value = true;
    await Promise.all([loadReport(), store.dispatch("refreshDashboard")]);
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao ressuscitar agentes via MeshCentral."));
  } finally {
    actionLoading.value = false;
    activeMode.value = "";
    actionRowId.value = "";
    progressMsg.value = "";
  }
}

function openAutopilotConfig() {
  autopilotConfigOnly.value = true;
  saveCredAsAutopilot.value = true;
  if (!adUsername.value && report.value?.autopilot?.ad_username) {
    adUsername.value = report.value.autopilot.ad_username;
  }
  showCredPromptDialog.value = true;
}

async function onClearAutopilot() {
  autopilotSaving.value = true;
  try {
    const res = await runFleetAccessShield({ mode: "clear_autopilot" });
    notifySuccess(res.message);
    await loadReport();
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao remover credencial do Piloto Automático."));
  } finally {
    autopilotSaving.value = false;
  }
}

function onRecoverViaAD(targets: FleetAccessShieldAgentRow[]) {
  if (!targets.length) return;
  const serverHasAutopilot = Boolean(
    report.value?.autopilot?.ad_configured && report.value?.autopilot?.enabled,
  );
  if (!serverHasAutopilot && (!adUsername.value.trim() || !adPassword.value)) {
    autopilotConfigOnly.value = false;
    pendingAdTargets.value = [...targets];
    showCredPromptDialog.value = true;
    return;
  }
  executeRecoverViaAD(targets);
}

async function confirmCredPromptAndRun() {
  if (!adUsername.value.trim() || !adPassword.value) return;
  if (saveCredAsAutopilot.value || autopilotConfigOnly.value) {
    autopilotSaving.value = true;
    try {
      const res = await runFleetAccessShield({
        mode: "save_autopilot",
        enabled: true,
        username: adUsername.value.trim(),
        password: adPassword.value,
        probe_agent_id: selectedProbeId.value || undefined,
        disable_sleep: disableSleep.value,
        force_unpause_mesh: forceUnpauseMesh.value,
      });
      notifySuccess(res.message);
      await loadReport();
    } catch (e: unknown) {
      notifyError(extractApiError(e, "Erro ao salvar Piloto Automático AD."));
      autopilotSaving.value = false;
      return;
    } finally {
      autopilotSaving.value = false;
    }
  }
  showCredPromptDialog.value = false;
  if (!autopilotConfigOnly.value && pendingAdTargets.value.length) {
    executeRecoverViaAD(pendingAdTargets.value);
  }
  autopilotConfigOnly.value = false;
}

async function executeRecoverViaAD(targets: FleetAccessShieldAgentRow[]) {
  if (!targets.length) return;
  actionLoading.value = true;
  activeMode.value = "recover_via_ad";
  actionRowId.value = targets.length === 1 ? targets[0].agent_id : "";
  actionCancelled.value = false;
  runResults.value = [];

  const batchSize = 15;
  try {
    for (let i = 0; i < targets.length; i += batchSize) {
      if (actionCancelled.value) break;
      const batch = targets.slice(i, i + batchSize);
      const batchNum = Math.floor(i / batchSize) + 1;
      const totalBatches = Math.ceil(targets.length / batchSize);
      progressMsg.value = `Recuperando máquinas vermelhas via LAN AD (lote ${batchNum}/${totalBatches}, ${batch.length} PC(s))...`;
      const res = await runFleetAccessShield({
        mode: "recover_via_ad",
        agent_ids: batch.map((b) => b.agent_id),
        probe_agent_id: selectedProbeId.value || undefined,
        username: adUsername.value.trim() || undefined,
        password: adPassword.value || undefined,
        force_unpause_mesh: forceUnpauseMesh.value,
        disable_sleep: disableSleep.value,
      });
      runResults.value = [...runResults.value, ...(res.results || [])];
    }

    const okCnt = runResults.value.filter((r) => r.success).length;
    if (okCnt > 0) {
      notifySuccess(
        `Recuperação LAN concluída: ${okCnt} de ${runResults.value.length} computador(es) reativados e blindados! Aguarde ~20s para ficarem verdes.`,
      );
      emit("recovered");
    } else {
      notifyError(
        `Nenhum computador respondeu/concluiu a recuperação (0 de ${runResults.value.length}). Veja a causa exata no relatório.`,
      );
    }
    showResultsDialog.value = true;
    await Promise.all([loadReport(), store.dispatch("refreshDashboard")]);
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro na recuperação via Rede AD."));
  } finally {
    actionLoading.value = false;
    activeMode.value = "";
    actionRowId.value = "";
    progressMsg.value = "";
  }
}

onMounted(() => {
  loadReport();
});
</script>

<style scoped>
.trmm-shield-card {
  width: 96vw;
  max-width: 1520px;
  height: 92vh;
  max-height: 94vh;
  border-radius: 12px;
  overflow: hidden;
}

.trmm-shield-card--dark {
  background: #10161e;
}

.trmm-shield-card--light {
  background: #f8fafc;
}

.trmm-shield-header {
  flex: 0 0 auto;
  background: linear-gradient(135deg, #1E332F 0%, #283F3B 65%, #3C504D 100%);
  gap: 8px 12px;
}

.trmm-shield-hdr-badge {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: rgba(153, 221, 200, 0.14);
  border: 1px solid rgba(153, 221, 200, 0.3);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.trmm-shield-controls--dark {
  background: rgba(18, 25, 34, 0.9);
}

.trmm-shield-controls--light {
  background: #ffffff;
}

.trmm-shield-kpi {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.trmm-shield-kpi--dark {
  background: rgba(24, 33, 45, 0.85);
}

.trmm-shield-kpi--light {
  background: #f1f5f9;
}

.trmm-shield-kpi--active {
  border-color: #659B5E !important;
  box-shadow: inset 0 0 0 1px rgba(101, 155, 94, 0.45);
}

.trmm-shield-kpi--active-red {
  border-color: #ef4444 !important;
  box-shadow: inset 0 0 0 1px rgba(239, 68, 68, 0.45);
}

.trmm-shield-kpi--active-amber {
  border-color: #f59e0b !important;
  box-shadow: inset 0 0 0 1px rgba(245, 158, 11, 0.45);
}

.trmm-shield-table {
  height: 100%;
  border-radius: 8px;
}

.trmm-shield-table :deep(.q-table__middle) {
  max-height: 100%;
}

.trmm-shield-table :deep(thead tr th) {
  position: sticky;
  top: 0;
  z-index: 2;
  font-weight: 700;
  font-size: 11.5px;
  background-color: #1b2836;
}

.trmm-shield-card--light .trmm-shield-table :deep(thead tr th) {
  background-color: #e2e8f0;
}

.trmm-shield-footer--dark {
  background: #141c27;
}

.trmm-shield-footer--light {
  background: #f1f5f9;
}
</style>
