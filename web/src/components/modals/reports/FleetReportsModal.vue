<template>
  <q-card
    class="trmm-reports-card"
    :class="$q.dark.isActive ? 'trmm-reports-card--dark text-white' : 'trmm-reports-card--light text-dark'"
  >
    <!-- Executive Gradient Header -->
    <div class="trmm-rep-header row items-center justify-between wrap q-px-md q-py-sm">
      <div class="row items-center no-wrap" style="gap: 10px; min-width: 240px">
        <div class="trmm-rep-hdr-badge">
          <q-icon name="assessment" size="22px" color="white" />
        </div>
        <div>
          <div class="text-subtitle1 text-weight-bold text-white" style="line-height: 1.2">
            Central de Relatórios Corporativos &amp; Auditoria de TI
          </div>
          <div class="text-caption" style="color: rgba(226, 232, 240, 0.8); line-height: 1.2">
            {{ activeReportMeta.label }} &bull; Escopo: {{ scopeLabel }}
          </div>
        </div>
      </div>

      <div class="row items-center wrap" style="gap: 8px">
        <q-btn
          dense
          flat
          no-caps
          icon="refresh"
          label="Atualizar"
          color="white"
          class="trmm-rep-hdr-btn"
          :loading="loading"
          @click="loadReportData(true)"
        >
          <q-tooltip>Recarregar dados em tempo real (sem cache)</q-tooltip>
        </q-btn>

        <q-btn
          dense
          unelevated
          no-caps
          style="background: #659B5E; color: #ffffff; border-radius: 7px"
          icon="download"
          :label="`Exportar Excel (${exportRowCount})`"
          class="q-px-sm"
          :disable="exportRowCount === 0"
          @click="exportCSV"
        />

        <q-btn
          dense
          unelevated
          no-caps
          style="background: #99DDC8; color: #1E332F; font-weight: 700; border-radius: 7px"
          icon="print"
          :label="`Imprimir / PDF (${exportRowCount})`"
          class="q-px-sm"
          :disable="exportRowCount === 0"
          @click="printReport"
        />

        <q-btn dense flat round icon="close" color="white" @click="$emit('close')">
          <q-tooltip>Fechar</q-tooltip>
        </q-btn>
      </div>
    </div>
    <div style="height: 3px; flex: 0 0 auto; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

    <!-- Filters & Quick Unit Pills -->
    <div
      class="trmm-rep-filters q-px-md q-pt-sm q-pb-sm"
      :class="$q.dark.isActive ? 'trmm-rep-filters--dark' : 'trmm-rep-filters--light'"
    >
      <!-- Quick Unit Scope Pills -->
      <div class="row items-center wrap q-mb-sm" style="gap: 6px">
        <span class="text-caption text-weight-bold text-grey-5 q-mr-xs">Empresas / Unidades:</span>
        <q-btn
          dense
          no-caps
          unelevated
          size="sm"
          class="trmm-unit-pill"
          :class="{ 'trmm-unit-pill--active': selectedClient === 'Todos' && selectedSite === 'Todos' }"
          @click="selectUnitScope('Todos', 'Todos')"
        >
          <span>Todas</span>
          <span class="trmm-unit-pill-cnt">{{ allRows.length }}</span>
        </q-btn>
        <q-btn
          v-for="u in unitQuickPills"
          :key="u.key"
          dense
          no-caps
          unelevated
          size="sm"
          class="trmm-unit-pill"
          :class="{ 'trmm-unit-pill--active': selectedClient === u.client && selectedSite === u.site }"
          @click="selectUnitScope(u.client, u.site)"
        >
          <q-icon name="apartment" size="13px" class="q-mr-xs" :color="selectedClient === u.client && selectedSite === u.site ? 'white' : getEntityBadgeColor(u.client)" />
          <span>{{ u.client }} / {{ u.site }}</span>
          <span class="trmm-unit-pill-cnt">{{ u.count }}</span>
        </q-btn>
      </div>

      <!-- Filter Controls Row -->
      <div class="row q-col-gutter-sm items-center">
        <div class="col-12 col-md-3">
          <q-select
            v-model="selectedReportType"
            :options="reportTypeOptions"
            emit-value
            map-options
            dense
            outlined
            label="Tipo de Relatório"
          >
            <template v-slot:prepend>
              <q-icon :name="activeReportMeta.icon" color="primary" size="18px" />
            </template>
          </q-select>
        </div>

        <div class="col-6 col-md-2">
          <q-select
            v-model="selectedClient"
            :options="clientOptions"
            dense
            outlined
            label="Empresa / Cliente"
            @update:model-value="selectedSite = 'Todos'"
          />
        </div>

        <div class="col-6 col-md-2">
          <q-select
            v-model="selectedSite"
            :options="siteOptions"
            dense
            outlined
            label="Unidade / Filial"
          />
        </div>

        <div v-if="selectedReportType !== 'unit_summary'" class="col-6 col-md-2">
          <q-select
            v-model="selectedStatus"
            :options="statusOptions"
            emit-value
            map-options
            dense
            outlined
            label="Monitoramento / Status"
          />
        </div>

        <div :class="selectedReportType === 'unit_summary' ? 'col-12 col-md-5' : 'col-6 col-md-3'">
          <q-input
            v-model="searchQuery"
            dense
            outlined
            clearable
            :label="
              selectedReportType === 'unit_summary'
                ? 'Filtrar empresa ou unidade...'
                : 'Buscar patrimônio, hostname, IP, modelo, setor...'
            "
          >
            <template v-slot:prepend>
              <q-icon name="search" color="primary" size="18px" />
            </template>
          </q-input>
        </div>
      </div>

      <!-- Context-Specific Accuracy Banner & Toggle for AD Reports -->
      <div
        v-if="selectedReportType === 'ad_compliance' || selectedReportType === 'outside_ad'"
        class="row items-center justify-between wrap q-mt-xs q-px-sm q-py-xs trmm-accuracy-bar"
        :class="$q.dark.isActive ? 'trmm-accuracy-bar--dark' : 'trmm-accuracy-bar--light'"
      >
        <div class="row items-center no-wrap text-caption" style="gap: 6px">
          <q-icon name="verified" size="16px" color="teal-4" />
          <span>
            Precisão AD: roteadores, switches, impressoras, CFTV e equipamentos médicos são excluídos automaticamente deste relatório (apenas estações/servidores Windows).
          </span>
        </div>
        <q-toggle
          v-model="includeAgentlessPcsInAd"
          dense
          size="sm"
          color="amber-7"
          label="Incluir Estações LAN sem Agente (Workgroup)"
          class="text-caption"
        />
      </div>

      <!-- Precision KPI Summary Strip -->
      <div class="row q-col-gutter-xs q-mt-xs">
        <div class="col-6 col-sm-4 col-md-2">
          <div
            class="trmm-kpi-mini cursor-pointer"
            :class="$q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light'"
            @click="selectedReportType = 'all'; selectedStatus = 'all'"
          >
            <div class="trmm-kpi-mini-lbl">Total no Escopo</div>
            <div class="row items-baseline justify-between">
              <span class="trmm-kpi-mini-val text-primary">{{ kpiStats.total }}</span>
              <span class="text-caption text-grey-5">{{ kpiStats.withAgent }} ag. / {{ kpiStats.agentless }} s/ag.</span>
            </div>
          </div>
        </div>

        <div class="col-6 col-sm-4 col-md-2">
          <div
            class="trmm-kpi-mini cursor-pointer"
            :class="$q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light'"
            @click="selectedReportType = 'offline_audit'"
          >
            <div class="trmm-kpi-mini-lbl">Agentes Monitorados</div>
            <div class="row items-center" style="gap: 6px">
              <span class="trmm-kpi-mini-val text-positive">{{ kpiStats.online }}</span>
              <span class="text-caption text-grey-5">on</span>
              <span class="text-caption text-warning text-weight-bold">{{ kpiStats.offline }} off</span>
              <span v-if="kpiStats.overdue > 0" class="text-caption text-deep-orange text-weight-bold">{{ kpiStats.overdue }} venc</span>
            </div>
          </div>
        </div>

        <div class="col-6 col-sm-4 col-md-2">
          <div
            class="trmm-kpi-mini cursor-pointer"
            :class="$q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light'"
            @click="selectedReportType = 'monitors_inventory'"
          >
            <div class="trmm-kpi-mini-lbl">Monitores &amp; Celulares</div>
            <div class="row items-center" style="gap: 8px">
              <span class="trmm-kpi-mini-val text-indigo-4">{{ kpiStats.monitors }}</span>
              <span class="text-caption text-grey-5">telas</span>
              <span class="text-caption text-pink-4 text-weight-bold">{{ kpiStats.mobiles }} cel.</span>
            </div>
          </div>
        </div>

        <div class="col-6 col-sm-4 col-md-2">
          <div
            class="trmm-kpi-mini cursor-pointer"
            :class="[
              $q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light',
              kpiStats.overdueLifecycle > 0 ? 'trmm-kpi-mini--alert' : '',
            ]"
            @click="selectedReportType = kpiStats.loaned >= kpiStats.inMaintenance && kpiStats.loaned > 0 ? 'loaned_equipment' : 'maintenance_control'"
          >
            <div class="trmm-kpi-mini-lbl">Manutenção / Emprestados</div>
            <div class="row items-center" style="gap: 6px">
              <span class="trmm-kpi-mini-val text-deep-orange-4">{{ kpiStats.inMaintenance }}</span>
              <span class="text-caption text-grey-5">man.</span>
              <span class="text-caption text-purple-4 text-weight-bold">{{ kpiStats.loaned }} empr.</span>
              <q-badge v-if="kpiStats.overdueLifecycle > 0" color="negative" text-color="white" style="font-size: 9.5px">
                {{ kpiStats.overdueLifecycle }} atras.
              </q-badge>
            </div>
          </div>
        </div>

        <div class="col-6 col-sm-4 col-md-2">
          <div
            class="trmm-kpi-mini cursor-pointer"
            :class="$q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light'"
            @click="selectedReportType = 'outside_ad'"
          >
            <div class="trmm-kpi-mini-lbl">Active Directory (PCs)</div>
            <div class="row items-center" style="gap: 8px">
              <span class="trmm-kpi-mini-val text-teal-4">{{ kpiStats.inAd }}</span>
              <span class="text-caption text-grey-5">AD</span>
              <span class="text-caption text-amber-5 text-weight-bold">{{ kpiStats.outsideAd }} fora</span>
            </div>
          </div>
        </div>

        <div class="col-6 col-sm-4 col-md-2">
          <div class="trmm-kpi-mini" :class="$q.dark.isActive ? 'trmm-kpi-mini--dark' : 'trmm-kpi-mini--light'">
            <div class="trmm-kpi-mini-lbl">Com Nº Patrimônio</div>
            <div class="row items-baseline justify-between">
              <span class="trmm-kpi-mini-val" style="color: #659B5E">{{ kpiStats.withPatrimonio }}</span>
              <span class="text-caption text-grey-5">{{ kpiStats.patrimonioPct }}% &bull; {{ kpiStats.patchesPending }} patch</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Interactive Tip Strip -->
      <div
        v-if="selectedReportType !== 'unit_summary'"
        class="row items-center justify-between wrap q-mt-xs q-px-sm q-py-xs trmm-click-hint"
        :class="$q.dark.isActive ? 'trmm-click-hint--dark' : 'trmm-click-hint--light'"
      >
        <div class="row items-center no-wrap text-caption" style="gap: 6px">
          <q-icon name="touch_app" size="16px" style="color: #659B5E" />
          <span>
            <b>Relatório Interativo:</b> clique em qualquer equipamento da lista para visualizar <b>especificações completas (CPU, RAM, Discos, Monitores)</b> e registrar <b>Manutenção</b> ou <b>Empréstimo para uma Pessoa</b>.
          </span>
        </div>
        <div class="row items-center" style="gap: 6px">
          <q-btn
            dense
            outline
            no-caps
            size="xs"
            color="deep-orange-5"
            icon="build"
            :label="`Em Manutenção (${kpiStats.inMaintenance})`"
            @click="selectedReportType = 'maintenance_control'"
          />
          <q-btn
            dense
            outline
            no-caps
            size="xs"
            color="purple-4"
            icon="handshake"
            :label="`Emprestados (${kpiStats.loaned})`"
            @click="selectedReportType = 'loaned_equipment'"
          />
        </div>
      </div>
    </div>

    <q-separator />

    <!-- Report Table Container (Single-Layer Sticky Scroll) -->
    <div class="col q-pa-sm overflow-hidden" style="flex: 1 1 0%; min-height: 0; display: flex; flex-direction: column">
      <!-- Mode A: Executive Per-Unit Summary Table -->
      <q-table
        v-if="selectedReportType === 'unit_summary'"
        :rows="unitSummaryRows"
        :columns="unitSummaryColumns"
        row-key="key"
        dense
        flat
        bordered
        :loading="loading"
        :pagination="{ rowsPerPage: 0 }"
        :rows-per-page-options="[0]"
        hide-bottom
        class="trmm-fill-table trmm-rep-table"
        :table-class="$q.dark.isActive ? 'table-bgcolor-dark' : 'table-bgcolor'"
      >
        <template v-slot:body-cell-client_name="props">
          <q-td :props="props">
            <q-badge
              v-if="!props.row.isTotal"
              :color="getEntityBadgeColor(props.row.client_name)"
              text-color="white"
              class="text-weight-bold q-px-sm"
            >
              {{ props.row.client_name }}
            </q-badge>
            <strong v-else class="text-primary">{{ props.row.client_name }}</strong>
          </q-td>
        </template>

        <template v-slot:body-cell-site_name="props">
          <q-td :props="props">
            <q-badge
              v-if="!props.row.isTotal"
              outline
              :color="getEntityBadgeColor(props.row.site_name)"
              class="text-weight-bold q-px-sm"
            >
              {{ props.row.site_name }}
            </q-badge>
            <strong v-else>{{ props.row.site_name }}</strong>
          </q-td>
        </template>

        <template v-slot:body-cell-total="props">
          <q-td :props="props">
            <strong :class="props.row.isTotal ? 'text-primary text-subtitle2' : ''">
              {{ props.row.total }}
            </strong>
          </q-td>
        </template>

        <template v-slot:body-cell-online="props">
          <q-td :props="props">
            <span class="text-positive text-weight-bold">{{ props.row.online }}</span>
          </q-td>
        </template>

        <template v-slot:body-cell-offline_overdue="props">
          <q-td :props="props">
            <span :class="props.row.offline_overdue > 0 ? 'text-warning text-weight-bold' : 'text-grey-6'">
              {{ props.row.offline_overdue }}
            </span>
          </q-td>
        </template>

        <template v-slot:body-cell-outside_ad="props">
          <q-td :props="props">
            <span :class="props.row.outside_ad > 0 ? 'text-amber-5 text-weight-bold' : 'text-grey-6'">
              {{ props.row.outside_ad }}
            </span>
          </q-td>
        </template>

        <template v-slot:body-cell-in_maintenance="props">
          <q-td :props="props">
            <span :class="props.row.in_maintenance > 0 ? 'text-deep-orange-4 text-weight-bold' : 'text-grey-6'">
              {{ props.row.in_maintenance }}
            </span>
          </q-td>
        </template>

        <template v-slot:body-cell-loaned="props">
          <q-td :props="props">
            <span :class="props.row.loaned > 0 ? 'text-purple-4 text-weight-bold' : 'text-grey-6'">
              {{ props.row.loaned }}
            </span>
          </q-td>
        </template>

        <template v-slot:body-cell-patrimonio_pct="props">
          <q-td :props="props">
            <q-badge
              rounded
              :color="props.row.patrimonio_pct >= 80 ? 'positive' : props.row.patrimonio_pct > 0 ? 'amber-8' : 'grey-8'"
              text-color="white"
            >
              {{ props.row.with_patrimonio }} / {{ props.row.total }} ({{ props.row.patrimonio_pct }}%)
            </q-badge>
          </q-td>
        </template>
      </q-table>

      <!-- Mode B: Precision Asset / Compliance Detail Table (Clickable Rows -> Equipment Specs) -->
      <q-table
        v-else
        :rows="filteredRows"
        :columns="columns"
        row-key="row_key"
        dense
        flat
        bordered
        :loading="loading"
        :pagination="{ rowsPerPage: 50, sortBy: 'hostname' }"
        :rows-per-page-options="[25, 50, 100, 0]"
        binary-state-sort
        no-data-label="Nenhum equipamento encontrado para este relatório e filtro."
        class="trmm-fill-table trmm-rep-table trmm-rep-clickable-table"
        :table-class="$q.dark.isActive ? 'table-bgcolor-dark' : 'table-bgcolor'"
        @row-click="onReportRowClick"
      >
        <template v-slot:body-cell-patrimonio="props">
          <q-td :props="props">
            <q-badge v-if="props.row.patrimonio" color="teal-7" text-color="white" class="text-weight-bold">
              {{ props.row.patrimonio }}
            </q-badge>
            <span v-else class="text-caption text-grey-6">—</span>
          </q-td>
        </template>

        <template v-slot:body-cell-hostname="props">
          <q-td :props="props" style="max-width: 300px; white-space: normal">
            <div class="row items-center no-wrap" style="gap: 5px">
              <q-icon name="visibility" size="14px" style="color: #659B5E" />
              <span class="text-weight-bold trmm-eq-link">{{ props.row.hostname }}</span>
            </div>
            <div class="row items-center wrap" style="gap: 4px; margin-top: 2px">
              <q-badge
                v-if="props.row.ram_gb > 0"
                color="blue-grey-8"
                text-color="white"
                style="font-size: 9.5px"
              >
                {{ props.row.ram_gb }} GB RAM
              </q-badge>
              <q-badge
                v-if="props.row.monitors && props.row.monitors.length > 0"
                color="indigo-7"
                text-color="white"
                style="font-size: 9.5px"
              >
                {{ props.row.monitors.length }} {{ props.row.monitors.length === 1 ? "Tela" : "Telas" }}
              </q-badge>
              <q-badge
                v-if="props.row.category === 'monitor' && props.row.matched_agent_hostname"
                color="indigo-8"
                text-color="white"
                style="font-size: 9.5px"
              >
                PC: {{ props.row.matched_agent_hostname }}
              </q-badge>
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-lifecycle="props">
          <q-td :props="props" style="max-width: 260px; white-space: normal">
            <template v-if="props.row.lifecycle?.state === 'emprestado'">
              <div class="row items-center wrap" style="gap: 4px">
                <q-badge color="purple-7" text-color="white" class="text-weight-bold">
                  <q-icon name="handshake" size="11px" class="q-mr-xs" />
                  Emprestado: {{ props.row.lifecycle.borrower || "Pessoa não inf." }}
                </q-badge>
                <q-badge v-if="props.row.lifecycle.is_overdue" color="negative" text-color="white" style="font-size: 9.5px">
                  ATRASADO (+{{ props.row.lifecycle.days_overdue }}d)
                </q-badge>
              </div>
              <div v-if="props.row.lifecycle.expected_return_br || props.row.lifecycle.borrower_contact" class="text-caption text-grey-5" style="font-size: 10.5px">
                <span v-if="props.row.lifecycle.borrower_contact">{{ props.row.lifecycle.borrower_contact }}</span>
                <span v-if="props.row.lifecycle.borrower_contact && props.row.lifecycle.expected_return_br"> &bull; </span>
                <span v-if="props.row.lifecycle.expected_return_br">Prev: {{ props.row.lifecycle.expected_return_br }}</span>
              </div>
            </template>
            <template v-else-if="props.row.lifecycle?.state === 'manutencao'">
              <div class="row items-center wrap" style="gap: 4px">
                <q-badge color="deep-orange-7" text-color="white" class="text-weight-bold">
                  <q-icon name="build" size="11px" class="q-mr-xs" />
                  Manutenção{{ props.row.lifecycle.vendor ? `: ${props.row.lifecycle.vendor}` : "" }}
                </q-badge>
                <q-badge v-if="props.row.lifecycle.is_overdue" color="negative" text-color="white" style="font-size: 9.5px">
                  ATRASADO (+{{ props.row.lifecycle.days_overdue }}d)
                </q-badge>
              </div>
              <div v-if="props.row.lifecycle.ticket || props.row.lifecycle.expected_return_br" class="text-caption text-grey-5" style="font-size: 10.5px">
                <span v-if="props.row.lifecycle.ticket">OS: {{ props.row.lifecycle.ticket }}</span>
                <span v-if="props.row.lifecycle.ticket && props.row.lifecycle.expected_return_br"> &bull; </span>
                <span v-if="props.row.lifecycle.expected_return_br">Prev: {{ props.row.lifecycle.expected_return_br }}</span>
              </div>
            </template>
            <template v-else-if="props.row.category === 'celular_mobile' && props.row.mobile_presence">
              <q-badge
                :color="
                  props.row.mobile_presence.presence_state === 'na_unidade'
                    ? 'positive'
                    : props.row.mobile_presence.presence_state === 'fora_unidade'
                      ? 'deep-orange-8'
                      : 'blue-grey-7'
                "
                text-color="white"
              >
                {{ props.row.mobile_presence.presence_label }}
              </q-badge>
            </template>
            <span v-else class="text-caption text-grey-6">Em Operação</span>
          </q-td>
        </template>

        <template v-slot:body-cell-client_name="props">
          <q-td :props="props">
            <div class="row items-center no-wrap" style="gap: 4px">
              <q-badge
                :color="getEntityBadgeColor(props.row.client_name)"
                text-color="white"
                class="text-weight-bold"
              >
                {{ props.row.client_name }}
              </q-badge>
              <q-badge
                outline
                :color="getEntityBadgeColor(props.row.site_name)"
                class="text-weight-bold"
              >
                {{ props.row.site_name }}
              </q-badge>
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-category="props">
          <q-td :props="props">
            <q-badge
              :color="categoryColor(props.row.category)"
              text-color="white"
              style="border-radius: 5px; font-size: 11px"
            >
              {{ props.row.category_label }}
            </q-badge>
          </q-td>
        </template>

        <template v-slot:body-cell-monitor_status="props">
          <q-td :props="props">
            <q-badge
              v-if="props.row.monitor_status === 'online'"
              color="positive"
              text-color="white"
              label="Online"
            />
            <q-badge
              v-else-if="props.row.monitor_status === 'overdue'"
              color="deep-orange"
              text-color="white"
              label="Vencido"
            />
            <q-badge
              v-else-if="props.row.monitor_status === 'offline'"
              color="warning"
              text-color="black"
              label="Offline"
            />
            <q-badge
              v-else
              color="blue-grey-7"
              text-color="white"
              label="Inventário LAN"
            />
          </q-td>
        </template>

        <template v-slot:body-cell-local_ips="props">
          <q-td :props="props" style="white-space: normal">
            <template v-if="props.row.category === 'monitor' && (props.row.linked_pc?.hostname || props.row.matched_agent_hostname)">
              <div class="text-weight-bold text-teal-4">
                PC: {{ props.row.linked_pc?.hostname || props.row.matched_agent_hostname }}
              </div>
              <div class="text-caption text-grey-5" style="font-size: 10.5px">
                {{ props.row.linked_pc?.ip || "—" }}
                <span v-if="props.row.linked_pc?.total_screens"> &bull; Tela {{ props.row.linked_pc.screen_index }}/{{ props.row.linked_pc.total_screens }}</span>
              </div>
            </template>
            <span v-else>{{ props.row.local_ips }}</span>
          </q-td>
        </template>

        <template v-slot:body-cell-ad_status="props">
          <q-td :props="props">
            <q-badge
              v-if="props.row.ad_state === 'in_ad'"
              color="teal-7"
              text-color="white"
              :label="`No AD (${props.row.domain_name})`"
            />
            <q-badge
              v-else-if="props.row.ad_state === 'outside_ad'"
              color="amber-9"
              text-color="white"
              :label="`Fora do AD (${props.row.domain_name})`"
            />
            <q-badge
              v-else-if="props.row.ad_state === 'outside_ad_lan'"
              color="orange-9"
              text-color="white"
              label="Workgroup (Sem Agente)"
            />
            <q-badge
              v-else-if="props.row.ad_state === 'unknown'"
              color="grey-7"
              text-color="white"
              label="Não Verificado"
            />
            <span v-else class="text-caption text-grey-6">N/A</span>
          </q-td>
        </template>

        <template v-slot:body-cell-has_patches_pending="props">
          <q-td :props="props">
            <q-badge
              v-if="props.row.has_patches_pending === true"
              color="primary"
              text-color="white"
              label="Pendente"
            />
            <q-badge
              v-else-if="props.row.has_patches_pending === false"
              color="positive"
              outline
              label="Em Dia"
            />
            <span v-else class="text-caption text-grey-6">N/A</span>
          </q-td>
        </template>

        <template v-slot:body-cell-needs_reboot="props">
          <q-td :props="props">
            <q-badge
              v-if="props.row.needs_reboot === true"
              color="orange-9"
              text-color="white"
              label="Sim (Pendente)"
            />
            <q-badge
              v-else-if="props.row.needs_reboot === false"
              color="grey-7"
              outline
              label="Não"
            />
            <span v-else class="text-caption text-grey-6">N/A</span>
          </q-td>
        </template>

        <template v-slot:body-cell-version="props">
          <q-td :props="props">
            <span v-if="props.row.has_agent" class="text-caption">v{{ props.row.version }}</span>
            <span v-else class="text-caption text-grey-6">Sem Agente</span>
          </q-td>
        </template>
      </q-table>
    </div>

    <!-- Click-to-Inspect Equipment Specification & Lifecycle Modal -->
    <EquipmentSpecModal
      v-model="showSpecModal"
      :item="selectedSpecItem"
      @updated="onSpecUpdated"
    />
  </q-card>
