<template>
  <q-card
    class="trmm-ad-card column no-wrap"
    :class="$q.dark.isActive ? 'trmm-ad-card--dark text-white' : 'trmm-ad-card--light text-dark'"
  >
    <!-- Executive Corporate Header -->
    <div class="trmm-ad-header row items-center justify-between wrap q-px-md q-py-sm">
      <div class="row items-center no-wrap" style="gap: 10px; min-width: 240px">
        <div class="trmm-ad-hdr-badge">
          <q-icon name="account_tree" size="22px" style="color: #99DDC8" />
        </div>
        <div>
          <div class="row items-center wrap" style="gap: 8px">
            <span class="text-subtitle1 text-weight-bold text-white" style="line-height: 1.2">
              Auditoria Active Directory &times; Suporte CRD
            </span>
            <q-badge
              v-if="report?.domain"
              style="background: rgba(153, 221, 200, 0.18); color: #99DDC8; border: 1px solid rgba(153, 221, 200, 0.35); font-weight: 700"
            >
              {{ report.domain }}
            </q-badge>
          </div>
          <div class="text-caption" style="color: rgba(226, 232, 240, 0.8); line-height: 1.2">
            Encontre máquinas novas do AD, filtre por setor/OU e instale o agente remotamente sem sair do painel
          </div>
        </div>
      </div>

      <div class="row items-center wrap" style="gap: 6px">
        <q-btn
          dense
          unelevated
          no-caps
          style="background: #659B5E; color: #ffffff; border-radius: 7px"
          icon="refresh"
          label="Atualizar AD"
          class="q-px-sm"
          :loading="loading"
          @click="loadAudit()"
        >
          <q-tooltip>Consultar o Active Directory em tempo real</q-tooltip>
        </q-btn>

        <q-btn-dropdown
          dense
          outline
          no-caps
          color="teal-2"
          icon="policy"
          label="GPO / Scripts / DC"
          class="q-px-xs"
          style="border-radius: 7px"
        >
          <q-list dense style="min-width: 270px">
            <q-item
              clickable
              v-close-popup
              :disable="!selectedClient || !selectedSite || !selectedProbeId || publishingGpo"
              @click="onPublishGpoFromProbe"
            >
              <q-item-section avatar style="min-width: 32px">
                <q-icon name="publish" color="deep-purple-4" />
              </q-item-section>
              <q-item-section>
                <q-item-label class="text-weight-medium">Publicar GPO no AD (Automático)</q-item-label>
                <q-item-label caption>Publica no NETLOGON e vincula GPO na raiz</q-item-label>
              </q-item-section>
            </q-item>

            <q-item
              clickable
              v-close-popup
              :disable="!selectedClient || !selectedSite || downloadingDcScript"
              @click="onDownloadAllInOneDcScript"
            >
              <q-item-section avatar style="min-width: 32px">
                <q-icon name="terminal" color="amber-6" />
              </q-item-section>
              <q-item-section>
                <q-item-label class="text-weight-medium">Script Completo DC (.ps1)</q-item-label>
                <q-item-label caption>Executar como Admin direto no Controlador AD</q-item-label>
              </q-item-section>
            </q-item>

            <q-item
              clickable
              v-close-popup
              :disable="!selectedClient || !selectedSite || downloadingGpo"
              @click="downloadFixedGpoScript"
            >
              <q-item-section avatar style="min-width: 32px">
                <q-icon name="description" color="light-blue-4" />
              </q-item-section>
              <q-item-section>
                <q-item-label class="text-weight-medium">Baixar Script GPO (.ps1)</q-item-label>
                <q-item-label caption>Install-TacticalRMM.ps1 para Startup Script</q-item-label>
              </q-item-section>
            </q-item>

            <q-separator />

            <q-item clickable v-close-popup @click="showLdapOverride = !showLdapOverride">
              <q-item-section avatar style="min-width: 32px">
                <q-icon name="hub" color="teal-4" />
              </q-item-section>
              <q-item-section>
                <q-item-label class="text-weight-medium">
                  {{ showLdapOverride ? "Ocultar Conexão Direta DC" : "Conectar via IP do DC (LDAP)" }}
                </q-item-label>
                <q-item-label caption>Informar IP do servidor AD manualmente</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>
        </q-btn-dropdown>

        <q-btn
          dense
          unelevated
          no-caps
          style="background: #99DDC8; color: #1E332F; font-weight: 700; border-radius: 7px"
          icon="download"
          :label="`Excel (${filteredRows.length})`"
          class="q-px-sm"
          :disable="!filteredRows.length"
          @click="exportCsv"
        />

        <q-btn dense flat round icon="close" color="white" v-close-popup @click="$emit('close')">
          <q-tooltip>Fechar</q-tooltip>
        </q-btn>
      </div>
    </div>
    <div style="height: 3px; flex: 0 0 auto; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

    <!-- Optional Direct DC / LDAP Override Panel -->
    <div
      v-if="showLdapOverride"
      class="q-px-md q-py-xs"
      :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-grey-2'"
      style="flex: 0 0 auto; border-bottom: 1px solid rgba(148, 163, 184, 0.2)"
    >
      <div class="row items-center q-col-gutter-xs">
        <div class="col-12 col-sm-3">
          <q-select
            v-model="selectedProbeId"
            dense
            options-dense
            outlined
            use-input
            fill-input
            hide-selected
            input-debounce="0"
            emit-value
            map-options
            :options="filteredProbeOptions"
            label="Agente de Consulta LDAP"
            @filter="filterProbeOptions"
            @update:model-value="loadAudit"
          />
        </div>
        <div class="col-12 col-sm-3">
          <q-input
            v-model="ldapServer"
            dense
            outlined
            autocomplete="off"
            name="ad_ldap_host_field"
            label="IP / FQDN do Controlador AD"
            placeholder="Ex: 10.10.x.x"
          />
        </div>
        <div class="col-6 col-sm-2">
          <q-input
            v-model="pushUsername"
            dense
            outlined
            autocomplete="off"
            name="ad_ldap_admin_user"
            :readonly="!credInputsUnlocked"
            label="Admin AD (ex: DOMINIO\admin)"
            placeholder="DOMINIO\Administrador"
            @focus="credInputsUnlocked = true"
          />
        </div>
        <div class="col-6 col-sm-2">
          <q-input
            v-model="pushPassword"
            dense
            outlined
            autocomplete="new-password"
            name="ad_ldap_admin_pass"
            :readonly="!credInputsUnlocked"
            :type="showPassword ? 'text' : 'password'"
            label="Senha Admin AD"
            @focus="credInputsUnlocked = true"
          />
        </div>
        <div class="col-12 col-sm-2">
          <q-btn
            unelevated
            no-caps
            color="amber-8"
            icon="search"
            label="Consultar DC"
            class="full-width"
            :loading="loading"
            @click="loadAudit()"
          />
        </div>
      </div>
    </div>

    <!-- Error Banner -->
    <div v-if="errorMsg" class="q-px-md q-pt-sm" style="flex: 0 0 auto">
      <q-banner rounded dense class="bg-negative text-white">
        <template v-slot:avatar>
          <q-icon name="error_outline" />
        </template>
        <div class="text-weight-bold">{{ errorMsg }}</div>
        <div class="text-caption">
          Selecione outro agente AD em "GPO / Scripts / DC → Conectar via IP do DC" ou baixe o Script Completo DC (.ps1).
        </div>
      </q-banner>
    </div>

    <!-- Initial Loading State -->
    <div v-if="loading && !report" class="col flex flex-center column q-pa-xl">
      <q-spinner-gears size="48px" style="color: #659B5E" />
      <div class="text-subtitle2 q-mt-md">
        Consultando árvore completa do Active Directory (OUs, Setores e Último Logon)...
      </div>
    </div>

    <!-- Main Organized Content -->
    <template v-if="report">
      <!-- Top Controls Strip: KPIs + Smart Filters -->
      <div
        class="q-px-md q-pt-sm q-pb-xs"
        :class="$q.dark.isActive ? 'trmm-ad-controls--dark' : 'trmm-ad-controls--light'"
        style="flex: 0 0 auto"
      >
        <!-- 6 Clickable Executive KPI Cards -->
        <div class="row q-col-gutter-xs q-mb-xs">
          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, statusFilter === 'all' && activityFilter === 'all' ? 'trmm-ad-kpi--active' : '']"
              @click="applyQuickPreset('all', 'all')"
            >
              <div class="trmm-ad-kpi-lbl">Total no AD</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val">{{ report.summary.total_ad }}</span>
                <span class="text-caption text-grey-5">{{ report.summary.enabled_ad }} ativos</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, statusFilter === 'present' ? 'trmm-ad-kpi--active' : '']"
              @click="applyQuickPreset('present', 'all')"
            >
              <div class="trmm-ad-kpi-lbl">Já no Tactical</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val text-positive">{{ report.summary.present_in_tactical }}</span>
                <span class="text-caption text-grey-5">
                  <span class="text-positive">{{ report.summary.online_in_tactical }} on</span> / {{ report.summary.offline_in_tactical }} off
                </span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, statusFilter === 'missing' && activityFilter === 'active_90d' ? 'trmm-ad-kpi--active' : '']"
              @click="applyQuickPreset('missing', 'active_90d')"
            >
              <div class="trmm-ad-kpi-lbl">Faltando Ativos (&le;90d)</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val text-amber-5">{{ countMissingActive90d }}</span>
                <span class="text-caption text-grey-5">prioridade</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, statusFilter === 'missing' && activityFilter === 'recent_7d' ? 'trmm-ad-kpi--active' : '']"
              @click="applyQuickPreset('missing', 'recent_7d')"
            >
              <div class="trmm-ad-kpi-lbl">Novos / Recentes (&le;7d)</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val" style="color: #99DDC8">{{ countMissingRecent7d }}</span>
                <span class="text-caption text-grey-5">últimos 7 dias</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, statusFilter === 'missing' && activityFilter === 'stale_90d' ? 'trmm-ad-kpi--active' : '']"
              @click="applyQuickPreset('missing', 'stale_90d')"
            >
              <div class="trmm-ad-kpi-lbl">Obsoletos AD (&gt;90d)</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val text-grey-5">{{ countMissingStale90d }}</span>
                <span class="text-caption text-grey-5">antigos</span>
              </div>
            </div>
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <div
              class="trmm-ad-kpi cursor-pointer"
              :class="[kpiCardClass, selectedFolder === 'Computers' ? 'trmm-ad-kpi--active' : '']"
              @click="toggleComputersContainer"
            >
              <div class="trmm-ad-kpi-lbl">Pasta Computers (CN)</div>
              <div class="row items-baseline justify-between">
                <span class="trmm-ad-kpi-val text-orange-4">{{ report.summary.default_container_missing }}</span>
                <span class="text-caption text-grey-5">sem GPO OU</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Clean Unified Filter Bar -->
        <div class="row q-col-gutter-xs items-center">
          <div class="col-12 col-sm-6 col-md-3">
            <q-input
              v-model="search"
              dense
              outlined
              clearable
              placeholder="Buscar PC (ex: RH, CRD-00...), setor, SO..."
            >
              <template v-slot:prepend>
                <q-icon name="search" color="primary" size="18px" />
              </template>
            </q-input>
          </div>

          <div class="col-6 col-sm-3 col-md-2">
            <q-select
              v-model="statusFilter"
              dense
              outlined
              emit-value
              map-options
              :options="statusFilterOptions"
              label="Situação no Tactical"
            />
          </div>

          <div class="col-6 col-sm-3 col-md-2">
            <q-select
              v-model="activityFilter"
              dense
              outlined
              emit-value
              map-options
              :options="activityFilterOptions"
              label="Atividade no AD"
            />
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <q-select
              v-model="selectedFolder"
              dense
              outlined
              emit-value
              map-options
              :options="folderSelectOptions"
              label="Pasta Raiz (AD)"
              @update:model-value="selectedSubOu = '__ALL__'"
            />
          </div>

          <div class="col-6 col-sm-4 col-md-2">
            <q-select
              v-model="selectedSubOu"
              dense
              outlined
              emit-value
              map-options
              :options="subOuSelectOptions"
              label="Setor / Sub-OU"
            />
          </div>

          <div class="col-12 col-sm-4 col-md-1 row items-center justify-end no-wrap" style="gap: 4px">
            <q-checkbox v-model="onlyEnabled" dense size="sm" label="Ativos AD">
              <q-tooltip>Ocultar contas de computador desativadas no Active Directory</q-tooltip>
            </q-checkbox>
          </div>
        </div>

        <!-- Compact Context Info + Collapsible AD Diagnostics -->
        <div class="row items-center justify-between wrap q-mt-xs" style="gap: 6px">
          <div class="row items-center wrap" style="gap: 6px">
            <span class="text-caption text-weight-medium" style="color: #99DDC8">
              Exibindo <b>{{ filteredRows.length }}</b> computador(es) — ordenados pelos <b>mais recentes no AD primeiro</b>
            </span>
            <q-btn
              v-if="hasActiveFilters"
              dense
              flat
              no-caps
              size="xs"
              color="amber-4"
              icon="filter_alt_off"
              label="Limpar filtros"
              @click="resetFilters"
            />
          </div>

          <div class="row items-center wrap" style="gap: 6px">
            <q-btn
              v-if="report.diagnostics && report.diagnostics.length"
              dense
              flat
              no-caps
              size="xs"
              color="amber-4"
              :icon="showDiagnostics ? 'expand_less' : 'info'"
              :label="`${report.diagnostics.length} aviso(s) de GPO/AD`"
              @click="showDiagnostics = !showDiagnostics"
            />
            <span class="text-caption text-grey-5">
              Consulta via: <b>{{ report.probe_agent?.hostname || "—" }}</b>
            </span>
          </div>
        </div>

        <q-slide-transition>
          <div v-if="showDiagnostics && report.diagnostics && report.diagnostics.length" class="q-mt-xs q-gutter-y-xs">
            <div
              v-for="(diag, idx) in report.diagnostics"
              :key="idx"
              class="q-px-sm q-py-xs text-caption"
              style="border-radius: 6px; background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.4)"
            >
              <q-icon name="info" color="amber-5" size="14px" class="q-mr-xs" />
              {{ diag }}
            </div>
          </div>
        </q-slide-transition>
      </div>

      <q-separator />

      <!-- Single Sticky-Header Scrollable Table (Maximum Screen Height!) -->
      <div class="col q-px-md q-py-xs overflow-hidden" style="flex: 1 1 0%; min-height: 0; display: flex; flex-direction: column">
        <q-table
          dense
          flat
          bordered
          row-key="distinguished_name"
          selection="multiple"
          v-model:selected="selectedRows"
          :rows="filteredRows"
          :columns="columns"
          v-model:pagination="tablePagination"
          :rows-per-page-options="[25, 50, 100, 0]"
          rows-per-page-label="Linhas por página:"
          no-data-label="Nenhum computador encontrado com os filtros selecionados. Tente mudar 'Atividade no AD' para 'Qualquer data'."
          class="trmm-ad-table"
          style="flex: 1 1 auto; min-height: 0; height: 100%"
        >
          <template v-slot:body-cell-name="props">
            <q-td :props="props">
              <div class="row items-center no-wrap" style="gap: 5px">
                <q-icon
                  :name="props.row.is_dc ? 'dns' : 'computer'"
                  size="15px"
                  :color="props.row.sync_state === 'online' ? 'positive' : props.row.sync_state === 'missing' ? 'amber-5' : 'grey-5'"
                />
                <span class="text-weight-bold">{{ props.row.name }}</span>
                <q-badge v-if="props.row.is_dc" color="purple-7" text-color="white" style="font-size: 9.5px">DC</q-badge>
                <q-badge v-if="!props.row.enabled" color="grey-7" text-color="white" style="font-size: 9.5px">Desativado</q-badge>
                <q-badge
                  v-if="props.row.days_since_logon !== null && props.row.days_since_logon <= 7 && !props.row.in_tactical"
                  style="background: #659B5E; color: #fff; font-size: 9.5px"
                >
                  NOVO / RECENTE
                </q-badge>
              </div>
              <div v-if="props.row.dns_hostname && props.row.dns_hostname.toUpperCase() !== props.row.name.toUpperCase()" class="text-caption text-grey-5" style="font-size: 10.5px">
                {{ props.row.dns_hostname }}
              </div>
            </q-td>
          </template>

          <template v-slot:body-cell-folder_path="props">
            <q-td :props="props" style="max-width: 280px; white-space: normal">
              <div class="row items-center wrap" style="gap: 4px">
                <span class="text-weight-medium">{{ formatCleanFolderPath(props.row.folder_path) }}</span>
                <q-badge
                  v-if="props.row.is_default_container"
                  outline
                  color="amber-6"
                  style="font-size: 9.5px"
                >
                  CN=Computers
                  <q-tooltip>Container padrão do AD: GPO vinculada apenas em OUs não aplica aqui</q-tooltip>
                </q-badge>
              </div>
            </q-td>
          </template>

          <template v-slot:body-cell-sync_state="props">
            <q-td :props="props">
              <q-badge v-if="props.row.sync_state === 'missing'" color="deep-orange-8" text-color="white">
                Faltando no Tactical
              </q-badge>
              <q-badge v-else-if="props.row.sync_state === 'online'" color="positive" text-color="white">
                Online ({{ props.row.tactical_site || "Tactical" }})
              </q-badge>
              <q-badge v-else color="amber-8" text-color="black">
                {{ props.row.sync_state === "overdue" ? "Vencido" : "Offline" }} ({{ props.row.tactical_site || "Tactical" }})
              </q-badge>
            </q-td>
          </template>

          <template v-slot:body-cell-operating_system="props">
            <q-td :props="props">
              <span class="text-caption">{{ props.row.operating_system || "—" }}</span>
            </q-td>
          </template>

          <template v-slot:body-cell-last_logon="props">
            <q-td :props="props">
              <template v-if="props.row.last_logon">
                <q-badge
                  :color="logonRecencyColor(props.row.days_since_logon)"
                  :text-color="props.row.days_since_logon !== null && props.row.days_since_logon <= 90 && props.row.days_since_logon > 30 ? 'black' : 'white'"
                  style="font-size: 10.5px"
                >
                  {{ formatLogonRecency(props.row.days_since_logon) }}
                </q-badge>
                <span class="text-caption text-grey-5 q-ml-xs" style="font-size: 10.5px">
                  {{ formatBrDate(props.row.last_logon) }}
                </span>
              </template>
              <span v-else class="text-caption text-grey-6">Sem logon</span>
            </q-td>
          </template>

          <template v-slot:body-cell-actions="props">
            <q-td :props="props" class="text-right no-wrap">
              <q-btn
                dense
                size="sm"
                unelevated
                no-caps
                :style="props.row.in_tactical ? '' : 'background: #659B5E; color: #fff'"
                :color="props.row.in_tactical ? 'blue-grey-7' : undefined"
                icon="install_desktop"
                :label="pushingRowName === props.row.name ? 'Instalando...' : props.row.in_tactical ? 'Reparar' : 'Instalar'"
                class="q-px-sm"
                :loading="pushingRowName === props.row.name"
                :disable="!selectedSite || (pushLoading && pushingRowName !== props.row.name)"
                @click="runPushInstall([props.row], props.row.in_tactical)"
              >
                <template v-slot:loading>
                  <q-spinner-dots color="white" size="16px" />
                </template>
                <q-tooltip>
                  {{ props.row.in_tactical ? "Reinstalar / reparar agente remotamente" : `Instalar agente remotamente em ${props.row.name} (${selectedClient?.label || ""} / ${selectedSite?.label || ""})` }}
                </q-tooltip>
              </q-btn>
            </q-td>
          </template>
        </q-table>
      </div>

      <q-separator />

      <!-- Compact Executive Push Deploy Footer Bar -->
      <div
        class="q-px-md q-py-xs"
        :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
        style="flex: 0 0 auto"
      >
        <div class="row items-center q-col-gutter-xs">
          <div class="col-6 col-sm-3 col-md-2">
            <q-select
              v-model="selectedClient"
              dense
              outlined
              :options="clientOptions"
              label="Cliente Destino"
              @update:model-value="onClientChanged"
            />
          </div>
          <div class="col-6 col-sm-3 col-md-2">
            <q-select
              v-model="selectedSite"
              dense
              outlined
              :options="siteOptions"
              label="Unidade / Site"
            />
          </div>
          <div class="col-6 col-sm-3 col-md-2">
            <q-input
              v-model="pushUsername"
              dense
              outlined
              clearable
              autocomplete="off"
              name="ad_push_domain_user"
              :readonly="!credInputsUnlocked"
              label="Admin AD (ex: DOMINIO\admin)"
              placeholder="DOMINIO\Administrador"
              @focus="credInputsUnlocked = true"
            />
          </div>
          <div class="col-6 col-sm-3 col-md-2">
            <q-input
              v-model="pushPassword"
              dense
              outlined
              autocomplete="new-password"
              name="ad_push_domain_pass"
              :readonly="!credInputsUnlocked"
              :type="showPassword ? 'text' : 'password'"
              label="Senha Admin AD"
              placeholder="Senha do domínio"
              @focus="credInputsUnlocked = true"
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
          <div class="col-12 col-md-4 row items-center justify-end wrap" style="gap: 6px">
            <q-btn
              dense
              flat
              no-caps
              size="sm"
              color="grey-5"
              icon="tune"
              label="Opções"
            >
              <q-menu>
                <div class="q-pa-sm q-gutter-y-xs" style="min-width: 260px">
                  <div class="text-caption text-weight-bold text-grey-5">Opções de Instalação Remota</div>
                  <q-select
                    v-model="agentType"
                    dense
                    outlined
                    emit-value
                    map-options
                    :options="[
                      { label: 'Auto (PC / Server)', value: 'both' },
                      { label: 'Estação (Workstation)', value: 'workstation' },
                      { label: 'Servidor (Server)', value: 'server' },
                    ]"
                    label="Tipo de Agente"
                  />
                  <q-checkbox v-model="bankingMode" dense label="Modo Banco em Estações (Pausar Mesh)" />
                  <q-checkbox v-model="enableRdp" dense label="Habilitar RDP" />
                  <q-checkbox v-model="enablePing" dense label="Habilitar Ping" />
                  <q-checkbox v-model="forceReinstall" dense label="Forçar reinstalação se já existir" />
                </div>
              </q-menu>
            </q-btn>

            <q-btn
              dense
              outline
              no-caps
              color="teal-4"
              icon="select_all"
              :label="`Marcar Faltantes (${allMissingFilteredRows.length})`"
              :disable="!allMissingFilteredRows.length || pushLoading"
              @click="selectAllMissing"
            />

            <q-btn
              v-if="pushLoading"
              dense
              outline
              no-caps
              color="negative"
              icon="stop_circle"
              label="Parar"
              @click="pushCancelled = true"
            />

            <q-btn
              dense
              unelevated
              no-caps
              style="background: #659B5E; color: #fff; font-weight: 700; border-radius: 7px"
              icon="rocket_launch"
              :label="`Instalar Selecionados (${selectedRows.length})`"
              class="q-px-sm"
              :loading="pushLoading && !pushingRowName"
              :disable="!selectedRows.length || !selectedSite || pushLoading"
              @click="runPushInstall(selectedRows, forceReinstall)"
            >
              <template v-slot:loading>
                <q-spinner-dots color="white" size="18px" />
              </template>
            </q-btn>

            <q-btn
              v-if="pushResults.length"
              dense
              outline
              no-caps
              color="amber-4"
              icon="fact_check"
              :label="`Resultado (${pushSucceeded}/${pushResults.length})`"
              @click="showPushResultsDialog = true"
            />
          </div>
        </div>

        <div v-if="pushProgressMsg" class="text-caption text-amber-4 q-mt-xs">
          <q-spinner-dots size="14px" class="q-mr-xs" />
          {{ pushProgressMsg }}
        </div>
      </div>
    </template>

    <!-- Push Deploy Results Sub-Dialog (Keeps main table clean & full-height!) -->
    <q-dialog v-model="showPushResultsDialog">
      <q-card style="width: 1100px; max-width: 96vw; border-radius: 10px; overflow: hidden">
        <q-bar style="background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff">
          <q-icon name="fact_check" style="color: #99DDC8" class="q-mr-xs" />
          <div class="text-weight-bold">
            Resultado do Push Remoto ({{ pushSucceeded }} sucesso / {{ pushResults.length }} enviados)
          </div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>
        <q-card-section class="q-pa-sm q-gutter-y-xs">
          <q-banner
            v-if="hasAuthErrorInPush"
            dense
            rounded
            class="bg-amber-9 text-black"
          >
            <template v-slot:avatar>
              <q-icon name="vpn_key" />
            </template>
            <b>Dica de autenticação AD:</b> informe uma conta com privilégio de <b>Administrador do Domínio</b> no formato <code>DOMINIO\usuario</code> (ou <code>usuario@dominio.local</code>) e a senha do Active Directory (não a senha do painel web).
          </q-banner>
          <q-table
            dense
            flat
            bordered
            row-key="hostname"
            :rows="pushResults"
            :columns="pushResultColumns"
            :pagination="{ rowsPerPage: 15 }"
          >
            <template v-slot:body-cell-success="props">
              <q-td :props="props">
                <q-badge :color="props.row.success ? 'positive' : 'negative'">
                  {{ props.row.status }}
                </q-badge>
              </q-td>
            </template>
          </q-table>
        </q-card-section>
      </q-card>
    </q-dialog>

    <!-- Automatic AD Admin Credential Prompt Dialog (prevents accidental 'Acesso negado' when clicking Instalar with empty credentials) -->
    <q-dialog v-model="showCredPromptDialog" persistent>
      <q-card style="width: 480px; max-width: 94vw; border-radius: 10px; overflow: hidden">
        <q-bar style="background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff">
          <q-icon name="vpn_key" style="color: #99DDC8" class="q-mr-xs" />
          <div class="text-weight-bold">Credencial de Administrador do AD</div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>
        <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

        <q-card-section class="q-pa-md q-gutter-y-sm">
          <div class="text-caption" style="line-height: 1.45">
            Para instalar remotamente em <b>{{ pendingPushTargets.length }} computador(es)</b> a partir de
            <b>{{ report?.probe_agent?.hostname || "estação" }}</b>, informe uma conta <b>Administrador do Domínio</b>
            (ex.: <code>{{ domainPrefixHint }}Administrador</code> ou seu usuário admin do AD).
          </div>
          <q-input
            v-model="pushUsername"
            dense
            outlined
            autofocus
            autocomplete="off"
            name="ad_modal_user"
            :label="`Usuário Admin do AD (Domínio: ${report?.domain || 'AD'})`"
            :placeholder="`${domainPrefixHint}usuario.admin`"
            @keyup.enter="confirmCredPromptAndRun"
          >
            <template v-slot:prepend>
              <q-icon name="admin_panel_settings" style="color: #659B5E" />
            </template>
          </q-input>
          <q-input
            v-model="pushPassword"
            dense
            outlined
            autocomplete="new-password"
            name="ad_modal_pass"
            :type="showPassword ? 'text' : 'password'"
            label="Senha do Active Directory (fica só em memória nesta sessão)"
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
          <div class="text-caption text-grey-5">
            A credencial nunca é gravada no banco de dados — fica em memória apenas enquanto esta janela estiver aberta.
          </div>
        </q-card-section>

        <q-separator />
        <q-card-actions align="right" class="q-pa-sm">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn
            unelevated
            no-caps
            style="background: #659B5E; color: #fff; font-weight: 700"
            icon="rocket_launch"
            label="Confirmar e Instalar Agora"
            :disable="!pushUsername.trim() || !pushPassword"
            @click="confirmCredPromptAndRun"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </q-card>