</template>

<script>
import { ref, computed, watch, onMounted } from "vue";
import axios from "axios";
import {
  fetchFleetExecutiveSummary,
  fleetDomainMap,
  fetchInventoryAssets,
  getEntityBadgeColor,
} from "@/api/enhanced";
import EquipmentSpecModal from "@/components/modals/agents/EquipmentSpecModal.vue";
import { notifySuccess, notifyError } from "@/utils/notify";

const CATEGORY_LABELS = {
  ativo_monitorado: "Agente Tactical",
  monitor: "Monitor / Tela",
  celular_mobile: "Celular / Mobile",
  estacao_sem_agente: "Estação Sem Agente",
  ativo_rede: "Ativo de Rede",
  passivo_rede: "Passivo de Rede",
  equipamento_medico: "Equipamento Médico",
  impressora_periferico: "Impressora / CFTV",
  em_manutencao: "Em Manutenção",
  emprestado: "Emprestado",
};

const CATEGORY_COLORS = {
  ativo_monitorado: "primary",
  monitor: "indigo-7",
  celular_mobile: "pink-7",
  estacao_sem_agente: "amber-9",
  ativo_rede: "teal-7",
  passivo_rede: "indigo-6",
  equipamento_medico: "deep-purple-6",
  impressora_periferico: "cyan-8",
  em_manutencao: "deep-orange-7",
  emprestado: "purple-7",
};