</template>

<script setup lang="ts">
import axios from "axios";
import { ref, computed, onMounted } from "vue";
import { useStore } from "vuex";
import { useQuasar } from "quasar";
import { getBaseUrl } from "@/boot/axios";
import {
  fetchADDirectoryAudit,
  pushInstallADComputers,
  publishADGPO,
  type ADDirectoryAuditReport,
  type ADDirectoryComputer,
  type ADPushInstallResultItem,
} from "@/api/enhanced";
import { notifySuccess, notifyError } from "@/utils/notify";

const props = defineProps<{
  initialProbeAgentId?: string;
}>();

defineEmits<{
  (e: "close"): void;
}>();

const store = useStore();
const $q = useQuasar();

const loading = ref(false);
const errorMsg = ref("");
const report = ref<ADDirectoryAuditReport | null>(null);
const selectedProbeId = ref<string>(props.initialProbeAgentId || "");

const selectedFolder = ref<string>("__ALL__");
const selectedSubOu = ref<string>("__ALL__");
const statusFilter = ref<"missing" | "present" | "offline" | "all">("missing");
const activityFilter = ref<"active_90d" | "recent_7d" | "stale_90d" | "all">("active_90d");
const onlyEnabled = ref(true);
const search = ref("");
const selectedRows = ref<ADDirectoryComputer[]>([]);
const showDiagnostics = ref(false);
const showPushResultsDialog = ref(false);
const showCredPromptDialog = ref(false);
const pendingPushTargets = ref<ADDirectoryComputer[]>([]);
const pendingPushForce = ref(false);