function formatDateTimePt(isoVal) {
  if (!isoVal) return "—";
  const d = new Date(isoVal);
  if (Number.isNaN(d.getTime())) return String(isoVal);
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function cleanMakeModel(manuf, model, fallback) {
  const m1 = String(manuf || "").trim();
  const m2 = String(model || "").trim();
  if (m1 || m2) {
    if (m1 && m2 && m2.toLowerCase().startsWith(m1.toLowerCase())) {
      return m2;
    }
    return `${m1} ${m2}`.trim();
  }
  const fb = String(fallback || "").trim();
  if (!fb || fb.toLowerCase() === "unknown make/model") return "—";
  return fb;
}

function cleanSerial(val) {
  const s = String(val || "").trim();
  if (!s || s.toLowerCase() === "n/a" || s.toLowerCase() === "unknown" || s.toLowerCase() === "to be filled by o.e.m.") {
    return "—";
  }
  return s;
}

export default {
  name: "FleetReportsModal",
  components: {
    EquipmentSpecModal,
  },
  props: {
    initialReportType: {
      type: String,
      default: "all",
    },
    initialClient: {
      type: String,
      default: "Todos",
    },
    initialSite: {
      type: String,
      default: "Todos",
    },
  },
  emits: ["close"],
  setup(props) {
    const loading = ref(false);
    const allRows = ref([]);
    const selectedReportType = ref(props.initialReportType || "all");
    const selectedClient = ref(props.initialClient || "Todos");
    const selectedSite = ref(props.initialSite || "Todos");
    const selectedStatus = ref("all");
    const searchQuery = ref("");
    const includeAgentlessPcsInAd = ref(true);
    const showSpecModal = ref(false);
    const selectedSpecItem = ref(null);

    watch(
      () => props.initialReportType,
      (val) => {
        if (val) selectedReportType.value = val;
      },
    );

    const reportTypeOptions = [
      { label: "1. Inventário Geral da Frota (Completo)", value: "all", icon: "assessment" },
      { label: "2. Resumo Executivo por Empresa & Unidade", value: "unit_summary", icon: "apartment" },
      { label: "3. Conformidade Active Directory (AD vs. Workgroup)", value: "ad_compliance", icon: "domain" },
      { label: "4. Computadores Fora do Domínio AD (Workgroup)", value: "outside_ad", icon: "domain_disabled" },
      { label: "5. Patches Pendentes & Reinicialização Necessária", value: "patches_reboot", icon: "system_update_alt" },
      { label: "6. Saúde & Alertas (Checks com Falha / Vencidos)", value: "health_checks", icon: "health_and_safety" },
      { label: "7. Agentes Offline / Vencidos (Monitorados)", value: "offline_audit", icon: "cloud_off" },
      { label: "8. Equipamentos em Manutenção (Assistência Técnica)", value: "maintenance_control", icon: "build_circle" },
      { label: "9. Equipamentos Emprestados (Controle por Pessoa)", value: "loaned_equipment", icon: "handshake" },
      { label: "10. Monitores & Telas Conectadas (EDID)", value: "monitors_inventory", icon: "monitor" },
      { label: "11. Celulares & Dispositivos Móveis (Presença)", value: "mobile_fleet", icon: "smartphone" },
    ];

    const statusOptions = [
      { label: "Todos os Status", value: "all" },
      { label: "Em Manutenção (Assistência)", value: "manutencao" },
      { label: "Emprestados (Com Pessoas)", value: "emprestado" },
      { label: "Com Agente — Online", value: "online" },
      { label: "Com Agente — Offline", value: "offline" },
      { label: "Com Agente — Vencidos (Overdue)", value: "overdue" },
      { label: "Com Agente — Todos Monitorados", value: "with_agent" },
      { label: "Sem Agente (Inventário LAN / Rede / Clínico)", value: "agentless" },
    ];

    const activeReportMeta = computed(
      () =>
        reportTypeOptions.find((o) => o.value === selectedReportType.value) ||
        reportTypeOptions[0],
    );

    const columns = [
      { name: "patrimonio", label: "Patrimônio", field: "patrimonio", sortable: true, align: "left" },
      { name: "hostname", label: "Equipamento (Clique p/ Specs)", field: "hostname", sortable: true, align: "left" },
      { name: "client_name", label: "Empresa / Unidade", field: "client_name", sortable: true, align: "left" },
      { name: "category", label: "Classificação", field: "category_label", sortable: true, align: "left" },
      { name: "lifecycle", label: "Controle / Situação", field: "lifecycle_sort", sortable: true, align: "left" },
      { name: "sector_location", label: "Setor / Local", field: "sector_location", sortable: true, align: "left" },
      { name: "monitor_status", label: "Status", field: "monitor_status_label", sortable: true, align: "left" },
      { name: "ad_status", label: "Active Directory", field: "ad_label", sortable: true, align: "left" },
      { name: "logged_username", label: "Usuário", field: "logged_username", sortable: true, align: "left" },
      { name: "operating_system", label: "SO / Especificação Tela", field: "operating_system", sortable: true, align: "left" },
      { name: "local_ips", label: "IP Local / PC Vinculado", field: "local_ips", sortable: true, align: "left" },
      { name: "make_model", label: "Fabricante / Modelo", field: "make_model", sortable: true, align: "left" },
      { name: "serial_number", label: "Nº de Série", field: "serial_number", sortable: true, align: "left" },
      { name: "has_patches_pending", label: "Patches", field: "patches_label", sortable: true, align: "center" },
      { name: "needs_reboot", label: "Reboot", field: "reboot_label", sortable: true, align: "center" },
      { name: "version", label: "Agente", field: "version", sortable: true, align: "left" },
      { name: "last_seen_formatted", label: "Última Resposta", field: "last_seen_formatted", sortable: true, align: "left" },
    ];

    const unitSummaryColumns = [
      { name: "client_name", label: "Empresa / Cliente", field: "client_name", sortable: true, align: "left" },
      { name: "site_name", label: "Unidade / Filial", field: "site_name", sortable: true, align: "left" },
      { name: "total", label: "Total", field: "total", sortable: true, align: "right" },
      { name: "with_agent", label: "Com Agente", field: "with_agent", sortable: true, align: "right" },
      { name: "online", label: "Online", field: "online", sortable: true, align: "right" },
      { name: "offline_overdue", label: "Off / Venc.", field: "offline_overdue", sortable: true, align: "right" },
      { name: "monitors", label: "Monitores", field: "monitors", sortable: true, align: "right" },
      { name: "mobiles", label: "Celulares", field: "mobiles", sortable: true, align: "right" },
      { name: "in_maintenance", label: "Manut.", field: "in_maintenance", sortable: true, align: "right" },
      { name: "loaned", label: "Emprest.", field: "loaned", sortable: true, align: "right" },
      { name: "network", label: "Rede", field: "network", sortable: true, align: "right" },
      { name: "medical", label: "Médicos", field: "medical", sortable: true, align: "right" },
      { name: "printers", label: "Impr./CFTV", field: "printers", sortable: true, align: "right" },
      { name: "in_ad", label: "No AD", field: "in_ad", sortable: true, align: "right" },
      { name: "outside_ad", label: "Fora AD (PCs)", field: "outside_ad", sortable: true, align: "right" },
      { name: "patches_pending", label: "Patches", field: "patches_pending", sortable: true, align: "right" },
      { name: "patrimonio_pct", label: "Patrimônio", field: "patrimonio_pct", sortable: true, align: "center" },
    ];

    function onReportRowClick(_evt, row) {
      if (!row) return;
      selectedSpecItem.value = row;
      showSpecModal.value = true;
    }

    function onSpecUpdated() {
      loadReportData(false);
    }

    function categoryColor(cat) {
      return CATEGORY_COLORS[cat] || "blue-grey-7";
    }

    function selectUnitScope(client, site) {
      selectedClient.value = client;
      selectedSite.value = site;
    }

    async function loadReportData(force = false) {
      loading.value = true;
      try {
        const [, agentsRes, invRes] = await Promise.all([
          fetchFleetExecutiveSummary(force).catch(() => null),
          axios.get("/agents/"),
          fetchInventoryAssets().catch(() => null),
        ]);

        const invByAgent = {};
        const standaloneAssets = [];
        if (invRes && Array.isArray(invRes.items)) {
          for (const item of invRes.items) {
            if (item.agent_id) {
              invByAgent[item.agent_id] = item;
            } else {
              standaloneAssets.push(item);
            }
          }
        }

        const agentsList = Array.isArray(agentsRes?.data) ? agentsRes.data : [];
        const domainMap = fleetDomainMap.value || {};
        const merged = [];

        for (const a of agentsList) {
          const inv = invByAgent[a.agent_id] || null;
          const rawVer = String(a.version || "").trim();
          const hasAgent = inv
            ? Boolean(inv.has_agent)
            : rawVer !== "" && rawVer !== "0.1.0";

          const category =
            inv?.category || (hasAgent ? "ativo_monitorado" : "estacao_sem_agente");
          const categoryLabel =
            inv?.category_label || CATEGORY_LABELS[category] || category;

          const monitorStatus = hasAgent ? a.status || "offline" : "agentless";
          const monitorStatusLabel =
            monitorStatus === "online"
              ? "Online"
              : monitorStatus === "overdue"
                ? "Vencido"
                : monitorStatus === "offline"
                  ? "Offline"
                  : "Inventário LAN";

          const platLower = String(a.plat || "windows").toLowerCase();
          const isWindowsComputer =
            (category === "ativo_monitorado" || category === "estacao_sem_agente") &&
            platLower === "windows";

          const dInfo = domainMap[a.agent_id] || null;
          let adState = "na";
          let domainName = "—";
          let adLabel = "N/A";

          if (isWindowsComputer) {
            if (hasAgent) {
              if (dInfo && typeof dInfo.part_of_domain === "boolean") {
                if (dInfo.part_of_domain) {
                  adState = "in_ad";
                  domainName = dInfo.domain || "AD";
                  adLabel = `No AD (${domainName})`;
                } else {
                  adState = "outside_ad";
                  domainName = dInfo.domain || "WORKGROUP";
                  adLabel = `Fora do AD (${domainName})`;
                }
              } else {
                adState = "unknown";
                domainName = "—";
                adLabel = "Não Verificado";
              }
            } else {
              adState = "outside_ad_lan";
              domainName = "WORKGROUP";
              adLabel = "Workgroup (Sem Agente)";
            }
          }

          const patchesPending = hasAgent ? Boolean(a.has_patches_pending) : null;
          const needsReboot = hasAgent ? Boolean(a.needs_reboot) : null;
          const hasFailingChecks = hasAgent ? Boolean(a.checks?.has_failing_checks) : false;

          const makeModel = cleanMakeModel(
            inv?.manufacturer,
            inv?.model_name,
            a.make_model,
          );
          const osDisplay = hasAgent
            ? a.operating_system || inv?.operating_system || "—"
            : inv?.operating_system || inv?.asset_subtype || "Dispositivo LAN";
          const localIp = (inv?.ip_address || a.local_ips || "").trim() || "—";
          const serialNum = cleanSerial(inv?.serial_number || a.serial_number);
          const loggedUser = hasAgent
            ? (a.logged_username && a.logged_username !== "-" ? a.logged_username : "—")
            : "—";

          const lc = inv?.lifecycle || { state: "em_operacao", state_label: "Em Operação", is_overdue: false, summary_label: "", history: [] };
          const hw = inv?.hardware_specs || null;
          const cpuModel = Array.isArray(a.cpu_model) && a.cpu_model.length
            ? a.cpu_model
            : Array.isArray(hw?.cpu_model)
              ? hw.cpu_model
              : [];
          const ramGb = Number(hw?.total_ram_gb || 0);
          const physDisks = Array.isArray(a.physical_disks) && a.physical_disks.length
            ? a.physical_disks
            : Array.isArray(hw?.physical_disks)
              ? hw.physical_disks
              : [];

          merged.push({
            row_key: `agent:${a.agent_id}`,
            asset_id: inv?.asset_id ?? null,
            agent_id: a.agent_id,
            has_agent: hasAgent,
            hostname: a.hostname || inv?.name || "—",
            client_name: a.client_name || inv?.client_name || "—",
            site_name: a.site_name || inv?.site_name || "—",
            category,
            category_label: categoryLabel,
            asset_subtype: inv?.asset_subtype || (a.monitoring_type === "server" ? "Servidor" : "Estação / PC"),
            patrimonio: (inv?.patrimonio || "").trim(),
            sector_location: (inv?.sector_location || "").trim() || "—",
            responsible: (inv?.responsible || "").trim(),
            monitor_status: monitorStatus,
            monitor_status_label: monitorStatusLabel,
            lifecycle: lc,
            lifecycle_sort: lc.summary_label || lc.state_label || "Em Operação",
            ad_state: adState,
            domain_name: domainName,
            ad_label: adLabel,
            is_windows_computer: isWindowsComputer,
            logged_username: loggedUser,
            operating_system: osDisplay,
            local_ips: localIp,
            public_ip: hasAgent ? a.public_ip || "—" : "—",
            mac_address: (inv?.mac_address || "").trim(),
            make_model: makeModel,
            manufacturer: inv?.manufacturer || "",
            model_name: inv?.model_name || "",
            serial_number: serialNum,
            cpu_text: cpuModel.join(" / "),
            ram_gb: ramGb,
            graphics_text: a.graphics || hw?.graphics || "",
            physical_disks_text: physDisks.join(" | "),
            hardware_specs: {
              cpu_model: cpuModel,
              total_ram_gb: ramGb,
              graphics: a.graphics || hw?.graphics || "",
              physical_disks: physDisks,
              plat: a.plat || hw?.plat || "",
              goarch: a.goarch || hw?.goarch || "",
              version: hasAgent ? rawVer : "",
              boot_time: a.boot_time || hw?.boot_time || null,
              last_seen: hasAgent ? a.last_seen || "" : "",
              needs_reboot: Boolean(needsReboot),
              maintenance_mode: Boolean(a.maintenance_mode),
              monitoring_type: a.monitoring_type || "",
              description: a.description || "",
            },
            monitors: Array.isArray(inv?.monitors) ? inv.monitors : [],
            mobile_presence: null,
            extra_data: inv?.extra_data || {},
            matched_agent_hostname: a.hostname || "",
            has_patches_pending: patchesPending,
            patches_label:
              patchesPending === true ? "Pendente" : patchesPending === false ? "Em Dia" : "N/A",
            needs_reboot: needsReboot,
            reboot_label:
              needsReboot === true ? "Sim (Pendente)" : needsReboot === false ? "Não" : "N/A",
            has_failing_checks: hasFailingChecks,
            failing_checks_count: hasAgent ? Number(a.checks?.failing || 0) : 0,
            version: hasAgent ? rawVer : "",
            last_seen: hasAgent ? a.last_seen || "" : "",
            last_seen_formatted: hasAgent ? formatDateTimePt(a.last_seen) : "—",
            notes: (inv?.notes || "").trim(),
          });
        }

        // Also include standalone manual/passive/monitor/mobile/maintenance/loan inventory items so counts match Inventory 100%
        for (const item of standaloneAssets) {
          const category = item.category || "passivo_rede";
          const isLanPc = category === "estacao_sem_agente";
          const lc = item.lifecycle || { state: "em_operacao", state_label: "Em Operação", is_overdue: false, summary_label: "", history: [] };
          merged.push({
            row_key: item.row_key || `asset:${item.asset_id}`,
            asset_id: item.asset_id ?? null,
            agent_id: null,
            has_agent: false,
            hostname: item.name || "—",
            client_name: item.client_name || "—",
            site_name: item.site_name || "—",
            category,
            category_label: item.category_label || CATEGORY_LABELS[category] || category,
            asset_subtype: item.asset_subtype || "",
            patrimonio: (item.patrimonio || "").trim(),
            sector_location: (item.sector_location || "").trim() || "—",
            responsible: (item.responsible || "").trim(),
            monitor_status: "agentless",
            monitor_status_label:
              category === "celular_mobile" && item.mobile_presence
                ? item.mobile_presence.presence_label
                : category === "monitor"
                  ? item.status === "desconectado"
                    ? "Desconectado"
                    : "Monitor EDID"
                  : "Inventário LAN",
            lifecycle: lc,
            lifecycle_sort: lc.summary_label || lc.state_label || "Em Operação",
            ad_state: isLanPc ? "outside_ad_lan" : "na",
            domain_name: isLanPc ? "WORKGROUP" : "—",
            ad_label: isLanPc ? "Workgroup (Sem Agente)" : "N/A",
            is_windows_computer: isLanPc,
            logged_username: "—",
            operating_system: item.operating_system || item.asset_subtype || "—",
            local_ips:
              category === "monitor" && (item.linked_pc?.hostname || item.matched_agent_hostname)
                ? `PC: ${item.linked_pc?.hostname || item.matched_agent_hostname}${item.linked_pc?.ip ? ` (${item.linked_pc.ip})` : ""}`
                : (item.ip_address || "").trim() || "—",
            public_ip: "—",
            mac_address: (item.mac_address || "").trim(),
            make_model: cleanMakeModel(item.manufacturer, item.model_name, ""),
            manufacturer: item.manufacturer || "",
            model_name: item.model_name || "",
            serial_number: cleanSerial(item.serial_number),
            cpu_text: "",
            ram_gb: 0,
            graphics_text: "",
            physical_disks_text: "",
            hardware_specs: null,
            linked_pc: item.linked_pc || null,
            monitors: [],
            mobile_presence: item.mobile_presence || null,
            extra_data: item.extra_data || {},
            matched_agent_hostname: item.matched_agent_hostname || "",
            has_patches_pending: null,
            patches_label: "N/A",
            needs_reboot: null,
            reboot_label: "N/A",
            has_failing_checks: false,
            failing_checks_count: 0,
            version: "",
            last_seen: "",
            last_seen_formatted: "—",
            notes: (item.notes || "").trim(),
          });
        }

        allRows.value = merged;
      } catch (e) {
        notifyError("Erro ao carregar dados para o relatório.");
      } finally {
        loading.value = false;
      }
    }

    const clientOptions = computed(() => {
      const set = new Set(allRows.value.map((a) => a.client_name).filter((v) => v && v !== "—"));
      return ["Todos", ...Array.from(set).sort((a, b) => a.localeCompare(b))];
    });

    const siteOptions = computed(() => {
      const list =
        selectedClient.value === "Todos"
          ? allRows.value
          : allRows.value.filter((a) => a.client_name === selectedClient.value);
      const set = new Set(list.map((a) => a.site_name).filter((v) => v && v !== "—"));
      return ["Todos", ...Array.from(set).sort((a, b) => a.localeCompare(b))];
    });

    const unitQuickPills = computed(() => {
      const counts = new Map();
      for (const r of allRows.value) {
        const key = `${r.client_name}||${r.site_name}`;
        if (!counts.has(key)) {
          counts.set(key, { key, client: r.client_name, site: r.site_name, count: 0 });
        }
        counts.get(key).count += 1;
      }
      return Array.from(counts.values()).sort((a, b) =>
        `${a.client}/${a.site}`.localeCompare(`${b.client}/${b.site}`),
      );
    });

    const scopeLabel = computed(() => {
      if (selectedClient.value !== "Todos" && selectedSite.value !== "Todos") {
        return `${selectedClient.value} / ${selectedSite.value}`;
      }
      if (selectedClient.value !== "Todos") {
        return `${selectedClient.value} (Todas as Unidades)`;
      }
      if (selectedSite.value !== "Todos") {
        return `Unidade: ${selectedSite.value}`;
      }
      return "Todas as Empresas e Unidades";
    });

    const unitScopedRows = computed(() => {
      return allRows.value.filter((row) => {
        if (selectedClient.value !== "Todos" && row.client_name !== selectedClient.value) {
          return false;
        }
        if (selectedSite.value !== "Todos" && row.site_name !== selectedSite.value) {
          return false;
        }
        return true;
      });
    });

    const filteredRows = computed(() => {
      const q = (searchQuery.value || "").trim().toLowerCase();
      return unitScopedRows.value.filter((row) => {
        if (selectedStatus.value === "with_agent") {
          if (!row.has_agent) return false;
        } else if (selectedStatus.value === "manutencao") {
          if (row.lifecycle?.state !== "manutencao") return false;
        } else if (selectedStatus.value === "emprestado") {
          if (row.lifecycle?.state !== "emprestado") return false;
        } else if (selectedStatus.value !== "all" && row.monitor_status !== selectedStatus.value) {
          return false;
        }

        if (selectedReportType.value === "ad_compliance") {
          if (!row.is_windows_computer) return false;
          if (!includeAgentlessPcsInAd.value && !row.has_agent) return false;
        } else if (selectedReportType.value === "outside_ad") {
          if (!row.is_windows_computer) return false;
          if (includeAgentlessPcsInAd.value) {
            if (row.ad_state !== "outside_ad" && row.ad_state !== "outside_ad_lan") return false;
          } else if (row.ad_state !== "outside_ad") {
            return false;
          }
        } else if (selectedReportType.value === "patches_reboot") {
          if (!row.has_agent) return false;
          if (!row.has_patches_pending && !row.needs_reboot) return false;
        } else if (selectedReportType.value === "health_checks") {
          if (!row.has_agent) return false;
          if (!row.has_failing_checks && row.monitor_status !== "overdue") return false;
        } else if (selectedReportType.value === "offline_audit") {
          if (!row.has_agent) return false;
          if (row.monitor_status !== "offline" && row.monitor_status !== "overdue") return false;
        } else if (selectedReportType.value === "maintenance_control") {
          if (row.lifecycle?.state !== "manutencao") return false;
        } else if (selectedReportType.value === "loaned_equipment") {
          if (row.lifecycle?.state !== "emprestado") return false;
        } else if (selectedReportType.value === "monitors_inventory") {
          if (row.category !== "monitor" && !(row.monitors && row.monitors.length > 0)) return false;
        } else if (selectedReportType.value === "mobile_fleet") {
          if (row.category !== "celular_mobile") return false;
        }

        if (q) {
          const hay = [
            row.hostname,
            row.client_name,
            row.site_name,
            row.category_label,
            row.logged_username,
            row.responsible,
            row.operating_system,
            row.local_ips,
            row.public_ip,
            row.mac_address,
            row.domain_name,
            row.ad_label,
            row.make_model,
            row.serial_number,
            row.patrimonio,
            row.sector_location,
            row.cpu_text,
            row.lifecycle?.borrower,
            row.lifecycle?.borrower_contact,
            row.lifecycle?.vendor,
            row.lifecycle?.ticket,
            row.lifecycle?.reason,
            row.linked_pc?.hostname,
            row.linked_pc?.ip,
            row.matched_agent_hostname,
            row.notes,
          ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
    });

    const unitSummaryRows = computed(() => {
      const q = (searchQuery.value || "").trim().toLowerCase();
      const map = new Map();

      for (const r of unitScopedRows.value) {
        if (q) {
          const unitText = `${r.client_name} ${r.site_name}`.toLowerCase();
          if (!unitText.includes(q)) continue;
        }
        const key = `${r.client_name}||${r.site_name}`;
        if (!map.has(key)) {
          map.set(key, {
            key,
            client_name: r.client_name,
            site_name: r.site_name,
            total: 0,
            with_agent: 0,
            online: 0,
            offline: 0,
            overdue: 0,
            offline_overdue: 0,
            agentless: 0,
            monitors: 0,
            mobiles: 0,
            in_maintenance: 0,
            loaned: 0,
            network: 0,
            medical: 0,
            printers: 0,
            in_ad: 0,
            outside_ad: 0,
            patches_pending: 0,
            reboot_needed: 0,
            with_patrimonio: 0,
            patrimonio_pct: 0,
            isTotal: false,
          });
        }
        const g = map.get(key);
        g.total += 1;
        if (r.has_agent) {
          g.with_agent += 1;
          if (r.monitor_status === "online") g.online += 1;
          else if (r.monitor_status === "overdue") {
            g.overdue += 1;
            g.offline_overdue += 1;
          } else {
            g.offline += 1;
            g.offline_overdue += 1;
          }
          if (r.has_patches_pending) g.patches_pending += 1;
          if (r.needs_reboot) g.reboot_needed += 1;
        } else {
          g.agentless += 1;
        }
        if (r.category === "monitor") g.monitors += 1;
        if (r.category === "celular_mobile") g.mobiles += 1;
        if (r.lifecycle?.state === "manutencao") g.in_maintenance += 1;
        if (r.lifecycle?.state === "emprestado") g.loaned += 1;
        if (r.category === "ativo_rede" || r.category === "passivo_rede") g.network += 1;
        if (r.category === "equipamento_medico") g.medical += 1;
        if (r.category === "impressora_periferico") g.printers += 1;
        if (r.ad_state === "in_ad") g.in_ad += 1;
        if (r.ad_state === "outside_ad" || r.ad_state === "outside_ad_lan") g.outside_ad += 1;
        if (r.patrimonio) g.with_patrimonio += 1;
      }

      const list = Array.from(map.values())
        .map((g) => ({
          ...g,
          patrimonio_pct: g.total > 0 ? Math.round((g.with_patrimonio / g.total) * 100) : 0,
        }))
        .sort((a, b) =>
          `${a.client_name}/${a.site_name}`.localeCompare(`${b.client_name}/${b.site_name}`),
        );

      if (list.length > 1) {
        const totals = list.reduce(
          (acc, g) => ({
            ...acc,
            total: acc.total + g.total,
            with_agent: acc.with_agent + g.with_agent,
            online: acc.online + g.online,
            offline: acc.offline + g.offline,
            overdue: acc.overdue + g.overdue,
            offline_overdue: acc.offline_overdue + g.offline_overdue,
            agentless: acc.agentless + g.agentless,
            monitors: acc.monitors + g.monitors,
            mobiles: acc.mobiles + g.mobiles,
            in_maintenance: acc.in_maintenance + g.in_maintenance,
            loaned: acc.loaned + g.loaned,
            network: acc.network + g.network,
            medical: acc.medical + g.medical,
            printers: acc.printers + g.printers,
            in_ad: acc.in_ad + g.in_ad,
            outside_ad: acc.outside_ad + g.outside_ad,
            patches_pending: acc.patches_pending + g.patches_pending,
            reboot_needed: acc.reboot_needed + g.reboot_needed,
            with_patrimonio: acc.with_patrimonio + g.with_patrimonio,
          }),
          {
            key: "__total__",
            client_name: "TOTAL GERAL",
            site_name: `${list.length} unidades`,
            total: 0,
            with_agent: 0,
            online: 0,
            offline: 0,
            overdue: 0,
            offline_overdue: 0,
            agentless: 0,
            monitors: 0,
            mobiles: 0,
            in_maintenance: 0,
            loaned: 0,
            network: 0,
            medical: 0,
            printers: 0,
            in_ad: 0,
            outside_ad: 0,
            patches_pending: 0,
            reboot_needed: 0,
            with_patrimonio: 0,
            patrimonio_pct: 0,
            isTotal: true,
          },
        );
        totals.patrimonio_pct =
          totals.total > 0 ? Math.round((totals.with_patrimonio / totals.total) * 100) : 0;
        list.push(totals);
      }
      return list;
    });

    const kpiStats = computed(() => {
      let source = filteredRows.value;
      if (selectedReportType.value === "unit_summary") {
        const q = (searchQuery.value || "").trim().toLowerCase();
        source = q
          ? unitScopedRows.value.filter((r) =>
              `${r.client_name} ${r.site_name}`.toLowerCase().includes(q),
            )
          : unitScopedRows.value;
      }
      let withAgent = 0;
      let online = 0;
      let offline = 0;
      let overdue = 0;
      let agentless = 0;
      let monitors = 0;
      let mobiles = 0;
      let inMaintenance = 0;
      let loaned = 0;
      let overdueLifecycle = 0;
      let networkAndMedical = 0;
      let inAd = 0;
      let outsideAd = 0;
      let patchesPending = 0;
      let rebootNeeded = 0;
      let withPatrimonio = 0;

      for (const r of source) {
        if (r.has_agent) {
          withAgent += 1;
          if (r.monitor_status === "online") online += 1;
          else if (r.monitor_status === "overdue") overdue += 1;
          else offline += 1;
          if (r.has_patches_pending) patchesPending += 1;
          if (r.needs_reboot) rebootNeeded += 1;
        } else {
          agentless += 1;
        }
        if (r.category === "monitor") monitors += 1;
        if (r.category === "celular_mobile") mobiles += 1;
        if (r.lifecycle?.state === "manutencao") inMaintenance += 1;
        if (r.lifecycle?.state === "emprestado") loaned += 1;
        if (r.lifecycle?.is_overdue) overdueLifecycle += 1;
        if (
          r.category === "ativo_rede" ||
          r.category === "passivo_rede" ||
          r.category === "equipamento_medico"
        ) {
          networkAndMedical += 1;
        }
        if (r.ad_state === "in_ad") inAd += 1;
        if (r.ad_state === "outside_ad" || r.ad_state === "outside_ad_lan") outsideAd += 1;
        if (r.patrimonio) withPatrimonio += 1;
      }

      const total = source.length;
      return {
        total,
        withAgent,
        online,
        offline,
        overdue,
        agentless,
        monitors,
        mobiles,
        inMaintenance,
        loaned,
        overdueLifecycle,
        networkAndMedical,
        inAd,
        outsideAd,
        patchesPending,
        rebootNeeded,
        withPatrimonio,
        patrimonioPct: total > 0 ? Math.round((withPatrimonio / total) * 100) : 0,
      };
    });

    const exportRowCount = computed(() =>
      selectedReportType.value === "unit_summary"
        ? unitSummaryRows.value.filter((r) => !r.isTotal).length
        : filteredRows.value.length,
    );

    function buildScopeSlug() {
      const raw =
        selectedClient.value !== "Todos" && selectedSite.value !== "Todos"
          ? `${selectedClient.value}-${selectedSite.value}`
          : selectedClient.value !== "Todos"
            ? selectedClient.value
            : selectedSite.value !== "Todos"
              ? selectedSite.value
              : "Geral";
      return raw
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-zA-Z0-9_-]+/g, "-");
    }

    function exportCSV() {
      const escapeCell = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
      let lines = [];

      if (selectedReportType.value === "unit_summary") {
        const headers = [
          "Empresa/Cliente",
          "Unidade/Filial",
          "Total Equipamentos",
          "Com Agente Tactical",
          "Online",
          "Offline",
          "Vencidos (Overdue)",
          "Sem Agente (LAN/Manual)",
          "Monitores",
          "Celulares",
          "Em Manutencao",
          "Emprestados",
          "Ativos/Passivos Rede",
          "Equipamentos Medicos",
          "Impressoras/CFTV",
          "No Dominio AD (PCs)",
          "Fora do AD (PCs)",
          "Patches Pendentes",
          "Reboot Pendente",
          "Com Patrimonio",
          "% Patrimonio",
        ];
        lines = [headers.map(escapeCell).join(";")];
        for (const g of unitSummaryRows.value) {
          lines.push(
            [
              g.client_name,
              g.site_name,
              g.total,
              g.with_agent,
              g.online,
              g.offline,
              g.overdue,
              g.agentless,
              g.monitors,
              g.mobiles,
              g.in_maintenance,
              g.loaned,
              g.network,
              g.medical,
              g.printers,
              g.in_ad,
              g.outside_ad,
              g.patches_pending,
              g.reboot_needed,
              g.with_patrimonio,
              `${g.patrimonio_pct}%`,
            ]
              .map(escapeCell)
              .join(";"),
          );
        }
      } else {
        const headers = [
          "Patrimonio",
          "Equipamento/Hostname",
          "Empresa/Cliente",
          "Unidade/Site",
          "Classificacao",
          "Setor/Localizacao",
          "Responsavel",
          "Situacao Controle",
          "Emprestado Para / Assistencia",
          "Contato / OS",
          "Motivo / Defeito",
          "Data Inicio",
          "Previsao Retorno",
          "Atrasado",
          "Processador (CPU)",
          "Memoria RAM",
          "Monitores Conectados",
          "Monitoramento/Status",
          "Active Directory",
          "Dominio/Workgroup",
          "Usuario Logado",
          "SO / Funcao Clinica",
          "IP Local (LAN)",
          "IP Publico",
          "MAC",
          "Fabricante/Modelo",
          "Numero de Serie",
          "Patches",
          "Reboot",
          "Agente",
          "Ultima Resposta",
        ];
        lines = [headers.map(escapeCell).join(";")];
        for (const r of filteredRows.value) {
          const lc = r.lifecycle || {};
          const personOrVendor = lc.state === "emprestado" ? lc.borrower : lc.state === "manutencao" ? lc.vendor : "";
          const contactOrTicket = lc.state === "emprestado" ? lc.borrower_contact : lc.state === "manutencao" ? lc.ticket : "";
          const monsText =
            r.monitors && r.monitors.length > 0
              ? `${r.monitors.length} tela(s): ${r.monitors.map((m) => m.short_label).join(" | ")}`
              : r.category === "monitor" && r.matched_agent_hostname
                ? `PC: ${r.matched_agent_hostname}`
                : "-";
          lines.push(
            [
              r.patrimonio || "-",
              r.hostname,
              r.client_name,
              r.site_name,
              r.category_label,
              r.sector_location || "-",
              r.responsible || "-",
              lc.state_label || "Em Operacao",
              personOrVendor || "-",
              contactOrTicket || "-",
              lc.reason || "-",
              lc.started_at_br || "-",
              lc.expected_return_br || "-",
              lc.is_overdue ? `SIM (+${lc.days_overdue}d)` : "Nao",
              r.cpu_text || "-",
              r.ram_gb > 0 ? `${r.ram_gb} GB` : "-",
              monsText,
              r.monitor_status_label,
              r.ad_label,
              r.domain_name || "-",
              r.logged_username || "-",
              r.operating_system || "-",
              r.local_ips || "-",
              r.public_ip || "-",
              r.mac_address || "-",
              r.make_model || "-",
              r.serial_number || "-",
              r.patches_label,
              r.reboot_label,
              r.has_agent ? `v${r.version}` : "Sem Agente",
              r.last_seen_formatted || "-",
            ]
              .map(escapeCell)
              .join(";"),
          );
        }
      }

      const csvContent = "\uFEFF" + lines.join("\r\n");
      const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const dateStr = new Date().toISOString().slice(0, 10);
      a.href = url;
      a.download = `relatorio-${buildScopeSlug()}-${selectedReportType.value}-${dateStr}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      notifySuccess(`Relatório exportado (${exportRowCount.value} registro(s) — ${scopeLabel.value})!`);
    }

    function printReport() {
      const escHtml = (val) =>
        String(val ?? "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");

      const reportTitle = activeReportMeta.value.label;
      const nowStr = new Date().toLocaleString("pt-BR");

      let tableHeadHtml = "";
      let tableBodyHtml = "";

      if (selectedReportType.value === "unit_summary") {
        tableHeadHtml = `
          <tr>
            <th>Empresa</th>
            <th>Unidade</th>
            <th>Total</th>
            <th>Agentes</th>
            <th>Online</th>
            <th>Off/Venc.</th>
            <th>Monit.</th>
            <th>Celul.</th>
            <th>Manut.</th>
            <th>Emprest.</th>
            <th>Rede</th>
            <th>Médicos</th>
            <th>No AD</th>
            <th>Fora AD</th>
            <th>Patrimônio</th>
          </tr>`;
        tableBodyHtml = unitSummaryRows.value
          .map(
            (g) => `
          <tr${g.isTotal ? ' style="font-weight:700;background:#e2e8f0;"' : ""}>
            <td><strong>${escHtml(g.client_name)}</strong></td>
            <td>${escHtml(g.site_name)}</td>
            <td style="text-align:right"><strong>${g.total}</strong></td>
            <td style="text-align:right">${g.with_agent}</td>
            <td style="text-align:right">${g.online}</td>
            <td style="text-align:right">${g.offline_overdue}</td>
            <td style="text-align:right">${g.monitors}</td>
            <td style="text-align:right">${g.mobiles}</td>
            <td style="text-align:right">${g.in_maintenance}</td>
            <td style="text-align:right">${g.loaned}</td>
            <td style="text-align:right">${g.network}</td>
            <td style="text-align:right">${g.medical}</td>
            <td style="text-align:right">${g.in_ad}</td>
            <td style="text-align:right">${g.outside_ad}</td>
            <td style="text-align:center">${g.with_patrimonio}/${g.total} (${g.patrimonio_pct}%)</td>
          </tr>`,
          )
          .join("");
      } else {
        tableHeadHtml = `
          <tr>
            <th>Patrimônio</th>
            <th>Equipamento / Setor</th>
            <th>Empresa / Unidade</th>
            <th>Classificação</th>
            <th>Controle / Pessoa / Assistência</th>
            <th>Status</th>
            <th>SO / Função</th>
            <th>IP Local</th>
            <th>Fabricante / Modelo / Hardware</th>
            <th>Série / Telas</th>
          </tr>`;
        tableBodyHtml = filteredRows.value
          .map((r, idx) => {
            const lc = r.lifecycle || {};
            const lcHtml =
              lc.state === "emprestado"
                ? `<span class="tag-loan">EMPRESTADO</span> <b>${escHtml(lc.borrower || "—")}</b>${lc.borrower_contact ? `<br><small>${escHtml(lc.borrower_contact)}</small>` : ""}${lc.expected_return_br ? `<br><small>Prev: ${escHtml(lc.expected_return_br)}</small>` : ""}${lc.is_overdue ? ' <span class="tag-late">ATRASADO</span>' : ""}`
                : lc.state === "manutencao"
                  ? `<span class="tag-maint">MANUTENÇÃO</span> <b>${escHtml(lc.vendor || "Assistência")}</b>${lc.ticket ? ` (OS ${escHtml(lc.ticket)})` : ""}${lc.expected_return_br ? `<br><small>Prev: ${escHtml(lc.expected_return_br)}</small>` : ""}${lc.is_overdue ? ' <span class="tag-late">ATRASADO</span>' : ""}`
                  : "<span style=\"color:#64748b\">Em Operação</span>";
            const hwMini = [r.make_model, r.ram_gb > 0 ? `${r.ram_gb} GB RAM` : "", r.cpu_text ? r.cpu_text.slice(0, 42) : ""]
              .filter((v) => v && v !== "—")
              .join("<br>");
            const monHtml =
              r.monitors && r.monitors.length > 0
                ? `${r.monitors.length} tela(s): ${r.monitors.map((m) => escHtml(m.short_label)).join(", ")}`
                : r.category === "monitor" && r.matched_agent_hostname
                  ? `PC: ${escHtml(r.matched_agent_hostname)}`
                  : "—";
            return `
          <tr class="eq-row" onclick="toggleSpec(${idx})" title="Clique para expandir especificações completas">
            <td>${escHtml(r.patrimonio || "—")}</td>
            <td><strong>${escHtml(r.hostname)}</strong>${r.sector_location && r.sector_location !== "—" ? `<br><span style="color:#475569;font-size:8.5px">${escHtml(r.sector_location)}</span>` : ""}</td>
            <td>${escHtml(r.client_name)} / ${escHtml(r.site_name)}</td>
            <td>${escHtml(r.category_label)}</td>
            <td>${lcHtml}</td>
            <td>${escHtml(r.monitor_status_label)}</td>
            <td>${escHtml(r.operating_system)}</td>
            <td>${escHtml(r.local_ips)}</td>
            <td>${hwMini || "—"}</td>
            <td>${escHtml(r.serial_number)}<br><small style="color:#475569">${monHtml}</small></td>
          </tr>
          <tr id="spec-${idx}" class="spec-row" style="display:none">
            <td colspan="10">
              <div class="spec-box">
                <div><b>CPU:</b> ${escHtml(r.cpu_text || "—")}</div>
                <div><b>RAM:</b> ${r.ram_gb > 0 ? `${r.ram_gb} GB` : "—"}</div>
                <div><b>GPU:</b> ${escHtml(r.graphics_text || "—")}</div>
                <div><b>Discos:</b> ${escHtml(r.physical_disks_text || "—")}</div>
                <div><b>MAC / IP Público:</b> ${escHtml(r.mac_address || "—")} / ${escHtml(r.public_ip || "—")}</div>
                <div><b>AD / Usuário:</b> ${escHtml(r.ad_label)} (${escHtml(r.logged_username)})</div>
                <div><b>Responsável:</b> ${escHtml(r.responsible || "—")}</div>
                <div><b>Motivo / Obs.:</b> ${escHtml(lc.reason || r.notes || "—")}</div>
              </div>
            </td>
          </tr>`;
          })
          .join("");
      }

      const win = window.open("", "_blank");
      if (!win) {
        notifyError("Permita pop-ups no navegador para imprimir/salvar PDF.");
        return;
      }

      const k = kpiStats.value;
      win.document.write(`
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head>
          <meta charset="utf-8" />
          <title>${escHtml(reportTitle)} — ${escHtml(scopeLabel.value)}</title>
          <style>
            @page { size: landscape; margin: 9mm; }
            body { font-family: "Segoe UI", Arial, sans-serif; margin: 14px; color: #090C0B; }
            .toolbar { display: flex; justify-content: space-between; align-items: center; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 12px; margin-bottom: 10px; font-size: 11px; }
            .toolbar button { background: #1E332F; color: #fff; border: none; border-radius: 6px; padding: 6px 12px; cursor: pointer; font-weight: 600; margin-left: 6px; }
            .toolbar button.sec { background: #659B5E; }
            .hdr { background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff; padding: 12px 16px; border-radius: 8px; border-bottom: 4px solid #659B5E; display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 10px; }
            h1 { font-size: 15.5px; margin: 0 0 3px; color: #fff; }
            .meta { font-size: 10.5px; color: #99DDC8; }
            .kpis { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; margin-bottom: 10px; font-size: 10px; }
            .kpi { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; background: #f8fafc; }
            .kpi-lbl { font-size: 8.5px; text-transform: uppercase; color: #475569; font-weight: 700; }
            .kpi-val { font-size: 13px; font-weight: 800; color: #1E332F; margin-top: 2px; }
            table { width: 100%; border-collapse: collapse; font-size: 9px; }
            thead { display: table-header-group; }
            tr { page-break-inside: avoid; }
            th, td { border: 1px solid #cbd5e1; padding: 4px 5px; text-align: left; vertical-align: top; }
            th { background: #283F3B; color: #fff; font-weight: 600; }
            tr.eq-row { cursor: pointer; }
            tr.eq-row:hover { background: #ecfdf5 !important; }
            tr:nth-child(4n+1) { background: #f8fafc; }
            .spec-box { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px 10px; padding: 6px 8px; background: #f0fdf4; border-left: 3px solid #659B5E; font-size: 8.5px; }
            .tag-loan { background: #7c3aed; color: #fff; padding: 1px 4px; border-radius: 3px; font-size: 8px; font-weight: 700; }
            .tag-maint { background: #ea580c; color: #fff; padding: 1px 4px; border-radius: 3px; font-size: 8px; font-weight: 700; }
            .tag-late { background: #dc2626; color: #fff; padding: 1px 4px; border-radius: 3px; font-size: 8px; font-weight: 700; }
            .footer { margin-top: 10px; font-size: 9px; color: #64748b; text-align: right; }
            @media print { body { margin: 0; } .toolbar { display: none !important; } }
          </style>
        </head>
        <body>
          <div class="toolbar">
            <div>${selectedReportType.value === "unit_summary" ? "📊 <b>Resumo Executivo por Unidade</b> pronto para impressão ou salvamento em PDF." : "💡 <b>Dica:</b> Clique em qualquer equipamento na tabela para expandir ou recolher suas especificações técnicas antes de imprimir/salvar PDF."}</div>
            <div>
              ${selectedReportType.value === "unit_summary" ? "" : '<button class="sec" onclick="toggleAllSpecs()">Expandir / Recolher Specs</button>'}
              <button onclick="window.print()">🖨️ Imprimir / Salvar PDF</button>
            </div>
          </div>
          <div class="hdr">
            <div>
              <h1>Suporte CRD — ${escHtml(reportTitle)}</h1>
              <div class="meta"><strong>Escopo:</strong> ${escHtml(scopeLabel.value)} &bull; <strong>Gerado em:</strong> ${escHtml(nowStr)}</div>
            </div>
            <div class="meta" style="text-align:right"><strong>Registros Exatos:</strong> ${exportRowCount.value}</div>
          </div>
          <div class="kpis">
            <div class="kpi"><div class="kpi-lbl">Total no Escopo</div><div class="kpi-val">${k.total}</div></div>
            <div class="kpi"><div class="kpi-lbl">Online / Offline</div><div class="kpi-val">${k.online} / ${k.offline + k.overdue}</div></div>
            <div class="kpi"><div class="kpi-lbl">Monitores / Celulares</div><div class="kpi-val">${k.monitors} / ${k.mobiles}</div></div>
            <div class="kpi"><div class="kpi-lbl">Em Manutenção</div><div class="kpi-val" style="color:#ea580c">${k.inMaintenance}</div></div>
            <div class="kpi"><div class="kpi-lbl">Emprestados</div><div class="kpi-val" style="color:#7c3aed">${k.loaned}</div></div>
            <div class="kpi"><div class="kpi-lbl">AD / Fora AD</div><div class="kpi-val">${k.inAd} / ${k.outsideAd}</div></div>
            <div class="kpi"><div class="kpi-lbl">Com Patrimônio</div><div class="kpi-val" style="color:#659B5E">${k.withPatrimonio} (${k.patrimonioPct}%)</div></div>
          </div>
          <table>
            <thead>${tableHeadHtml}</thead>
            <tbody>${tableBodyHtml}</tbody>
          </table>
          <div class="footer">Relatório oficial gerado pelo Suporte CRD (Gestão &amp; Inventário de TI) em ${escHtml(nowStr)}</div>
          <script>
            var allExpanded = false;
            function toggleSpec(i) {
              var el = document.getElementById("spec-" + i);
              if (el) el.style.display = el.style.display === "none" ? "table-row" : "none";
            }
            function toggleAllSpecs() {
              allExpanded = !allExpanded;
              var rows = document.querySelectorAll(".spec-row");
              for (var i = 0; i < rows.length; i++) {
                rows[i].style.display = allExpanded ? "table-row" : "none";
              }
            }
          <\/script>
        </body>
        </html>
      `);
      win.document.close();
    }

    onMounted(() => {
      loadReportData(true);
    });

    return {
      loading,
      allRows,
      selectedReportType,
      selectedClient,
      selectedSite,
      selectedStatus,
      searchQuery,
      includeAgentlessPcsInAd,
      reportTypeOptions,
      statusOptions,
      activeReportMeta,
      clientOptions,
      siteOptions,
      unitQuickPills,
      scopeLabel,
      columns,
      unitSummaryColumns,
      filteredRows,
      unitSummaryRows,
      kpiStats,
      exportRowCount,
      categoryColor,
      getEntityBadgeColor,
      selectUnitScope,
      loadReportData,
      exportCSV,
      printReport,
      showSpecModal,
      selectedSpecItem,
      onReportRowClick,
      onSpecUpdated,
    };
  },
};
</script>

<style scoped>
.trmm-reports-card {
  height: 100vh;
  max-height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.trmm-reports-card--dark {
  background: #0f141d;
}

.trmm-reports-card--light {
  background: #f8fafc;
}

.trmm-rep-header {
  flex: 0 0 auto;
  background: linear-gradient(135deg, #1E332F 0%, #283F3B 65%, #3C504D 100%);
  gap: 8px 12px;
}

.trmm-rep-hdr-badge {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.22);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.trmm-rep-hdr-btn {
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.1);
  padding: 2px 10px;
}

.trmm-rep-hdr-btn:hover {
  background: rgba(255, 255, 255, 0.2);
}

.trmm-rep-filters {
  flex: 0 0 auto;
}

.trmm-rep-filters--dark {
  background: rgba(15, 23, 42, 0.5);
}

.trmm-rep-filters--light {
  background: #ffffff;
}

.trmm-unit-pill {
  border-radius: 999px !important;
  padding: 2px 10px !important;
  min-height: 26px !important;
  font-size: 11.5px !important;
  font-weight: 500;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(148, 163, 184, 0.1);
}

.trmm-unit-pill--active {
  background: var(--q-primary, #1976d2) !important;
  border-color: var(--q-primary, #1976d2) !important;
  color: #ffffff !important;
  font-weight: 600;
}

.trmm-unit-pill-cnt {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  background: rgba(0, 0, 0, 0.22);
}

body.body--light .trmm-unit-pill:not(.trmm-unit-pill--active) .trmm-unit-pill-cnt {
  background: rgba(15, 23, 42, 0.1);
  color: #0f172a;
}

.trmm-accuracy-bar {
  border-radius: 8px;
  border: 1px solid rgba(45, 212, 191, 0.25);
  gap: 8px;
}

.trmm-accuracy-bar--dark {
  background: rgba(13, 148, 136, 0.12);
}

.trmm-accuracy-bar--light {
  background: rgba(13, 148, 136, 0.08);
}

.trmm-kpi-mini {
  padding: 6px 10px;
  border-radius: 9px;
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.trmm-kpi-mini--dark {
  background: rgba(20, 26, 36, 0.85);
}

.trmm-kpi-mini--light {
  background: #f8fafc;
  border-color: rgba(15, 23, 42, 0.1);
}

.trmm-kpi-mini-lbl {
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

body.body--light .trmm-kpi-mini-lbl {
  color: #64748b;
}

.trmm-kpi-mini-val {
  font-size: 18px;
  font-weight: 800;
  line-height: 1.25;
}

.trmm-kpi-mini--alert {
  border-color: rgba(239, 68, 68, 0.65) !important;
}

.trmm-click-hint {
  border-radius: 8px;
  border: 1px solid rgba(101, 155, 94, 0.35);
  gap: 8px;
}

.trmm-click-hint--dark {
  background: rgba(40, 63, 59, 0.35);
}

.trmm-click-hint--light {
  background: rgba(101, 155, 94, 0.08);
}

.trmm-rep-clickable-table :deep(tbody tr) {
  cursor: pointer;
  transition: background-color 0.14s ease;
}

.trmm-rep-clickable-table :deep(tbody tr:hover) {
  background: rgba(101, 155, 94, 0.14) !important;
}

.trmm-eq-link {
  text-decoration: underline;
  text-decoration-color: rgba(153, 221, 200, 0.45);
  text-underline-offset: 2px;
}

.trmm-rep-table :deep(thead tr th) {
  position: sticky;
  top: 0;
  z-index: 2;
}
</style>