const tablePagination = ref({
  sortBy: "last_logon",
  descending: true,
  page: 1,
  rowsPerPage: 25,
});

const clientOptions = ref<{ label: string; value: number; sites: { label: string; value: number }[] }[]>([]);
const selectedClient = ref<{ label: string; value: number; sites: { label: string; value: number }[] } | null>(null);
const selectedSite = ref<{ label: string; value: number } | null>(null);
const agentType = ref<"both" | "workstation" | "server">("both");
const pushUsername = ref("");
const pushPassword = ref("");
const ldapServer = ref("");
const showLdapOverride = ref(false);
const showPassword = ref(false);
const bankingMode = ref(false);
const enableRdp = ref(true);
const enablePing = ref(true);
const forceReinstall = ref(false);

const downloadingGpo = ref(false);
const publishingGpo = ref(false);
const downloadingDcScript = ref(false);
const pushLoading = ref(false);
const pushingRowName = ref("");
const pushCancelled = ref(false);
const pushProgressMsg = ref("");
const pushResults = ref<ADPushInstallResultItem[]>([]);
const credInputsUnlocked = ref(false);
const probeSearchTerm = ref("");

const kpiCardClass = computed(() =>
  $q.dark.isActive ? "trmm-ad-kpi--dark" : "trmm-ad-kpi--light",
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

const hasAuthErrorInPush = computed(() =>
  pushResults.value.some(
    (r) =>
      !r.success &&
      /usu[aá]rio|senha|acesso negado|access is denied|logon failure/i.test(String(r.detail || "")),
  ),
);

const domainPrefixHint = computed(() => {
  const nb = String(report.value?.netbios || "").trim();
  if (nb) return `${nb}\\`;
  const dom = String(report.value?.domain || "").split(".")[0].trim().toUpperCase();
  return dom ? `${dom}\\` : "DOMINIO\\";
});

const siteOptions = computed(() => selectedClient.value?.sites || []);

function extractSubOuLabel(folderPath?: string | null): string {
  const parts = String(folderPath || "")
    .split("/")
    .map((p) => p.trim())
    .filter(Boolean);
  if (parts.length <= 1) return parts[0] || "Raiz";
  const skip = new Set(["computadores", "computers", "workstations", "estacoes", "estações"]);
  for (let i = 1; i < parts.length; i += 1) {
    if (!skip.has(parts[i].toLowerCase())) return parts[i];
  }
  return parts[1];
}

function formatCleanFolderPath(folderPath?: string | null): string {
  const parts = String(folderPath || "")
    .split("/")
    .map((p) => p.trim())
    .filter(Boolean);
  return parts.join(" › ") || "—";
}

function formatBrDate(iso?: string | null): string {
  if (!iso) return "";
  const raw = String(iso).slice(0, 10);
  const segs = raw.split("-");
  if (segs.length === 3) return `${segs[2]}/${segs[1]}/${segs[0]}`;
  return raw;
}

function formatLogonRecency(days: number | null): string {
  if (days === null || days === undefined) return "N/D";
  if (days === 0) return "Hoje";
  if (days === 1) return "Ontem (1d)";
  if (days <= 7) return `${days}d (Recente)`;
  if (days <= 90) return `${days} dias`;
  return `${days}d (Inativo)`;
}

function logonRecencyColor(days: number | null): string {
  if (days === null || days === undefined) return "grey-7";
  if (days <= 7) return "positive";
  if (days <= 30) return "teal-7";
  if (days <= 90) return "amber-7";
  return "grey-8";
}

const enabledMissingPool = computed(() => {
  const list = report.value?.computers || [];
  return list.filter((c) => !c.in_tactical && (!onlyEnabled.value || c.enabled));
});

const countMissingActive90d = computed(() =>
  enabledMissingPool.value.filter((c) => c.days_since_logon !== null && c.days_since_logon <= 90).length,
);

const countMissingRecent7d = computed(() =>
  enabledMissingPool.value.filter((c) => c.days_since_logon !== null && c.days_since_logon <= 7).length,
);

const countMissingStale90d = computed(() =>
  enabledMissingPool.value.filter((c) => c.days_since_logon === null || c.days_since_logon > 90).length,
);

const statusFilterOptions = computed(() => {
  const total = report.value?.computers?.length || 0;
  const present = report.value?.summary?.present_in_tactical || 0;
  const offline = report.value?.summary?.offline_in_tactical || 0;
  return [
    { label: `Faltando no Tactical (${enabledMissingPool.value.length})`, value: "missing" },
    { label: `Já no Tactical (${present})`, value: "present" },
    { label: `Offline / Vencido (${offline})`, value: "offline" },
    { label: `Todos do AD (${total})`, value: "all" },
  ];
});

const activityFilterOptions = computed(() => [
  { label: `Ativos ≤ 90 dias (${countMissingActive90d.value} falt.)`, value: "active_90d" },
  { label: `Recentes / Novos ≤ 7 dias (${countMissingRecent7d.value} falt.)`, value: "recent_7d" },
  { label: `Obsoletos > 90 dias (${countMissingStale90d.value} falt.)`, value: "stale_90d" },
  { label: "Qualquer data (Incluir antigos)", value: "all" },
]);

const folderSelectOptions = computed(() => {
  const folders = report.value?.folder_summary || [];
  return [
    { label: `Todas as Pastas (${report.value?.summary?.total_ad || 0})`, value: "__ALL__" },
    ...folders.map((f) => ({
      label: `${f.folder} (${f.missing_active_90d} ativos falt. / ${f.total} tot.)`,
      value: f.folder,
    })),
  ];
});

const subOuSelectOptions = computed(() => {
  const rows = (report.value?.computers || []).filter(
    (c) => selectedFolder.value === "__ALL__" || c.folder_group === selectedFolder.value,
  );
  const counts = new Map<string, number>();
  for (const r of rows) {
    const sub = extractSubOuLabel(r.folder_path);
    counts.set(sub, (counts.get(sub) || 0) + 1);
  }
  const sorted = Array.from(counts.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  return [
    { label: `Todos os Setores (${rows.length})`, value: "__ALL__" },
    ...sorted.map(([name, cnt]) => ({ label: `${name} (${cnt})`, value: name })),
  ];
});

const hasActiveFilters = computed(
  () =>
    selectedFolder.value !== "__ALL__" ||
    selectedSubOu.value !== "__ALL__" ||
    statusFilter.value !== "missing" ||
    activityFilter.value !== "active_90d" ||
    Boolean(search.value.trim()),
);

function applyQuickPreset(
  status: "missing" | "present" | "offline" | "all",
  activity: "active_90d" | "recent_7d" | "stale_90d" | "all",
) {
  statusFilter.value = status;
  activityFilter.value = activity;
  selectedFolder.value = "__ALL__";
  selectedSubOu.value = "__ALL__";
}

function toggleComputersContainer() {
  if (selectedFolder.value === "Computers") {
    selectedFolder.value = "__ALL__";
  } else {
    selectedFolder.value = "Computers";
    selectedSubOu.value = "__ALL__";
    statusFilter.value = "missing";
  }
}

function resetFilters() {
  selectedFolder.value = "__ALL__";
  selectedSubOu.value = "__ALL__";
  statusFilter.value = "missing";
  activityFilter.value = "active_90d";
  onlyEnabled.value = true;
  search.value = "";
}

const filteredRows = computed(() => {
  const rows = report.value?.computers || [];
  const q = search.value.trim().toLowerCase();
  return rows.filter((r) => {
    if (selectedFolder.value !== "__ALL__" && r.folder_group !== selectedFolder.value) return false;
    if (selectedSubOu.value !== "__ALL__" && extractSubOuLabel(r.folder_path) !== selectedSubOu.value) return false;
    if (onlyEnabled.value && !r.enabled) return false;

    // When user types an explicit search term, search across ALL logon dates so newly-joined PCs without lastLogonTimestamp are always found!
    if (!q) {
      if (activityFilter.value === "active_90d") {
        if (r.days_since_logon === null || r.days_since_logon > 90) return false;
      } else if (activityFilter.value === "recent_7d") {
        if (r.days_since_logon === null || r.days_since_logon > 7) return false;
      } else if (activityFilter.value === "stale_90d") {
        if (r.days_since_logon !== null && r.days_since_logon <= 90) return false;
      }
    }

    if (statusFilter.value === "missing" && r.in_tactical) return false;
    if (statusFilter.value === "present" && !r.in_tactical) return false;
    if (statusFilter.value === "offline" && (!r.in_tactical || r.sync_state === "online")) return false;

    if (q) {
      const hay = `${r.name} ${r.dns_hostname} ${r.folder_path} ${r.operating_system} ${r.description} ${r.tactical_site || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

const allMissingFilteredRows = computed(() =>
  filteredRows.value.filter((r) => !r.in_tactical && r.enabled),
);

const pushSucceeded = computed(() => pushResults.value.filter((r) => r.success).length);

const columns = [
  { name: "name", label: "Computador no AD", field: "name", align: "left" as const, sortable: true },
  { name: "folder_path", label: "Setor / Pasta (OU)", field: "folder_path", align: "left" as const, sortable: true },
  { name: "sync_state", label: "Status no Tactical", field: "sync_state", align: "left" as const, sortable: true },
  { name: "operating_system", label: "Sistema Operacional", field: "operating_system", align: "left" as const, sortable: true },
  { name: "description", label: "Descrição", field: "description", align: "left" as const, sortable: true },
  {
    name: "last_logon",
    label: "Último Logon AD",
    field: "last_logon",
    align: "left" as const,
    sortable: true,
    sort: (a: string, b: string) => String(a || "").localeCompare(String(b || "")),
  },
  { name: "actions", label: "Ação", field: "name", align: "right" as const },
];

const pushResultColumns = [
  { name: "hostname", label: "Computador", field: "hostname", align: "left" as const, sortable: true },
  { name: "ip", label: "IP", field: "ip", align: "left" as const },
  { name: "method", label: "Método", field: "method", align: "left" as const },
  { name: "success", label: "Resultado", field: "status", align: "left" as const },
  {
    name: "detail",
    label: "Detalhe",
    field: "detail",
    align: "left" as const,
    style: "white-space: normal; word-break: break-word; min-width: 280px; max-width: 540px",
  },
];

interface RawSiteDto {
  id: number;
  name: string;
}

interface RawClientDto {
  id: number;
  name: string;
  sites?: RawSiteDto[];
}

function extractApiError(err: unknown, fallback: string): string {
  const resData = (err as { response?: { data?: unknown } })?.response?.data;
  if (typeof resData === "string" && resData.trim()) return resData;
  const nested = (resData as { error?: unknown } | undefined)?.error;
  if (typeof nested === "string" && nested.trim()) return nested;
  return fallback;
}

async function loadClients() {
  try {
    const { data } = await axios.get<RawClientDto[]>("/clients/");
    const mapped = (data || []).map((c) => ({
      label: c.name,
      value: c.id,
      sites: (c.sites || []).map((s) => ({ label: s.name, value: s.id })),
    }));
    clientOptions.value = mapped;
    if (mapped.length) {
      selectedClient.value = mapped[0];
      selectedSite.value = mapped[0].sites[0] || null;
    }
  } catch {
    // Non-fatal if user lacks client list permission
  }
}

function onClientChanged() {
  selectedSite.value = siteOptions.value[0] || null;
}

function selectAllMissing() {
  selectedRows.value = [...allMissingFilteredRows.value];
}

async function loadAudit(probeId?: string) {
  loading.value = true;
  errorMsg.value = "";
  try {
    const idToUse = typeof probeId === "string" ? probeId : selectedProbeId.value;
    const res = await fetchADDirectoryAudit({
      probeAgentId: idToUse || undefined,
      ldapServer: ldapServer.value.trim() || undefined,
      username: pushUsername.value.trim() || undefined,
      password: pushPassword.value || undefined,
    });
    report.value = res;
    if (res.probe_agent?.agent_id) {
      selectedProbeId.value = res.probe_agent.agent_id;
    }
    selectedRows.value = [];
  } catch (e: unknown) {
    const data = (e as { response?: { data?: Partial<ADDirectoryAuditReport> } })?.response?.data;
    if (data?.available_probes && !report.value) {
      report.value = {
        ok: false,
        domain: "",
        netbios: "",
        default_nc: "",
        probe_agent: data.probe_agent || { agent_id: "", hostname: "", client: "", site: "" },
        available_probes: data.available_probes,
        summary: {
          total_ad: 0,
          enabled_ad: 0,
          disabled_ad: 0,
          present_in_tactical: 0,
          online_in_tactical: 0,
          offline_in_tactical: 0,
          missing_from_tactical: 0,
          missing_enabled: 0,
          missing_active_90d: 0,
          default_container_missing: 0,
          root_domain_missing: 0,
        },
        folder_summary: [],
        diagnostics: [],
        computers: [],
        timestamp: "",
      };
    }
    errorMsg.value = extractApiError(e, "Falha ao consultar o Active Directory.");
  } finally {
    loading.value = false;
  }
}

async function downloadFixedGpoScript() {
  if (!selectedClient.value || !selectedSite.value) return;
  downloadingGpo.value = true;
  try {
    const { data } = await axios.post("/agents/installer/", {
      installMethod: "universal_bundle",
      plat: "universal_all",
      client: selectedClient.value.value,
      site: selectedSite.value.value,
      expires: 87600,
      agenttype: agentType.value,
      power: 0,
      rdp: enableRdp.value ? 1 : 0,
      ping: enablePing.value ? 1 : 0,
      banking_safe: bankingMode.value,
      goarch: "amd64",
      api: getBaseUrl(),
      fileName: "Install-TacticalRMM.ps1",
    });
    const scriptText = data?.ad_gpo_script;
    if (!scriptText) {
      notifyError("Backend não retornou o script GPO.");
      return;
    }
    const blob = new Blob([scriptText], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "Install-TacticalRMM.ps1";
    link.click();
    URL.revokeObjectURL(url);
    notifySuccess("GPO Install-TacticalRMM.ps1 (corrigido) baixada!");
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao gerar script GPO corrigido."));
  } finally {
    downloadingGpo.value = false;
  }
}

async function onPublishGpoFromProbe() {
  if (!selectedSite.value || !selectedProbeId.value) return;
  publishingGpo.value = true;
  try {
    const res = await publishADGPO({
      mode: "publish_from_probe",
      site_id: selectedSite.value.value,
      probe_agent_id: selectedProbeId.value,
      agent_type: agentType.value,
      rdp: enableRdp.value ? 1 : 0,
      ping: enablePing.value ? 1 : 0,
      banking_mode: bankingMode.value,
      auto_link_gpo: true,
      run_gpupdate: true,
      api: getBaseUrl(),
    });
    notifySuccess(res.message || "GPO e binários publicados no AD/NETLOGON!");
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao publicar GPO/NETLOGON no AD."));
  } finally {
    publishingGpo.value = false;
  }
}

async function onDownloadAllInOneDcScript() {
  if (!selectedSite.value) return;
  downloadingDcScript.value = true;
  try {
    const res = await publishADGPO({
      mode: "generate_dc_script",
      site_id: selectedSite.value.value,
      agent_type: agentType.value,
      rdp: enableRdp.value ? 1 : 0,
      ping: enablePing.value ? 1 : 0,
      banking_mode: bankingMode.value,
      api: getBaseUrl(),
    });
    if (!res.script) {
      notifyError("Backend não retornou o script completo.");
      return;
    }
    const blob = new Blob([res.script], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = res.filename || "TacticalRMM-Deploy-All-AD.ps1";
    link.click();
    URL.revokeObjectURL(url);
    notifySuccess("Script TacticalRMM-Deploy-All-AD.ps1 baixado! Execute como Admin no DC.");
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Erro ao gerar script completo para o DC."));
  } finally {
    downloadingDcScript.value = false;
  }
}

function confirmCredPromptAndRun() {
  if (!pushUsername.value.trim() || !pushPassword.value) return;
  showCredPromptDialog.value = false;
  executePushInstall(pendingPushTargets.value, pendingPushForce.value);
}

async function runPushInstall(targets: ADDirectoryComputer[], force = false) {
  if (!selectedSite.value || !targets.length) return;
  if (!pushUsername.value.trim() || !pushPassword.value) {
    pendingPushTargets.value = [...targets];
    pendingPushForce.value = force;
    credInputsUnlocked.value = true;
    showCredPromptDialog.value = true;
    return;
  }
  await executePushInstall(targets, force);
}

async function executePushInstall(targets: ADDirectoryComputer[], force = false) {
  if (!selectedSite.value || !targets.length) return;
  pushLoading.value = true;
  pushingRowName.value = targets.length === 1 ? targets[0].name : "";
  pushCancelled.value = false;
  pushProgressMsg.value = "";
  pushResults.value = [];

  const allHostnames = targets.map((t) => t.dns_hostname || t.name).filter(Boolean);
  const batchSize = 15;
  try {
    for (let i = 0; i < allHostnames.length; i += batchSize) {
      if (pushCancelled.value) break;
      const batch = allHostnames.slice(i, i + batchSize);
      const batchNum = Math.floor(i / batchSize) + 1;
      const totalBatches = Math.ceil(allHostnames.length / batchSize);
      pushProgressMsg.value = `Executando Push Remoto (lote ${batchNum}/${totalBatches}, ${batch.length} computador(es))...`;
      const res = await pushInstallADComputers({
        hostnames: batch,
        site_id: selectedSite.value.value,
        probe_agent_id: selectedProbeId.value || undefined,
        agent_type: agentType.value,
        rdp: enableRdp.value ? 1 : 0,
        ping: enablePing.value ? 1 : 0,
        power: 0,
        banking_mode: bankingMode.value,
        force_reinstall: force,
        username: pushUsername.value || undefined,
        password: pushPassword.value || undefined,
        api: getBaseUrl(),
      });
      pushResults.value = [...pushResults.value, ...(res.results || [])];
    }

    const okCnt = pushResults.value.filter((r) => r.success).length;
    if (okCnt > 0) {
      notifySuccess(
        `${pushCancelled.value ? "Push interrompido pelo usuário" : "Push concluído"}: ${okCnt} de ${pushResults.value.length} comando(s) aceito(s). Novos agentes aparecerão no painel em ~30s.`,
      );
    } else {
      notifyError(
        `Nenhum computador concluiu o Push (0 de ${pushResults.value.length}). Verifique os detalhes na janela de resultado.`,
      );
    }
    showPushResultsDialog.value = true;
    await store.dispatch("refreshDashboard");
  } catch (e: unknown) {
    notifyError(extractApiError(e, "Falha ao executar Push Remoto."));
  } finally {
    pushLoading.value = false;
    pushingRowName.value = "";
    pushCancelled.value = false;
    pushProgressMsg.value = "";
  }
}

function exportCsv() {
  const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const headers = [
    "Hostname_AD",
    "DNS_Hostname",
    "Pasta_Raiz",
    "Setor_SubOU",
    "Caminho_OU",
    "Status_Tactical",
    "Habilitado_AD",
    "Sistema_Operacional",
    "Descricao",
    "Ultimo_Logon_AD",
    "Dias_Sem_Logon",
    "Site_Tactical",
  ];
  const lines = [headers.join(";")];
  for (const r of filteredRows.value) {
    lines.push(
      [
        esc(r.name),
        esc(r.dns_hostname),
        esc(r.folder_group),
        esc(extractSubOuLabel(r.folder_path)),
        esc(r.folder_path),
        esc(r.sync_state),
        esc(r.enabled ? "Sim" : "Não"),
        esc(r.operating_system),
        esc(r.description),
        esc(formatBrDate(r.last_logon)),
        esc(r.days_since_logon ?? ""),
        esc(r.tactical_site || ""),
      ].join(";"),
    );
  }
  const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `auditoria-ad-tactical-${report.value?.domain || "dominio"}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

onMounted(async () => {
  await Promise.all([loadClients(), loadAudit()]);
});
</script>

<style scoped>
.trmm-ad-card {
  width: 96vw;
  max-width: 1520px;
  height: 93vh;
  max-height: 94vh;
  border-radius: 12px;
  overflow: hidden;
}

.trmm-ad-card--dark {
  background: #10161e;
}

.trmm-ad-card--light {
  background: #f8fafc;
}

.trmm-ad-header {
  flex: 0 0 auto;
  background: linear-gradient(135deg, #1E332F 0%, #283F3B 65%, #3C504D 100%);
  gap: 8px 12px;
}

.trmm-ad-hdr-badge {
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

.trmm-ad-controls--dark {
  background: rgba(18, 25, 34, 0.9);
}

.trmm-ad-controls--light {
  background: #ffffff;
}

.trmm-ad-kpi {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.trmm-ad-kpi--dark {
  background: rgba(24, 33, 45, 0.85);
}

.trmm-ad-kpi--light {
  background: #f8fafc;
  border-color: rgba(15, 23, 42, 0.1);
}

.trmm-ad-kpi--active {
  border-color: #659B5E !important;
  box-shadow: 0 0 0 1px rgba(101, 155, 94, 0.45);
}

.trmm-ad-kpi-lbl {
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.trmm-ad-kpi-val {
  font-size: 19px;
  font-weight: 800;
  line-height: 1.2;
}

.trmm-ad-table {
  display: flex;
  flex-direction: column;
}

.trmm-ad-table :deep(.q-table__middle) {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto !important;
  overscroll-behavior: contain;
}

.trmm-ad-table :deep(.q-table__bottom) {
  flex: 0 0 auto;
}

.trmm-ad-table :deep(thead tr th) {
  position: sticky;
  top: 0;
  z-index: 3;
  background: #1b2836 !important;
  color: #e2e8f0 !important;
  border-bottom: 1px solid rgba(153, 221, 200, 0.28);
}

.trmm-ad-card--light .trmm-ad-table :deep(thead tr th) {
  background: #e2e8f0 !important;
  color: #0f172a !important;
}
</style>
