<template>
  <q-card
    style="width: 100vw; max-width: 100vw; height: 100vh; max-height: 100vh; overflow: hidden"
    class="column no-wrap inventory-modal-card"
  >
    <!-- Top Header -->
    <q-bar class="bg-teal-10 text-white" style="flex: 0 0 auto">
      <q-icon name="inventory_2" class="q-mr-xs" />
      <div class="text-weight-bold">
        Central de Inventário Geral, Patrimônio e Ativos/Passivos de Rede
      </div>
      <q-badge color="teal-7" text-color="white" class="q-ml-sm text-weight-bold">
        {{ activeScopeBadge }}
      </q-badge>
      <q-space />
      <q-btn
        dense
        unelevated
        color="light-blue-8"
        icon="monitor"
        label="Escanear Monitores"
        no-caps
        class="q-mr-xs q-px-sm"
        :loading="scanningFleetMonitors"
        @click="runFleetMonitorScan"
      >
        <q-tooltip>Detectar automaticamente TODAS as telas/monitores conectados nos PCs online da seleção (marca, modelo, polegadas, série)</q-tooltip>
      </q-btn>
      <q-btn
        dense
        unelevated
        color="deep-purple-7"
        icon="qr_code_2"
        label="Vincular Celular (QR)"
        no-caps
        class="q-mr-xs q-px-sm"
        @click="openMobileEnrollDialog()"
      >
        <q-tooltip>Gerar QR Code / Agente Mobile para Android e iPhone com controle automático Na Unidade / Saiu da Unidade</q-tooltip>
      </q-btn>
      <q-btn
        dense
        outline
        color="teal-2"
        icon="wifi_find"
        label="Presença Wi-Fi"
        no-caps
        class="q-mr-xs q-px-sm"
        :loading="scanningMobilePresence"
        @click="runMobilePresenceScan"
      >
        <q-tooltip>Verificar automaticamente na rede Wi-Fi da unidade quais celulares (Android e iPhone) estão presentes agora</q-tooltip>
      </q-btn>
      <q-btn
        dense
        outline
        color="lime-3"
        icon="auto_fix_high"
        label="Auto-Setor AD"
        no-caps
        class="q-mr-xs q-px-sm"
        :loading="autoFillingSectors"
        @click="runAutoFillSectors"
      >
        <q-tooltip>Preencher automaticamente Setor/Localização vazios usando OU do AD e nome do PC (não sobrescreve o que já foi preenchido)</q-tooltip>
      </q-btn>
      <q-btn
        dense
        outline
        color="amber-2"
        icon="cleaning_services"
        label="Sem Duplicados"
        no-caps
        class="q-mr-xs q-px-sm"
        :loading="deduplicating"
        @click="runDeduplicateInventory"
      >
        <q-tooltip>Auditar e unificar automaticamente monitores duplicados ou PCs sem agente que já ganharam agente (preserva 100% do patrimônio e histórico)</q-tooltip>
      </q-btn>
      <q-btn
        dense
        unelevated
        color="positive"
        icon="add_circle"
        label="Incluir Manual"
        no-caps
        class="q-mr-xs q-px-sm"
        @click="openCreateManual"
      />
      <q-btn
        dense
        unelevated
        color="indigo-6"
        icon="upload_file"
        label="Importar CSV"
        no-caps
        class="q-mr-xs q-px-sm"
        @click="openImportDialog"
      />
      <q-btn
        dense
        outline
        color="teal-2"
        icon="download"
        :label="`Excel (${filteredRows.length})`"
        no-caps
        class="q-mr-xs q-px-sm"
        :disable="!filteredRows.length"
        @click="exportCsv"
      />
      <q-btn
        dense
        outline
        color="amber-3"
        icon="print"
        :label="`PDF (${filteredRows.length})`"
        no-caps
        class="q-mr-xs q-px-sm"
        :disable="!filteredRows.length"
        @click="printReport"
      />
      <q-btn
        dense
        flat
        icon="refresh"
        :loading="loading"
        @click="loadInventory"
      >
        <q-tooltip>Atualizar Inventário</q-tooltip>
      </q-btn>
      <q-btn dense flat icon="close" v-close-popup @click="$emit('close')" />
    </q-bar>

    <!-- KPI Cards (Dynamic for Selected Company / Unit) -->
    <q-card-section
      class="q-py-xs q-px-md"
      :class="$q.dark.isActive ? 'bg-grey-10 text-white' : 'bg-grey-2 text-grey-9'"
      style="flex: 0 0 auto"
    >
      <div class="row q-col-gutter-xs">
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="resetQuickFilters"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Total na Seleção</div>
            <div class="text-h6 text-weight-bold" :class="$q.dark.isActive ? 'text-white' : 'text-grey-10'">{{ scopedSummary.total }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterAgent('agent_only')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Com Agente Tactical</div>
            <div class="text-h6 text-weight-bold text-light-blue-6">{{ scopedSummary.with_agent }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterAgent('agentless_only')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Sem Agente (Rede/Clín.)</div>
            <div class="text-h6 text-weight-bold text-orange-6">{{ scopedSummary.agentless_total }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('monitor')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Monitores / Telas</div>
            <div class="text-h6 text-weight-bold text-indigo-4">{{ scopedSummary.monitores }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('celular_mobile')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Celulares / Mobile</div>
            <div class="text-h6 text-weight-bold text-pink-4">
              {{ scopedSummary.celulares_mobile }}
              <span v-if="scopedSummary.celulares_mobile > 0" class="text-caption" style="font-size: 10px">
                <span class="text-positive">{{ scopedSummary.celulares_na_unidade }} unid.</span>
                <span v-if="scopedSummary.celulares_fora_unidade > 0" class="text-deep-orange-4"> / {{ scopedSummary.celulares_fora_unidade }} fora</span>
              </span>
            </div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('equipamento_medico')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Equip. Médicos</div>
            <div class="text-h6 text-weight-bold text-deep-purple-5">{{ scopedSummary.equipamentos_medicos }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('ativo_rede')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Ativos de Rede</div>
            <div class="text-h6 text-weight-bold text-teal-5">{{ scopedSummary.ativos_rede }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('passivo_rede')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Passivos de Rede</div>
            <div class="text-h6 text-weight-bold text-amber-7">{{ scopedSummary.passivos_rede }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('impressora_periferico')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Impressoras / CFTV</div>
            <div class="text-h6 text-weight-bold text-cyan-6">{{ scopedSummary.impressoras_perifericos }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('em_manutencao')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Em Manutenção</div>
            <div class="text-h6 text-weight-bold text-deep-orange-5">{{ scopedSummary.em_manutencao }}</div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterCategory('emprestado')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Emprestados</div>
            <div class="text-h6 text-weight-bold text-purple-4">
              {{ scopedSummary.emprestados }}
              <q-badge v-if="scopedSummary.atrasados > 0" color="negative" text-color="white" style="font-size: 9.5px; vertical-align: middle">
                {{ scopedSummary.atrasados }} atras.
              </q-badge>
            </div>
          </q-card>
        </div>
        <div class="col-6 col-sm-3 col-md">
          <q-card
            flat
            bordered
            class="text-center q-pa-xs cursor-pointer"
            :class="$q.dark.isActive ? 'bg-blue-grey-10' : 'bg-white'"
            @click="quickFilterAgent('missing_patrimonio')"
          >
            <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'" style="font-size: 11px">Com Nº Patrimônio</div>
            <div class="text-h6 text-weight-bold text-green-6">
              {{ scopedSummary.with_patrimonio }}
              <span class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-7'">({{ scopedSummary.without_patrimonio }} p/ def.)</span>
            </div>
          </q-card>
        </div>
      </div>

      <!-- Company / Unit Distinction Strip -->
      <div v-if="companyUnitSummary.length" class="row items-center wrap q-gutter-xs q-mt-xs">
        <span class="text-caption text-weight-medium" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-8'">Empresas / Unidades:</span>
        <q-chip
          clickable
          dense
          size="11px"
          :color="filterClient === 'Todos' && filterSite === 'Todos' ? 'primary' : $q.dark.isActive ? 'grey-8' : 'blue-grey-2'"
          :text-color="filterClient === 'Todos' && filterSite === 'Todos' ? 'white' : $q.dark.isActive ? 'white' : 'grey-9'"
          @click="filterClient = 'Todos'; filterSite = 'Todos'"
        >
          Todas ({{ items.length }})
        </q-chip>
        <q-chip
          v-for="u in companyUnitSummary"
          :key="u.key"
          clickable
          dense
          size="11px"
          icon="business"
          :color="
            filterClient === u.client && filterSite === u.site
              ? getEntityBadgeColor(u.client)
              : $q.dark.isActive
                ? 'blue-grey-9'
                : 'blue-grey-2'
          "
          :text-color="
            filterClient === u.client && filterSite === u.site
              ? 'white'
              : $q.dark.isActive
                ? 'white'
                : 'grey-9'
          "
          @click="selectCompanyUnit(u.client, u.site)"
        >
          <span class="text-weight-bold q-mr-xs">{{ u.client }}</span>
          <span>/ {{ u.site }} ({{ u.total }})</span>
          <q-tooltip>
            Empresa: {{ u.client }} &bull; Unidade: {{ u.site }} &bull; Total: {{ u.total }} &bull; Com Agente: {{ u.withAgent }} &bull; Sem Agente: {{ u.agentless }}
          </q-tooltip>
        </q-chip>
        <q-space />
        <span class="text-caption text-weight-medium" :class="$q.dark.isActive ? 'text-teal-3' : 'text-teal-9'">
          Exibindo {{ filteredRows.length }} de {{ scopedSummary.total }} ativo(s)
        </span>
      </div>

      <!-- Filter Row -->
      <div class="row q-col-gutter-sm items-center q-mt-xs">
        <div class="col-12 col-sm-3 col-md-2">
          <q-select
            v-model="filterClient"
            :options="clientFilterOptions"
            dense
            outlined
            :dark="$q.dark.isActive"
            label="Empresa / Cliente"
            @update:model-value="onClientFilterChange"
          />
        </div>
        <div class="col-12 col-sm-3 col-md-2">
          <q-select
            v-model="filterSite"
            :options="siteFilterOptions"
            dense
            outlined
            :dark="$q.dark.isActive"
            label="Unidade / Filial"
          />
        </div>
        <div class="col-12 col-sm-3 col-md-3">
          <q-select
            v-model="filterCategory"
            :options="categoryFilterOptions"
            emit-value
            map-options
            dense
            outlined
            :dark="$q.dark.isActive"
            label="Classificação"
          />
        </div>
        <div class="col-12 col-sm-3 col-md-2">
          <q-select
            v-model="filterMode"
            :options="modeFilterOptions"
            emit-value
            map-options
            dense
            outlined
            :dark="$q.dark.isActive"
            label="Monitoramento / Tag"
          />
        </div>
        <div class="col-12 col-md-3">
          <q-input
            v-model="search"
            dense
            outlined
            :dark="$q.dark.isActive"
            clearable
            label="Buscar Patrimônio, Nome, IP, MAC, Setor..."
          >
            <template v-slot:prepend>
              <q-icon name="search" />
            </template>
          </q-input>
        </div>
      </div>
    </q-card-section>

    <q-separator />

    <!-- Main Table (Guaranteed Smooth Mouse Wheel Scroll + Sticky Headers) -->
    <div
      class="col q-pa-sm"
      style="flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; overflow: hidden"
    >
      <q-table
        :rows="filteredRows"
        :columns="columns"
        row-key="row_key"
        dense
        flat
        bordered
        :loading="loading"
        v-model:pagination="tablePagination"
        :rows-per-page-options="[25, 50, 100, 0]"
        rows-per-page-label="Linhas por página:"
        class="inventory-sticky-table"
        style="flex: 1 1 auto; min-height: 0; height: 100%"
        no-data-label="Nenhum equipamento encontrado com os filtros selecionados."
      >
        <template v-slot:body-cell-patrimonio="props">
          <q-td :props="props">
            <q-chip
              v-if="props.row.patrimonio"
              dense
              clickable
              color="teal-8"
              text-color="white"
              icon="qr_code_2"
              @click="openEditRow(props.row)"
            >
              {{ props.row.patrimonio }}
              <q-tooltip>Clique para editar Patrimônio / Setor</q-tooltip>
            </q-chip>
            <q-btn
              v-else
              dense
              flat
              size="xs"
              color="amber-8"
              icon="edit"
              label="Definir Patrimônio"
              no-caps
              @click="openEditRow(props.row)"
            />
          </q-td>
        </template>

        <template v-slot:body-cell-name="props">
          <q-td :props="props" style="max-width: 360px; white-space: normal">
            <div class="text-weight-bold row items-center wrap" style="gap: 4px">
              <span
                class="cursor-pointer inv-name-link row items-center no-wrap"
                style="gap: 4px"
                @click="openSpecModal(props.row, 'view')"
              >
                <q-icon name="visibility" size="13px" style="color: #659B5E" />
                <span>{{ props.row.name }}</span>
                <q-tooltip>Clique para ver Especificações completas, Manutenção e Empréstimo</q-tooltip>
              </span>
              <q-badge
                v-if="props.row.category === 'monitor' && props.row.matched_agent_hostname"
                color="indigo-7"
                class="q-ml-xs"
              >
                PC: {{ props.row.matched_agent_hostname }}
              </q-badge>
              <q-badge
                v-else-if="!props.row.has_agent && props.row.matched_agent_id && props.row.category !== 'celular_mobile'"
                color="positive"
                class="q-ml-xs"
              >
                Já possui Agente ({{ props.row.matched_agent_hostname }})
              </q-badge>
            </div>
            <!-- Active Maintenance / Loan highlight pill -->
            <div
              v-if="props.row.lifecycle?.state === 'emprestado'"
              class="row items-center wrap q-mt-xs"
              style="gap: 4px"
            >
              <q-badge color="purple-7" text-color="white" style="font-size: 10px; border-radius: 4px">
                <q-icon name="handshake" size="11px" class="q-mr-xs" />
                Emprestado p/ {{ props.row.lifecycle.borrower || "Pessoa não inf." }}
              </q-badge>
              <span v-if="props.row.lifecycle.expected_return_br" class="text-caption text-purple-3" style="font-size: 10px">
                Prev: {{ props.row.lifecycle.expected_return_br }}
              </span>
              <q-badge v-if="props.row.lifecycle.is_overdue" color="negative" text-color="white" style="font-size: 9.5px">
                ATRASADO (+{{ props.row.lifecycle.days_overdue }}d)
              </q-badge>
            </div>
            <div
              v-else-if="props.row.lifecycle?.state === 'manutencao'"
              class="row items-center wrap q-mt-xs"
              style="gap: 4px"
            >
              <q-badge color="deep-orange-7" text-color="white" style="font-size: 10px; border-radius: 4px">
                <q-icon name="build" size="11px" class="q-mr-xs" />
                Manutenção{{ props.row.lifecycle.vendor ? `: ${props.row.lifecycle.vendor}` : "" }}
              </q-badge>
              <span v-if="props.row.lifecycle.ticket" class="text-caption text-deep-orange-3" style="font-size: 10px">
                OS {{ props.row.lifecycle.ticket }}
              </span>
              <q-badge v-if="props.row.lifecycle.is_overdue" color="negative" text-color="white" style="font-size: 9.5px">
                ATRASADO (+{{ props.row.lifecycle.days_overdue }}d)
              </q-badge>
            </div>
            <div class="text-caption text-grey-5">
              {{ props.row.asset_subtype || "-" }}
              <span v-if="extractRowFunction(props.row)"> &bull; {{ extractRowFunction(props.row) }}</span>
            </div>
            <!-- Connected Monitors Summary directly on the PC row -->
            <div
              v-if="props.row.has_agent && props.row.monitors && props.row.monitors.length > 0"
              class="row items-center wrap q-mt-xs"
              style="gap: 4px"
            >
              <q-badge color="indigo-8" text-color="white" style="font-size: 10px; border-radius: 4px">
                <q-icon name="monitor" size="11px" class="q-mr-xs" />
                {{ props.row.monitors.length }} {{ props.row.monitors.length === 1 ? "Tela" : "Telas" }}
              </q-badge>
              <span
                v-for="(m, mi) in props.row.monitors"
                :key="mi"
                class="text-caption"
                style="font-size: 10.5px; color: #99DDC8"
              >
                {{ m.short_label }}<span v-if="mi < props.row.monitors.length - 1"> &bull;</span>
              </span>
            </div>
            <!-- Mobile IMEI / Phone Line info -->
            <div
              v-if="props.row.category === 'celular_mobile' && (props.row.mobile_presence?.imei || props.row.mobile_presence?.phone_number)"
              class="text-caption text-grey-5"
              style="font-size: 10.5px"
            >
              <span v-if="props.row.mobile_presence?.phone_number">Linha: {{ props.row.mobile_presence.phone_number }}</span>
              <span v-if="props.row.mobile_presence?.phone_number && props.row.mobile_presence?.imei"> &bull; </span>
              <span v-if="props.row.mobile_presence?.imei">IMEI: {{ props.row.mobile_presence.imei }}</span>
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-category="props">
          <q-td :props="props">
            <q-badge :color="categoryBadgeColor(props.row.category)">
              {{ shortCategoryLabel(props.row.category) }}
            </q-badge>
          </q-td>
        </template>

        <template v-slot:body-cell-site="props">
          <q-td :props="props">
            <div class="row items-center q-gutter-x-xs no-wrap">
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
                class="text-weight-medium"
              >
                {{ props.row.site_name }}
              </q-badge>
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-sector_location="props">
          <q-td :props="props">
            <div>{{ props.row.sector_location || "-" }}</div>
            <div class="text-caption text-grey-5" v-if="props.row.responsible || props.row.logged_in_username">
              Resp.: {{ props.row.responsible || props.row.logged_in_username }}
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-network="props">
          <q-td :props="props" style="max-width: 240px; white-space: normal">
            <template v-if="props.row.category === 'monitor' && (props.row.linked_pc?.hostname || props.row.matched_agent_hostname)">
              <div class="row items-center no-wrap" style="gap: 4px">
                <q-badge
                  class="cursor-pointer text-weight-bold"
                  :color="props.row.linked_pc?.status === 'online' ? 'teal-8' : 'blue-grey-8'"
                  text-color="white"
                  @click="openLinkedPcSpecs(props.row)"
                >
                  <q-icon name="computer" size="11px" class="q-mr-xs" />
                  {{ props.row.linked_pc?.hostname || props.row.matched_agent_hostname }}
                  <q-tooltip>Clique para abrir as especificações deste computador</q-tooltip>
                </q-badge>
              </div>
              <div class="text-caption text-grey-5" style="font-size: 10.5px">
                <span v-if="props.row.linked_pc?.ip">IP: {{ props.row.linked_pc.ip }}</span>
                <span v-if="props.row.linked_pc?.ip && props.row.linked_pc?.total_screens"> &bull; </span>
                <span v-if="props.row.linked_pc?.total_screens">
                  Tela {{ props.row.linked_pc.screen_index }}/{{ props.row.linked_pc.total_screens }}
                </span>
                <span v-if="props.row.linked_pc?.patrimonio"> &bull; Pat PC: {{ props.row.linked_pc.patrimonio }}</span>
              </div>
            </template>
            <template v-else>
              <div class="text-weight-medium">{{ props.row.ip_address || "-" }}</div>
              <div class="text-caption text-grey-5" v-if="props.row.mac_address">
                MAC: {{ props.row.mac_address }}
              </div>
            </template>
          </q-td>
        </template>

        <template v-slot:body-cell-hardware="props">
          <q-td :props="props" style="max-width: 280px; white-space: normal">
            <div>
              {{ formatHardwareLabel(props.row.manufacturer, props.row.model_name) }}
            </div>
            <div class="text-caption text-grey-5" v-if="props.row.serial_number && props.row.serial_number !== props.row.mac_address">
              S/N: {{ props.row.serial_number }}
            </div>
          </q-td>
        </template>

        <template v-slot:body-cell-status_source="props">
          <q-td :props="props">
            <!-- Mobile Live Presence Badge -->
            <template v-if="props.row.category === 'celular_mobile' && props.row.mobile_presence">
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
                <q-tooltip>{{ props.row.mobile_presence.presence_reason }}</q-tooltip>
              </q-badge>
              <div class="text-caption text-grey-5" style="font-size: 10.5px">
                <span v-if="props.row.mobile_presence.battery_percent !== null">
                  🔋 {{ props.row.mobile_presence.battery_percent }}%{{ props.row.mobile_presence.is_charging ? "⚡" : "" }}
                </span>
                <span v-if="props.row.mobile_presence.wifi_ssid"> &bull; {{ props.row.mobile_presence.wifi_ssid }}</span>
              </div>
            </template>
            <!-- Monitor Status Badge -->
            <template v-else-if="props.row.category === 'monitor'">
              <q-badge :color="props.row.status === 'desconectado' ? 'deep-orange-8' : 'indigo-7'" text-color="white">
                {{ props.row.status === "desconectado" ? "Desconectado" : sourceLabel(props.row.source) }}
              </q-badge>
              <div class="text-caption text-grey-5" style="font-size: 10.5px">
                {{ props.row.status === "desconectado" ? "Verificar local" : "Conectado" }}
              </div>
            </template>
            <!-- Standard Agent / Assetless Badges -->
            <template v-else>
              <q-badge
                v-if="props.row.has_agent"
                :color="props.row.status === 'online' ? 'positive' : props.row.status === 'overdue' ? 'negative' : 'warning'"
                :text-color="props.row.status === 'offline' ? 'black' : 'white'"
              >
                Agente {{ props.row.status === "online" ? "Online" : props.row.status === "overdue" ? "Vencido" : "Offline" }}
              </q-badge>
              <q-badge v-else color="blue-grey-7">
                {{ sourceLabel(props.row.source) }}
              </q-badge>
              <div class="text-caption text-grey-5" v-if="!props.row.has_agent">
                Status: {{ props.row.lifecycle?.state === "emprestado" ? "Emprestado" : props.row.lifecycle?.state === "manutencao" ? "Manutenção" : props.row.status || "ativo" }}
              </div>
            </template>
          </q-td>
        </template>

        <template v-slot:body-cell-actions="props">
          <q-td :props="props" class="text-right no-wrap">
            <!-- Quick Specs, Maintenance & Loan Actions -->
            <q-btn
              dense
              flat
              size="sm"
              color="teal-4"
              icon="visibility"
              @click="openSpecModal(props.row, 'view')"
            >
              <q-tooltip>Ver Especificações Completas &amp; Ficha Técnica</q-tooltip>
            </q-btn>
            <q-btn
              dense
              flat
              size="sm"
              color="deep-orange-4"
              icon="build"
              @click="openSpecModal(props.row, 'maintenance')"
            >
              <q-tooltip>Enviar / Gerenciar Manutenção</q-tooltip>
            </q-btn>
            <q-btn
              dense
              flat
              size="sm"
              color="purple-4"
              icon="handshake"
              @click="openSpecModal(props.row, 'loan')"
            >
              <q-tooltip>Emprestar para Pessoa / Termo de Empréstimo</q-tooltip>
            </q-btn>
            <!-- Quick Single-PC Monitor Scan -->
            <q-btn
              v-if="props.row.has_agent && props.row.agent_id && props.row.status === 'online'"
              dense
              flat
              size="sm"
              color="light-blue-4"
              icon="screen_search_desktop"
              :loading="scanningAgentId === props.row.agent_id"
              @click="runSingleAgentMonitorScan(props.row)"
            >
              <q-tooltip>Escanear monitores conectados neste PC</q-tooltip>
            </q-btn>
            <!-- Mobile Actions: QR Pair + History/Checkout + GPS Map -->
            <q-btn
              v-if="props.row.category === 'celular_mobile' && props.row.asset_id"
              dense
              flat
              size="sm"
              color="deep-purple-4"
              icon="qr_code_2"
              @click="openMobileEnrollDialog(props.row)"
            >
              <q-tooltip>Gerar QR Code para vincular este celular</q-tooltip>
            </q-btn>
            <q-btn
              v-if="props.row.category === 'celular_mobile' && props.row.asset_id"
              dense
              flat
              size="sm"
              color="teal-4"
              icon="history"
              @click="openHistoryDialog(props.row)"
            >
              <q-tooltip>Histórico de Entradas/Saídas e Registrar Retirada/Devolução</q-tooltip>
            </q-btn>
            <q-btn
              v-if="props.row.category === 'celular_mobile' && props.row.mobile_presence?.gps_lat !== null && props.row.mobile_presence?.gps_lat !== undefined"
              dense
              flat
              size="sm"
              color="positive"
              icon="place"
              :href="`https://www.google.com/maps?q=${props.row.mobile_presence.gps_lat},${props.row.mobile_presence.gps_lng}`"
              target="_blank"
            >
              <q-tooltip>Abrir última localização GPS no Google Maps</q-tooltip>
            </q-btn>
            <!-- Monitor Movement History -->
            <q-btn
              v-if="props.row.category === 'monitor' && Array.isArray(props.row.extra_data?.movement_history) && (props.row.extra_data?.movement_history as unknown[]).length > 0"
              dense
              flat
              size="sm"
              color="amber-4"
              icon="swap_horiz"
              @click="openHistoryDialog(props.row)"
            >
              <q-tooltip>Ver histórico de movimentação deste monitor</q-tooltip>
            </q-btn>
            <q-btn
              dense
              flat
              size="sm"
              color="primary"
              icon="edit"
              @click="openEditRow(props.row)"
            >
              <q-tooltip>Editar Patrimônio / Dados</q-tooltip>
            </q-btn>
            <q-btn
              v-if="!props.row.has_agent && props.row.asset_id"
              dense
              flat
              size="sm"
              color="negative"
              icon="delete"
              @click="confirmDeleteRow(props.row)"
            >
              <q-tooltip>Remover ativo sem agente do inventário</q-tooltip>
            </q-btn>
          </q-td>
        </template>
      </q-table>
    </div>

    <!-- Sub-Dialog 1: Inclusão Manual / Edição de Patrimônio, Ativo & Passivo de Rede -->
    <q-dialog v-model="showFormDialog" persistent>
      <q-card style="width: 720px; max-width: 96vw">
        <q-bar class="bg-primary text-white">
          <q-icon :name="form.agent_id ? 'computer' : 'router'" class="q-mr-xs" />
          <div class="text-weight-bold">
            {{
              form.agent_id
                ? `Editar Patrimônio & Localização — ${form.name}`
                : form.asset_id
                  ? `Editar Item de Inventário — ${form.name}`
                  : "Inclusão Manual — Ativo / Passivo de Rede ou Equipamento sem Agente"
            }}
          </div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>

        <q-card-section class="q-gutter-y-sm">
          <q-banner v-if="form.agent_id" dense rounded class="bg-blue-grey-9 text-white">
            Este equipamento possui <b>Agente Tactical RMM</b> instalado (Nome/IP/Hardware vêm automaticamente do agente). Preencha o <b>Nº de Patrimônio</b>, Setor e Responsável para consolidar no inventário.
          </q-banner>

          <div class="row q-col-gutter-sm">
            <div class="col-12 col-sm-6">
              <q-select
                v-model="form.site_id"
                :options="siteSelectOptions"
                emit-value
                map-options
                dense
                outlined
                :disable="Boolean(form.agent_id)"
                label="Cliente / Unidade (Site) *"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.patrimonio"
                dense
                outlined
                autofocus
                label="Nº do Patrimônio / Plaqueta / Tombamento"
                placeholder="Ex: PAT-001452"
              >
                <template v-slot:prepend>
                  <q-icon name="qr_code_2" color="teal" />
                </template>
              </q-input>
            </div>
          </div>

          <div class="row q-col-gutter-sm" v-if="!form.agent_id">
            <div class="col-12 col-sm-6">
              <q-select
                v-model="form.category"
                :options="manualCategoryOptions"
                emit-value
                map-options
                dense
                outlined
                label="Classificação (Ativo / Passivo / Controle) *"
                @update:model-value="onFormCategoryChange"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-select
                v-model="form.asset_subtype"
                :options="subtypePresetOptions"
                use-input
                new-value-mode="add-unique"
                input-debounce="0"
                dense
                outlined
                label="Tipo Específico (ex: Switch, Patch Panel, Rack...)"
              />
            </div>
          </div>

          <div class="row q-col-gutter-sm" v-else>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.asset_subtype"
                dense
                outlined
                label="Tipo / Perfil (ex: Estação Recepção, Servidor AD...)"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.responsible"
                dense
                outlined
                label="Responsável / Usuário Principal"
              />
            </div>
          </div>

          <!-- Quick preset chips for Ativo / Passivo de Rede -->
          <div v-if="!form.agent_id" class="row items-center q-gutter-xs">
            <span class="text-caption text-grey-6">Atalhos rápidos:</span>
            <q-chip
              v-for="preset in quickPresets"
              :key="preset.label"
              clickable
              dense
              size="11px"
              color="blue-grey-8"
              text-color="white"
              @click="applyQuickPreset(preset)"
            >
              {{ preset.label }}
            </q-chip>
          </div>

          <div class="row q-col-gutter-sm" v-if="!form.agent_id">
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.name"
                dense
                outlined
                label="Nome / Identificação do Equipamento *"
                placeholder="Ex: SW-CORE-CERES-01 ou RACK-01-TI"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-select
                v-model="form.status"
                :options="statusSelectOptions"
                emit-value
                map-options
                dense
                outlined
                label="Status Operacional"
              />
            </div>
          </div>

          <div class="row q-col-gutter-sm" v-if="!form.agent_id">
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.ip_address"
                dense
                outlined
                label="Endereço IP (se aplicável)"
                placeholder="Ex: 192.168.10.254 (vazio p/ passivo)"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.mac_address"
                dense
                outlined
                label="Endereço MAC (Opcional)"
                placeholder="Ex: AA:BB:CC:DD:EE:FF"
              />
            </div>
          </div>

          <div class="row q-col-gutter-sm" v-if="!form.agent_id">
            <div class="col-12 col-sm-4">
              <q-input v-model="form.manufacturer" dense outlined label="Fabricante" placeholder="Ex: Ubiquiti / Furukawa" />
            </div>
            <div class="col-12 col-sm-4">
              <q-input v-model="form.model_name" dense outlined label="Modelo" placeholder="Ex: USW-24-PoE / Cat6 24P" />
            </div>
            <div class="col-12 col-sm-4">
              <q-input v-model="form.serial_number" dense outlined label="Nº de Série" />
            </div>
          </div>

          <div class="row q-col-gutter-sm">
            <div class="col-12 col-sm-6">
              <q-input
                v-model="form.sector_location"
                dense
                outlined
                label="Setor / Sala / Rack / Porta"
                placeholder="Ex: Recepção Ceres / Rack 01 - U04"
              />
            </div>
            <div class="col-12 col-sm-6" v-if="!form.agent_id">
              <q-input
                v-model="form.responsible"
                dense
                outlined
                label="Responsável / Ponto Focal"
              />
            </div>
            <div class="col-12 col-sm-6" v-else>
              <q-select
                v-model="form.status"
                :options="statusSelectOptions"
                emit-value
                map-options
                dense
                outlined
                label="Situação Operacional (Normal / Manutenção / Emprestado)"
              />
            </div>
          </div>

          <!-- Dedicated Maintenance Fields when Category or Status is Manutenção -->
          <div
            v-if="form.category === 'em_manutencao' || form.status === 'manutencao'"
            class="q-pa-sm"
            style="border-radius: 8px; background: rgba(234, 88, 12, 0.12); border: 1px solid rgba(249, 115, 22, 0.45)"
          >
            <div class="text-caption text-weight-bold text-deep-orange-4 q-mb-xs">
              🔧 Controle de Manutenção / Assistência Técnica
            </div>
            <div class="row q-col-gutter-xs">
              <div class="col-12 col-sm-6">
                <q-input v-model="form.lifecycle_vendor" dense outlined label="Assistência Técnica / Técnico" placeholder="Ex: Dell Garantia / InfoTech" />
              </div>
              <div class="col-12 col-sm-6">
                <q-input v-model="form.lifecycle_ticket" dense outlined label="Nº da OS / Chamado" placeholder="Ex: OS-2026-0412" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_started_at" type="date" dense outlined label="Data de Envio" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_expected_return" type="date" dense outlined label="Previsão de Retorno" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_reason" dense outlined label="Defeito / Motivo" placeholder="Ex: Não liga / Troca de tela" />
              </div>
            </div>
          </div>

          <!-- Dedicated Loan Fields when Category or Status is Emprestado -->
          <div
            v-if="form.category === 'emprestado' || form.status === 'emprestado'"
            class="q-pa-sm"
            style="border-radius: 8px; background: rgba(147, 51, 234, 0.12); border: 1px solid rgba(168, 85, 247, 0.45)"
          >
            <div class="text-caption text-weight-bold text-purple-4 q-mb-xs">
              🤝 Controle de Empréstimo — Pessoa Responsável pela Retirada
            </div>
            <div class="row q-col-gutter-xs">
              <div class="col-12 col-sm-6">
                <q-input v-model="form.lifecycle_borrower" dense outlined label="Emprestado para (Nome da Pessoa) *" placeholder="Ex: Dra. Mariana Silva / João Pedro" />
              </div>
              <div class="col-12 col-sm-6">
                <q-input v-model="form.lifecycle_borrower_contact" dense outlined label="Setor / Telefone / Documento" placeholder="Ex: Enfermagem • (62) 99999-0000" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_started_at" type="date" dense outlined label="Data do Empréstimo" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_expected_return" type="date" dense outlined label="Previsão de Devolução" />
              </div>
              <div class="col-12 col-sm-4">
                <q-input v-model="form.lifecycle_reason" dense outlined label="Motivo / Local de Uso" placeholder="Ex: Plantão externo / Evento" />
              </div>
            </div>
          </div>

          <div class="row q-col-gutter-sm" v-if="!form.agent_id && form.category === 'celular_mobile'">
            <div class="col-12 col-sm-4">
              <q-input v-model="form.imei" dense outlined label="IMEI do Aparelho" placeholder="Ex: 358912345678901" />
            </div>
            <div class="col-12 col-sm-4">
              <q-input v-model="form.phone_number" dense outlined label="Linha / Chip (DDD+Número)" placeholder="Ex: (62) 99999-0000" />
            </div>
            <div class="col-12 col-sm-4">
              <q-input v-model="form.unit_wifi_ssids" dense outlined label="Wi-Fi da Unidade (SSID)" placeholder="Ex: CRD-CORP, CRD-WIRELESS" />
            </div>
          </div>

          <q-input
            v-model="form.notes"
            type="textarea"
            rows="2"
            dense
            outlined
            label="Observações Técnicas / Portas / VLAN / Manutenção"
          />
        </q-card-section>

        <q-separator />
        <q-card-actions align="right">
          <q-btn flat label="Cancelar" v-close-popup />
          <q-btn
            color="positive"
            icon="save"
            label="Salvar no Inventário"
            :loading="savingForm"
            @click="submitForm"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Sub-Dialog 2: Importação CSV / Advanced IP Scanner -->
    <q-dialog v-model="showImportDialog" persistent>
      <q-card style="width: 1020px; max-width: 97vw; max-height: 92vh" class="column no-wrap">
        <q-bar class="bg-indigo-9 text-white">
          <q-icon name="upload_file" class="q-mr-xs" />
          <div class="text-weight-bold">
            Importar Tabela de Rede / Planilha (Advanced IP Scanner CSV, TSV ou Excel)
          </div>
          <q-space />
          <q-btn
            dense
            outline
            color="teal-2"
            icon="description"
            label="Baixar Modelo CSV"
            no-caps
            class="q-mr-sm"
            @click="downloadTemplateCsv"
          />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>

        <q-card-section class="q-gutter-y-sm col scroll">
          <q-banner dense rounded class="bg-indigo-10 text-white">
            Importa diretamente exportações do <b>Advanced IP Scanner</b> (<code>.csv</code> em Português ou Inglês) ou planilhas Excel (<code>Nome;IP;MAC;Fabricante;Patrimonio;Classificacao;Setor</code>) mesmo em equipamentos <b>sem agente instalado</b>.
          </q-banner>

          <div class="row q-col-gutter-sm items-center">
            <div class="col-12 col-sm-4">
              <q-select
                v-model="importSiteId"
                :options="siteSelectOptions"
                emit-value
                map-options
                dense
                outlined
                label="Unidade / Site de Destino *"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-select
                v-model="importDefaultCategory"
                :options="importCategoryOptions"
                emit-value
                map-options
                dense
                outlined
                label="Classificação Padrão dos Itens"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-file
                v-model="importFile"
                accept=".csv,.tsv,.txt"
                dense
                outlined
                clearable
                label="Selecionar arquivo .CSV / .TXT"
                @update:model-value="onImportFileSelected"
              >
                <template v-slot:prepend>
                  <q-icon name="attach_file" />
                </template>
              </q-file>
            </div>
          </div>

          <q-input
            v-model="importRawText"
            type="textarea"
            rows="4"
            dense
            outlined
            label="Ou cole aqui os dados da planilha / CSV do Advanced IP Scanner"
            placeholder="Status;Nome;IP;Fabricante;Endereço MAC;Patrimonio;Setor"
            @update:model-value="parseImportText"
          />

          <div class="row q-gutter-md items-center">
            <q-checkbox
              v-model="importReplacePrevious"
              dense
              label="Substituir importações CSV anteriores desta unidade (mantém inclusões manuais e agentes)"
            />
            <q-checkbox
              v-model="importSkipAgents"
              dense
              label="Ignorar IPs/Hostnames que já possuem Agente Tactical"
            />
            <q-space />
            <q-badge v-if="parsedImportRows.length" color="teal-7" class="q-pa-xs">
              {{ parsedImportRows.length }} linha(s) detectada(s) (Separador: {{ detectedDelimiterLabel }})
            </q-badge>
          </div>

          <!-- Preview Table -->
          <q-table
            v-if="parsedImportRows.length"
            :rows="parsedImportRows"
            :columns="importPreviewColumns"
            row-key="__idx"
            dense
            flat
            bordered
            :pagination="{ rowsPerPage: 8 }"
            style="max-height: 300px"
          />
        </q-card-section>

        <q-separator />
        <q-card-actions align="right">
          <q-btn flat label="Cancelar" v-close-popup />
          <q-btn
            color="primary"
            icon="cloud_upload"
            :label="`Importar ${parsedImportRows.length} Equipamento(s)`"
            :disable="!parsedImportRows.length || !importSiteId"
            :loading="importing"
            @click="submitImport"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Sub-Dialog 3: Vincular Celular (QR Code + APK Android 24h) -->
    <q-dialog v-model="showMobileEnrollDialog">
      <q-card style="width: 680px; max-width: 96vw; border-radius: 12px; overflow: hidden">
        <q-bar style="background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%); color: #FFFFFF">
          <q-icon name="qr_code_2" style="color: #99DDC8" class="q-mr-xs" />
          <div class="text-weight-bold">Vincular Celular / Tablet ao Inventário (Android &amp; iPhone)</div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>
        <div style="height: 3px; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

        <q-card-section class="q-pa-md q-gutter-y-sm">
          <div class="row q-col-gutter-sm">
            <div class="col-12 col-sm-6">
              <q-select
                v-model="mobileForm.site_id"
                :options="siteSelectOptions"
                emit-value
                map-options
                dense
                outlined
                label="Empresa / Unidade do Celular *"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="mobileForm.patrimonio"
                dense
                outlined
                label="Nº de Patrimônio"
                placeholder="Ex: PAT-CEL-001"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="mobileForm.device_label"
                dense
                outlined
                label="Nome / Identificação do Celular"
                placeholder="Ex: Celular Recepção 01 - Samsung A15"
              />
            </div>
            <div class="col-12 col-sm-6">
              <q-input
                v-model="mobileForm.sector_location"
                dense
                outlined
                label="Setor / Local"
                placeholder="Ex: Recepção / Enfermagem / Diretoria"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-input
                v-model="mobileForm.responsible"
                dense
                outlined
                label="Responsável"
                placeholder="Ex: Enf. Carla"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-input
                v-model="mobileForm.phone_number"
                dense
                outlined
                label="Número / Chip"
                placeholder="(62) 99999-0000"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-input
                v-model="mobileForm.imei"
                dense
                outlined
                label="IMEI (opcional)"
              />
            </div>
            <div class="col-12 col-sm-8">
              <q-input
                v-model="mobileForm.unit_wifi_ssids"
                dense
                outlined
                label="Nome do Wi-Fi da Unidade (SSID, separado por vírgula)"
                placeholder="Ex: CRD-CORP, CRD-WIRELESS (opcional)"
              />
            </div>
            <div class="col-12 col-sm-4">
              <q-input
                v-model.number="mobileForm.timeout_minutes"
                type="number"
                dense
                outlined
                label="Alerta Fora (min)"
                hint="Minutos sem Wi-Fi = Saiu"
              />
            </div>
          </div>

          <div class="row justify-end q-mt-xs">
            <q-btn
              unelevated
              no-caps
              icon="qr_code_2"
              label="Gerar QR Code de Vínculo"
              color="deep-purple-7"
              :loading="generatingMobileQr"
              @click="generateMobileQr"
            />
          </div>

          <!-- Generated QR Code Area -->
          <div
            v-if="mobileQrDataUrl"
            class="row q-col-gutter-md items-center q-pa-md q-mt-sm"
            style="border-radius: 10px; background: rgba(101, 155, 94, 0.12); border: 1px solid #659B5E"
          >
            <div class="col-12 col-sm-5 text-center">
              <img
                :src="mobileQrDataUrl"
                alt="QR Code Vínculo Celular"
                style="width: 210px; height: 210px; background: #fff; padding: 8px; border-radius: 10px"
              />
            </div>
            <div class="col-12 col-sm-7 q-gutter-y-xs">
              <div class="text-subtitle2 text-weight-bold" style="color: #659B5E">
                QR Code Pronto ({{ mobileQrResult?.site_label }})
              </div>
              <div class="text-caption" style="line-height: 1.5">
                1. Conecte o celular no <b>Wi-Fi da unidade</b>.<br />
                2. Aponte a câmera para o QR Code acima (ou instale o <b>APK Android 24h</b> para rastreamento automático em segundo plano).<br />
                3. Toque em <b>Vincular Celular Agora</b> — ele já entra no inventário com detecção automática de <b>Na Unidade / Saiu da Unidade</b>!
              </div>
              <div class="row q-gutter-xs q-pt-xs">
                <q-btn
                  dense
                  outline
                  no-caps
                  size="sm"
                  color="teal-4"
                  icon="content_copy"
                  label="Copiar Link"
                  @click="copyMobileEnrollUrl"
                />
                <q-btn
                  v-if="mobileQrResult?.apk_ready && mobileQrResult?.apk_url"
                  dense
                  unelevated
                  no-caps
                  size="sm"
                  color="positive"
                  icon="android"
                  label="Baixar APK Android (.apk)"
                  :href="mobileQrResult.apk_url"
                  target="_blank"
                />
              </div>
            </div>
          </div>
        </q-card-section>
      </q-card>
    </q-dialog>

    <!-- Sub-Dialog 4: Histórico de Presença / Movimentação (Celulares & Monitores) -->
    <q-dialog v-model="showHistoryDialog">
      <q-card style="width: 620px; max-width: 96vw; border-radius: 12px; overflow: hidden">
        <q-bar class="bg-teal-10 text-white">
          <q-icon name="history" class="q-mr-xs" />
          <div class="text-weight-bold">
            Histórico — {{ historyRow?.name }}
          </div>
          <q-space />
          <q-btn dense flat icon="close" v-close-popup />
        </q-bar>

        <q-card-section class="q-pa-md q-gutter-y-sm">
          <!-- Mobile checkout / return quick actions -->
          <div
            v-if="historyRow?.category === 'celular_mobile' && historyRow?.asset_id"
            class="q-pa-sm"
            style="border-radius: 8px; background: rgba(40, 63, 59, 0.16); border: 1px solid rgba(153, 221, 200, 0.25)"
          >
            <div class="text-caption text-weight-bold q-mb-xs">
              Registrar Saída Autorizada / Devolução (opcional — a detecção Wi-Fi continua automática)
            </div>
            <div class="row q-col-gutter-xs">
              <div class="col-12 col-sm-5">
                <q-input v-model="movementPerson" dense outlined label="Com quem está?" placeholder="Ex: Dr. Carlos" />
              </div>
              <div class="col-12 col-sm-7">
                <q-input v-model="movementNote" dense outlined label="Motivo / Observação" placeholder="Ex: Plantão externo / Visita" />
              </div>
            </div>
            <div class="row q-gutter-xs q-mt-xs justify-end">
              <q-btn
                dense
                unelevated
                no-caps
                color="deep-orange-7"
                icon="logout"
                label="Registrar Saída da Unidade"
                :loading="savingMovement"
                @click="submitMobileMovement('checkout')"
              />
              <q-btn
                dense
                unelevated
                no-caps
                color="positive"
                icon="login"
                label="Registrar Retorno à Unidade"
                :loading="savingMovement"
                @click="submitMobileMovement('return')"
              />
            </div>
          </div>

          <q-list bordered separator dense style="max-height: 320px; overflow-y: auto; border-radius: 8px">
            <q-item v-for="(ev, idx) in historyEntries" :key="idx">
              <q-item-section avatar>
                <q-icon
                  :name="ev.state === 'na_unidade' ? 'check_circle' : ev.state === 'fora_unidade' ? 'outbound' : 'swap_horiz'"
                  :color="ev.state === 'na_unidade' ? 'positive' : ev.state === 'fora_unidade' ? 'deep-orange-6' : 'amber-6'"
                />
              </q-item-section>
              <q-item-section>
                <q-item-label class="text-weight-medium">{{ ev.event }}</q-item-label>
                <q-item-label caption>{{ ev.label || ev.at }}</q-item-label>
              </q-item-section>
            </q-item>
            <q-item v-if="!historyEntries.length">
              <q-item-section class="text-grey-6 text-caption text-center q-py-md">
                Nenhuma movimentação registrada ainda.
              </q-item-section>
            </q-item>
          </q-list>
        </q-card-section>
      </q-card>
    </q-dialog>

    <!-- Sub-Dialog 5: Especificações Completas, Manutenção & Empréstimo -->
    <EquipmentSpecModal
      v-model="showSpecModal"
      :item="specModalRow"
      :initial-action="specInitialAction"
      @updated="loadInventory"
    />
  </q-card>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { copyToClipboard, useQuasar } from "quasar";
import QRCode from "qrcode";
import EquipmentSpecModal from "@/components/modals/agents/EquipmentSpecModal.vue";
import {
  fetchInventoryAssets,
  saveInventoryAsset,
  deleteInventoryAsset,
  importInventoryAssets,
  scanFleetMonitors,
  scanAgentMonitors,
  autoFillInventorySectors,
  deduplicateInventoryAssets,
  createMobileEnrollToken,
  scanFleetMobilePresence,
  recordMobileMovement,
  getEntityBadgeColor,
  type InventoryAssetRow,
  type InventoryCategory,
  type InventoryImportRowInput,
  type InventorySiteOption,
  type InventorySummaryCounts,
} from "@/api/enhanced";
import { notifyError, notifySuccess } from "@/utils/notify";

const props = defineProps<{
  initialSiteId?: number | null;
}>();

defineEmits<{
  (e: "close"): void;
}>();

const $q = useQuasar();

const loading = ref(false);
const savingForm = ref(false);
const importing = ref(false);
const scanningFleetMonitors = ref(false);
const scanningAgentId = ref<string | null>(null);
const scanningMobilePresence = ref(false);
const autoFillingSectors = ref(false);
const deduplicating = ref(false);

const items = ref<InventoryAssetRow[]>([]);
const sites = ref<InventorySiteOption[]>([]);
const summary = ref<InventorySummaryCounts>({
  total: 0,
  with_agent: 0,
  agentless_total: 0,
  monitores: 0,
  celulares_mobile: 0,
  celulares_na_unidade: 0,
  celulares_fora_unidade: 0,
  ativos_rede: 0,
  passivos_rede: 0,
  estacoes_sem_agente: 0,
  equipamentos_medicos: 0,
  impressoras_perifericos: 0,
  em_manutencao: 0,
  emprestados: 0,
  atrasados: 0,
  with_patrimonio: 0,
  without_patrimonio: 0,
  matched_with_agent: 0,
});

const filterClient = ref("Todos");
const filterSite = ref("Todos");
const filterCategory = ref("all");
const filterMode = ref<
  | "all"
  | "agent_only"
  | "agentless_only"
  | "missing_patrimonio"
  | "in_maintenance"
  | "loaned"
  | "overdue_lifecycle"
  | "external_monitors_only"
  | "internal_screens_only"
>("all");
const search = ref("");
const showSpecModal = ref(false);
const specModalRow = ref<InventoryAssetRow | null>(null);
const specInitialAction = ref<"view" | "maintenance" | "loan">("view");
const tablePagination = ref({
  sortBy: "name",
  descending: false,
  page: 1,
  rowsPerPage: 50,
});

const showFormDialog = ref(false);
const form = ref<{
  asset_id: number | null;
  agent_id: string | null;
  site_id: number | null;
  category: InventoryCategory;
  asset_subtype: string;
  patrimonio: string;
  name: string;
  ip_address: string;
  mac_address: string;
  manufacturer: string;
  model_name: string;
  serial_number: string;
  sector_location: string;
  responsible: string;
  status: string;
  notes: string;
  imei: string;
  phone_number: string;
  unit_wifi_ssids: string;
  lifecycle_vendor: string;
  lifecycle_ticket: string;
  lifecycle_borrower: string;
  lifecycle_borrower_contact: string;
  lifecycle_reason: string;
  lifecycle_started_at: string;
  lifecycle_expected_return: string;
}>({
  asset_id: null,
  agent_id: null,
  site_id: null,
  category: "ativo_rede",
  asset_subtype: "Switch Gerenciável",
  patrimonio: "",
  name: "",
  ip_address: "",
  mac_address: "",
  manufacturer: "",
  model_name: "",
  serial_number: "",
  sector_location: "",
  responsible: "",
  status: "ativo",
  notes: "",
  imei: "",
  phone_number: "",
  unit_wifi_ssids: "",
  lifecycle_vendor: "",
  lifecycle_ticket: "",
  lifecycle_borrower: "",
  lifecycle_borrower_contact: "",
  lifecycle_reason: "",
  lifecycle_started_at: "",
  lifecycle_expected_return: "",
});

const showMobileEnrollDialog = ref(false);
const generatingMobileQr = ref(false);
const mobileQrDataUrl = ref("");
const mobileQrResult = ref<{
  enroll_url: string;
  apk_ready: boolean;
  apk_url: string;
  site_label: string;
} | null>(null);
const mobileForm = ref<{
  site_id: number | null;
  asset_id: number | null;
  patrimonio: string;
  device_label: string;
  sector_location: string;
  responsible: string;
  phone_number: string;
  imei: string;
  unit_wifi_ssids: string;
  timeout_minutes: number;
}>({
  site_id: null,
  asset_id: null,
  patrimonio: "",
  device_label: "",
  sector_location: "",
  responsible: "",
  phone_number: "",
  imei: "",
  unit_wifi_ssids: "",
  timeout_minutes: 15,
});

const showHistoryDialog = ref(false);
const historyRow = ref<InventoryAssetRow | null>(null);
const movementPerson = ref("");
const movementNote = ref("");
const savingMovement = ref(false);

const historyEntries = computed(() => {
  const row = historyRow.value;
  if (!row) return [];
  if (row.category === "celular_mobile" && row.mobile_presence?.presence_history) {
    return row.mobile_presence.presence_history;
  }
  const mh = row.extra_data?.movement_history;
  if (Array.isArray(mh)) {
    return mh.map((m: Record<string, unknown>) => ({
      at: String(m.at || ""),
      label: String(m.label || ""),
      state: "move",
      event: String(m.event || ""),
    }));
  }
  return [];
});

const showImportDialog = ref(false);
const importSiteId = ref<number | null>(null);
const importDefaultCategory = ref("auto");
const importFile = ref<File | null>(null);
const importRawText = ref("");
const importReplacePrevious = ref(false);
const importSkipAgents = ref(false);
const detectedDelimiter = ref(";");
const parsedImportRows = ref<(InventoryImportRowInput & { __idx: number })[]>([]);

const categoryFilterOptions = [
  { label: "Todas as Classificações", value: "all" },
  { label: "Ativo Monitorado (Com Agente)", value: "ativo_monitorado" },
  { label: "Monitor / Tela", value: "monitor" },
  { label: "Celular / Tablet Corporativo", value: "celular_mobile" },
  { label: "Equipamento em Manutenção", value: "em_manutencao" },
  { label: "Equipamento Emprestado", value: "emprestado" },
  { label: "Ativo de Rede (Switch/Roteador/AP/Firewall)", value: "ativo_rede" },
  { label: "Passivo de Rede (Rack/Patch Panel/Cabo/Tomada)", value: "passivo_rede" },
  { label: "Computador / Servidor (Sem Agente)", value: "estacao_sem_agente" },
  { label: "Equipamento Médico / Diagnose", value: "equipamento_medico" },
  { label: "Impressora / CFTV / Ponto / Periférico", value: "impressora_periferico" },
];

const manualCategoryOptions = categoryFilterOptions.filter((o) => o.value !== "all" && o.value !== "ativo_monitorado");

const importCategoryOptions = [
  { label: "Auto-detectar por Nome/Fabricante (Recomendado)", value: "auto" },
  ...manualCategoryOptions,
];

const modeFilterOptions = [
  { label: "Todos os Itens", value: "all" },
  { label: "Somente Monitores Externos / TVs", value: "external_monitors_only" },
  { label: "Somente Telas Integradas (Notebooks)", value: "internal_screens_only" },
  { label: "Somente Em Manutenção", value: "in_maintenance" },
  { label: "Somente Emprestados", value: "loaned" },
  { label: "Atrasados (Manut. / Emprést.)", value: "overdue_lifecycle" },
  { label: "Somente Sem Agente", value: "agentless_only" },
  { label: "Somente Com Agente", value: "agent_only" },
  { label: "Sem Nº de Patrimônio", value: "missing_patrimonio" },
];

const statusSelectOptions = [
  { label: "Ativo / Em Operação", value: "ativo" },
  { label: "Em Manutenção (Assistência)", value: "manutencao" },
  { label: "Emprestado (Com Pessoa)", value: "emprestado" },
  { label: "Reserva / Estoque", value: "reserva" },
  { label: "Desconectado", value: "desconectado" },
  { label: "Inativo / Baixado", value: "inativo" },
];

const quickPresets = [
  { label: "Em Manutenção", category: "em_manutencao" as InventoryCategory, subtype: "Equipamento em Manutenção" },
  { label: "Emprestado", category: "emprestado" as InventoryCategory, subtype: "Equipamento Emprestado" },
  { label: "Monitor Externo", category: "monitor" as InventoryCategory, subtype: "Monitor Externo" },
  { label: "Celular Corporativo", category: "celular_mobile" as InventoryCategory, subtype: "Smartphone Corporativo" },
  { label: "Tablet Corporativo", category: "celular_mobile" as InventoryCategory, subtype: "Tablet Corporativo" },
  { label: "Switch", category: "ativo_rede" as InventoryCategory, subtype: "Switch Gerenciável" },
  { label: "Roteador / Firewall", category: "ativo_rede" as InventoryCategory, subtype: "Roteador / Firewall" },
  { label: "Access Point Wi-Fi", category: "ativo_rede" as InventoryCategory, subtype: "Access Point (Wi-Fi)" },
  { label: "Rack de Rede", category: "passivo_rede" as InventoryCategory, subtype: "Rack de Rede" },
  { label: "Patch Panel", category: "passivo_rede" as InventoryCategory, subtype: "Patch Panel" },
  { label: "Nobreak", category: "passivo_rede" as InventoryCategory, subtype: "Nobreak / Estabilizador" },
  { label: "Impressora", category: "impressora_periferico" as InventoryCategory, subtype: "Impressora / Multifuncional" },
  { label: "Câmera IP / NVR", category: "impressora_periferico" as InventoryCategory, subtype: "Câmera IP / CFTV" },
  { label: "Equipamento Médico", category: "equipamento_medico" as InventoryCategory, subtype: "Equipamento Médico / Diagnose" },
];

const subtypePresetOptions = computed(() => {
  if (form.value.category === "em_manutencao" || form.value.category === "emprestado") {
    return [
      "Notebook",
      "Desktop / Estação",
      "Monitor / Tela",
      "Celular / Tablet",
      "Impressora / Scanner",
      "Equipamento Médico",
      "Projetor / TV",
      "Switch / Roteador",
      "Periférico / Acessório",
    ];
  }
  if (form.value.category === "monitor") {
    return [
      "Monitor Externo",
      "Monitor Diagnóstico / Médico (DICOM)",
      "Tela Integrada (Notebook)",
      "TV / Painel de Senha",
    ];
  }
  if (form.value.category === "celular_mobile") {
    return [
      "Smartphone Corporativo",
      "Tablet Corporativo",
      "Coletor / Scanner Mobile",
    ];
  }
  if (form.value.category === "passivo_rede") {
    return [
      "Rack de Rede",
      "Patch Panel",
      "Switch Não-Gerenciável",
      "Ponto de Rede / Keystone",
      "Cabeamento / Fibra Óptica",
      "Conversor de Mídia",
      "Nobreak / Estabilizador",
      "Régua / Organizador de Cabos",
    ];
  }
  if (form.value.category === "ativo_rede") {
    return [
      "Switch Gerenciável",
      "Switch PoE",
      "Roteador",
      "Firewall",
      "Access Point (Wi-Fi)",
      "Nobreak Gerenciável (SNMP)",
      "Controladora Wireless",
    ];
  }
  if (form.value.category === "equipamento_medico") {
    return [
      "Tomógrafo",
      "Ressonância Magnética",
      "Raio-X / CR / DR",
      "Ultrassom",
      "Mamógrafo",
      "Workstation DICOM",
      "Analisador Laboratorial",
    ];
  }
  if (form.value.category === "impressora_periferico") {
    return [
      "Impressora / Multifuncional",
      "Impressora Térmica / Etiqueta",
      "Scanner",
      "Câmera IP / NVR / DVR",
      "Relógio de Ponto",
      "Telefone IP / ATA",
    ];
  }
  return ["Desktop", "Notebook", "Servidor Físico / VM", "Thin Client / Mini PC", "Totem / Painel Senha"];
});

const columns = [
  { name: "patrimonio", label: "Nº Patrimônio", field: "patrimonio", sortable: true, align: "left" as const },
  { name: "name", label: "Equipamento / Hostname", field: "name", sortable: true, align: "left" as const },
  { name: "category", label: "Classificação", field: "category", sortable: true, align: "left" as const },
  { name: "site", label: "Empresa / Unidade", field: "client_name", sortable: true, align: "left" as const },
  { name: "sector_location", label: "Setor / Localização", field: "sector_location", sortable: true, align: "left" as const },
  { name: "network", label: "IP / MAC / PC Vinculado", field: "ip_address", sortable: true, align: "left" as const },
  { name: "hardware", label: "Fabricante / Modelo / Série", field: "manufacturer", sortable: true, align: "left" as const },
  { name: "status_source", label: "Origem / Status", field: "status", sortable: true, align: "center" as const },
  { name: "actions", label: "Ações", field: "actions", align: "right" as const },
];

const importPreviewColumns = [
  { name: "name", label: "Nome", field: "name", align: "left" as const },
  { name: "ip_address", label: "IP", field: "ip_address", align: "left" as const },
  { name: "mac_address", label: "MAC", field: "mac_address", align: "left" as const },
  { name: "manufacturer", label: "Fabricante", field: "manufacturer", align: "left" as const },
  { name: "patrimonio", label: "Patrimônio", field: "patrimonio", align: "left" as const },
  { name: "category", label: "Classificação", field: "category", align: "left" as const },
  { name: "sector_location", label: "Setor", field: "sector_location", align: "left" as const },
  { name: "notes", label: "Observações", field: "notes", align: "left" as const },
];

const siteSelectOptions = computed(() =>
  sites.value.map((s) => ({
    label: s.label,
    value: s.id,
  })),
);

const clientFilterOptions = computed(() => {
  const set = new Set<string>(sites.value.map((s) => s.client_name).filter(Boolean));
  return ["Todos", ...Array.from(set).sort()];
});

const siteFilterOptions = computed(() => {
  const filtered =
    filterClient.value === "Todos"
      ? sites.value
      : sites.value.filter((s) => s.client_name === filterClient.value);
  const set = new Set<string>(filtered.map((s) => s.name).filter(Boolean));
  return ["Todos", ...Array.from(set).sort()];
});

const companyUnitSummary = computed(() => {
  const map = new Map<
    string,
    { key: string; client: string; site: string; total: number; withAgent: number; agentless: number }
  >();
  for (const r of items.value) {
    const c = r.client_name || "Sem Empresa";
    const s = r.site_name || "Sem Unidade";
    const key = `${c}:::${s}`;
    const existing = map.get(key) || {
      key,
      client: c,
      site: s,
      total: 0,
      withAgent: 0,
      agentless: 0,
    };
    existing.total += 1;
    if (r.has_agent) existing.withAgent += 1;
    else existing.agentless += 1;
    map.set(key, existing);
  }
  return Array.from(map.values()).sort((a, b) => a.key.localeCompare(b.key));
});

function onClientFilterChange(newClient: string) {
  if (newClient === "Todos") {
    filterSite.value = "Todos";
    return;
  }
  const clientSites = sites.value.filter((s) => s.client_name === newClient);
  if (clientSites.length === 1) {
    filterSite.value = clientSites[0].name;
  } else {
    filterSite.value = "Todos";
  }
}

function selectCompanyUnit(client: string, site: string) {
  if (filterClient.value === client && filterSite.value === site) {
    filterClient.value = "Todos";
    filterSite.value = "Todos";
  } else {
    filterClient.value = client;
    filterSite.value = site;
  }
}

const unitScopedItems = computed(() =>
  items.value.filter((r) => {
    if (filterClient.value !== "Todos" && r.client_name !== filterClient.value) return false;
    if (filterSite.value !== "Todos" && r.site_name !== filterSite.value) return false;
    return true;
  }),
);

const scopedSummary = computed<InventorySummaryCounts>(() => {
  const list = unitScopedItems.value;
  const withAgent = list.filter((r) => r.has_agent).length;
  const withPat = list.filter((r) => Boolean((r.patrimonio || "").trim())).length;
  const mobiles = list.filter((r) => r.category === "celular_mobile");
  return {
    total: list.length,
    with_agent: withAgent,
    agentless_total: list.length - withAgent,
    monitores: list.filter((r) => r.category === "monitor").length,
    celulares_mobile: mobiles.length,
    celulares_na_unidade: mobiles.filter((r) => r.mobile_presence?.presence_state === "na_unidade").length,
    celulares_fora_unidade: mobiles.filter((r) => r.mobile_presence?.presence_state === "fora_unidade").length,
    ativos_rede: list.filter((r) => r.category === "ativo_rede").length,
    passivos_rede: list.filter((r) => r.category === "passivo_rede").length,
    estacoes_sem_agente: list.filter((r) => r.category === "estacao_sem_agente").length,
    equipamentos_medicos: list.filter((r) => r.category === "equipamento_medico").length,
    impressoras_perifericos: list.filter((r) => r.category === "impressora_periferico").length,
    em_manutencao: list.filter((r) => r.lifecycle?.state === "manutencao").length,
    emprestados: list.filter((r) => r.lifecycle?.state === "emprestado").length,
    atrasados: list.filter((r) => Boolean(r.lifecycle?.is_overdue)).length,
    with_patrimonio: withPat,
    without_patrimonio: list.length - withPat,
    matched_with_agent: list.filter((r) => !r.has_agent && Boolean(r.matched_agent_id)).length,
  };
});

const activeScopeBadge = computed(() => {
  if (filterClient.value !== "Todos" && filterSite.value !== "Todos") {
    return `${filterClient.value} / ${filterSite.value}`;
  }
  if (filterClient.value !== "Todos") {
    return `${filterClient.value} (Todas as Unidades)`;
  }
  if (filterSite.value !== "Todos") {
    return `Unidade: ${filterSite.value}`;
  }
  return "Todas as Empresas e Unidades";
});

const activeFileSlug = computed(() => {
  const raw =
    filterClient.value !== "Todos" && filterSite.value !== "Todos"
      ? `${filterClient.value}-${filterSite.value}`
      : filterClient.value !== "Todos"
        ? filterClient.value
        : filterSite.value !== "Todos"
          ? filterSite.value
          : "Geral-Todas-Unidades";
  return raw
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-zA-Z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "");
});

function formatHardwareLabel(manufacturer?: string | null, modelName?: string | null): string {
  const m = String(manufacturer || "").trim();
  const mod = String(modelName || "").trim();
  if (!m && !mod) return "-";
  if (!m) return mod;
  if (!mod) return m;
  const mLower = m.toLowerCase();
  const modLower = mod.toLowerCase();
  if (modLower === mLower || modLower.startsWith(mLower)) return mod;
  const firstWord = mLower.split(/[\s,/]+/)[0];
  if (firstWord.length >= 3 && modLower.startsWith(firstWord)) return mod;
  return `${m} — ${mod}`;
}

function extractRowFunction(row: InventoryAssetRow): string {
  const notes = String(row.notes || "").trim();
  if (notes) {
    const clean = notes
      .replace(/^Fun[çc][ãa]o:\s*/i, "")
      .split("|")[0]
      .trim();
    if (clean) return clean;
  }
  const osText = String(row.operating_system || "").trim();
  if (osText && osText !== row.asset_subtype) return osText;
  return "";
}

const detectedDelimiterLabel = computed(() => {
  if (detectedDelimiter.value === ";") return "Ponto e vírgula (;)";
  if (detectedDelimiter.value === "\t") return "Tabulação (TAB)";
  return "Vírgula (,)";
});

const filteredRows = computed(() => {
  const q = search.value.trim().toLowerCase();
  return unitScopedItems.value.filter((r) => {
    if (filterCategory.value === "em_manutencao") {
      if (r.lifecycle?.state !== "manutencao") return false;
    } else if (filterCategory.value === "emprestado") {
      if (r.lifecycle?.state !== "emprestado") return false;
    } else if (filterCategory.value !== "all" && r.category !== filterCategory.value) {
      return false;
    }
    if (filterMode.value === "agent_only" && !r.has_agent) return false;
    if (filterMode.value === "agentless_only" && r.has_agent) return false;
    if (filterMode.value === "missing_patrimonio" && (r.patrimonio || "").trim()) return false;
    if (filterMode.value === "in_maintenance" && r.lifecycle?.state !== "manutencao") return false;
    if (filterMode.value === "loaned" && r.lifecycle?.state !== "emprestado") return false;
    if (filterMode.value === "overdue_lifecycle" && !r.lifecycle?.is_overdue) return false;
    if (filterMode.value === "external_monitors_only") {
      if (r.category !== "monitor" || Boolean(r.extra_data?.is_internal)) return false;
    }
    if (filterMode.value === "internal_screens_only") {
      if (r.category !== "monitor" || !r.extra_data?.is_internal) return false;
    }
    if (q) {
      const hay = [
        r.patrimonio,
        r.name,
        r.ip_address,
        r.mac_address,
        r.manufacturer,
        r.model_name,
        r.serial_number,
        r.sector_location,
        r.responsible,
        r.asset_subtype,
        r.client_name,
        r.site_name,
        r.linked_pc?.hostname,
        r.linked_pc?.ip,
        r.linked_pc?.model,
        r.matched_agent_hostname,
        r.lifecycle?.borrower,
        r.lifecycle?.borrower_contact,
        r.lifecycle?.vendor,
        r.lifecycle?.ticket,
        r.lifecycle?.reason,
        r.notes,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

function categoryBadgeColor(cat: string): string {
  switch (cat) {
    case "ativo_monitorado":
      return "light-blue-8";
    case "monitor":
      return "indigo-7";
    case "celular_mobile":
      return "pink-7";
    case "em_manutencao":
      return "deep-orange-7";
    case "emprestado":
      return "purple-7";
    case "ativo_rede":
      return "teal-7";
    case "passivo_rede":
      return "amber-9";
    case "equipamento_medico":
      return "deep-purple-6";
    case "impressora_periferico":
      return "cyan-8";
    default:
      return "blue-grey-6";
  }
}

function shortCategoryLabel(cat: string): string {
  switch (cat) {
    case "ativo_monitorado":
      return "Agente Tactical";
    case "monitor":
      return "Monitor / Tela";
    case "celular_mobile":
      return "Celular / Mobile";
    case "em_manutencao":
      return "Em Manutenção";
    case "emprestado":
      return "Emprestado";
    case "ativo_rede":
      return "Ativo de Rede";
    case "passivo_rede":
      return "Passivo de Rede";
    case "equipamento_medico":
      return "Equipamento Médico";
    case "impressora_periferico":
      return "Impressora / CFTV";
    default:
      return "PC / Servidor sem Agente";
  }
}

function sourceLabel(src: string): string {
  if (src === "monitor_auto_sync") return "Auto EDID";
  if (src === "mobile_android_apk") return "APK Android 24h";
  if (src === "mobile_pwa" || src === "mobile_agent") return "Agente Mobile";
  if (src === "advanced_ip_scanner") return "Advanced IP Scanner";
  if (src === "csv_import") return "Importação CSV";
  if (src === "lan_discovery") return "Descoberta LAN";
  if (src === "agent_sync") return "Agente Tactical";
  return "Inclusão Manual";
}

function resetQuickFilters() {
  filterCategory.value = "all";
  filterMode.value = "all";
}

function quickFilterCategory(cat: string) {
  filterCategory.value = filterCategory.value === cat ? "all" : cat;
  filterMode.value = "all";
}

function quickFilterAgent(mode: "agent_only" | "agentless_only" | "missing_patrimonio") {
  filterCategory.value = "all";
  filterMode.value = filterMode.value === mode ? "all" : mode;
}

function openSpecModal(row: InventoryAssetRow, action: "view" | "maintenance" | "loan" = "view") {
  specModalRow.value = row;
  specInitialAction.value = action;
  showSpecModal.value = true;
}

function openLinkedPcSpecs(monRow: InventoryAssetRow) {
  const targetId = monRow.linked_pc?.agent_id || monRow.matched_agent_id;
  const targetHost = (monRow.linked_pc?.hostname || monRow.matched_agent_hostname || "").toUpperCase();
  const pcRow = items.value.find(
    (it) =>
      (targetId && it.agent_id === targetId) ||
      (targetHost && it.has_agent && (it.name || "").toUpperCase() === targetHost),
  );
  if (pcRow) {
    openSpecModal(pcRow, "view");
  } else {
    openSpecModal(monRow, "view");
  }
}

function onFormCategoryChange(cat: InventoryCategory) {
  if (cat === "em_manutencao") {
    form.value.status = "manutencao";
    if (!form.value.lifecycle_started_at) form.value.lifecycle_started_at = new Date().toISOString().slice(0, 10);
  } else if (cat === "emprestado") {
    form.value.status = "emprestado";
    if (!form.value.lifecycle_started_at) form.value.lifecycle_started_at = new Date().toISOString().slice(0, 10);
  }
}

function applyQuickPreset(preset: { label: string; category: InventoryCategory; subtype: string }) {
  form.value.category = preset.category;
  form.value.asset_subtype = preset.subtype;
  onFormCategoryChange(preset.category);
}

function defaultSiteId(): number | null {
  if (props.initialSiteId && sites.value.some((s) => s.id === props.initialSiteId)) {
    return props.initialSiteId;
  }
  if (filterSite.value !== "Todos") {
    const found = sites.value.find(
      (s) => s.name === filterSite.value && (filterClient.value === "Todos" || s.client_name === filterClient.value),
    );
    if (found) return found.id;
  }
  return sites.value[0]?.id ?? null;
}

function openCreateManual() {
  form.value = {
    asset_id: null,
    agent_id: null,
    site_id: defaultSiteId(),
    category: "ativo_rede",
    asset_subtype: "Switch Gerenciável",
    patrimonio: "",
    name: "",
    ip_address: "",
    mac_address: "",
    manufacturer: "",
    model_name: "",
    serial_number: "",
    sector_location: "",
    responsible: "",
    status: "ativo",
    notes: "",
    imei: "",
    phone_number: "",
    unit_wifi_ssids: "",
    lifecycle_vendor: "",
    lifecycle_ticket: "",
    lifecycle_borrower: "",
    lifecycle_borrower_contact: "",
    lifecycle_reason: "",
    lifecycle_started_at: new Date().toISOString().slice(0, 10),
    lifecycle_expected_return: "",
  };
  showFormDialog.value = true;
}

function openEditRow(row: InventoryAssetRow) {
  const ex = (row.extra_data || {}) as Record<string, unknown>;
  const lc = row.lifecycle;
  const ssids = Array.isArray(ex.unit_wifi_ssids) ? (ex.unit_wifi_ssids as string[]).join(", ") : "";
  form.value = {
    asset_id: row.asset_id,
    agent_id: row.agent_id,
    site_id: row.site_id,
    category: row.category,
    asset_subtype: row.asset_subtype || "",
    patrimonio: row.patrimonio || "",
    name: row.name,
    ip_address: row.ip_address || "",
    mac_address: row.mac_address || "",
    manufacturer: row.manufacturer || "",
    model_name: row.model_name || "",
    serial_number: row.serial_number || "",
    sector_location: row.sector_location || "",
    responsible: row.responsible || "",
    status: row.operational_status || (lc?.state === "manutencao" ? "manutencao" : lc?.state === "emprestado" ? "emprestado" : row.has_agent ? "ativo" : row.status || "ativo"),
    notes: row.notes || "",
    imei: String(ex.imei || row.mobile_presence?.imei || ""),
    phone_number: String(ex.phone_number || row.mobile_presence?.phone_number || ""),
    unit_wifi_ssids: ssids,
    lifecycle_vendor: lc?.vendor || "",
    lifecycle_ticket: lc?.ticket || "",
    lifecycle_borrower: lc?.borrower || "",
    lifecycle_borrower_contact: lc?.borrower_contact || "",
    lifecycle_reason: lc?.reason || "",
    lifecycle_started_at: lc?.started_at || "",
    lifecycle_expected_return: lc?.expected_return || "",
  };
  showFormDialog.value = true;
}

function extractErrMsg(e: unknown, fallback: string): string {
  if (e && typeof e === "object" && "response" in e) {
    const resp = (e as { response?: { data?: { error?: unknown } } }).response;
    if (resp?.data?.error) return String(resp.data.error);
  }
  return fallback;
}

function resolveSelectedScopeIds(): { site_id?: number; client_id?: number } {
  if (filterSite.value !== "Todos") {
    const found = sites.value.find(
      (s) => s.name === filterSite.value && (filterClient.value === "Todos" || s.client_name === filterClient.value),
    );
    if (found) return { site_id: found.id };
  }
  if (filterClient.value !== "Todos") {
    const found = sites.value.find((s) => s.client_name === filterClient.value);
    if (found) return { client_id: found.client_id };
  }
  return {};
}

async function runFleetMonitorScan() {
  scanningFleetMonitors.value = true;
  try {
    const scope = resolveSelectedScopeIds();
    const res = await scanFleetMonitors(scope);
    notifySuccess(
      `Monitores escaneados (${res.scanned_ok}/${res.total_agents_eligible} PCs online): ` +
        `${res.total_displays_found} tela(s) detectada(s) — ${res.monitors_created} nova(s), ` +
        `${res.monitors_updated} atualizada(s)` +
        (res.monitors_moved ? `, ${res.monitors_moved} movida(s)` : "") +
        (res.monitors_disconnected ? `, ${res.monitors_disconnected} desconectada(s)` : "") +
        (res.duplicates_removed ? `, ${res.duplicates_removed} duplicado(s) unificado(s)` : "") +
        ".",
    );
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao escanear monitores da unidade."));
  } finally {
    scanningFleetMonitors.value = false;
  }
}

async function runSingleAgentMonitorScan(row: InventoryAssetRow) {
  if (!row.agent_id) return;
  scanningAgentId.value = row.agent_id;
  try {
    const res = await scanAgentMonitors(row.agent_id);
    notifySuccess(`${res.displays_found} tela(s) detectada(s) em ${res.hostname} e sincronizada(s) no inventário!`);
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, `Falha ao escanear monitores de ${row.name}.`));
  } finally {
    scanningAgentId.value = null;
  }
}

async function runAutoFillSectors() {
  autoFillingSectors.value = true;
  try {
    const scope = resolveSelectedScopeIds();
    const res = await autoFillInventorySectors(scope);
    notifySuccess(
      `Auto-Setor concluído: ${res.updated_pcs} PC(s) e ${res.updated_monitors} monitor(es) preenchidos automaticamente pelo AD/Nome!`,
    );
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao preencher setores automaticamente."));
  } finally {
    autoFillingSectors.value = false;
  }
}

async function runDeduplicateInventory() {
  deduplicating.value = true;
  try {
    const scope = resolveSelectedScopeIds();
    const res = await deduplicateInventoryAssets(scope);
    if (res.total_removed === 0) {
      notifySuccess("Auditoria concluída: nenhum item duplicado encontrado — inventário 100% limpo!");
    } else {
      notifySuccess(
        `Limpeza concluída: ${res.monitors_merged} monitor(es), ${res.mobiles_merged || 0} celular(es) e ${res.agentless_merged} estação(ões) redundante(s) unificado(s) preservando patrimônio e histórico!`,
      );
    }
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao auditar/limpar duplicados no inventário."));
  } finally {
    deduplicating.value = false;
  }
}

function openMobileEnrollDialog(existingRow?: InventoryAssetRow) {
  const ex = (existingRow?.extra_data || {}) as Record<string, unknown>;
  const ssids = Array.isArray(ex.unit_wifi_ssids) ? (ex.unit_wifi_ssids as string[]).join(", ") : "";
  mobileForm.value = {
    site_id: existingRow?.site_id || defaultSiteId(),
    asset_id: existingRow?.asset_id || null,
    patrimonio: existingRow?.patrimonio || "",
    device_label: existingRow?.name || "",
    sector_location: existingRow?.sector_location || "",
    responsible: existingRow?.responsible || "",
    phone_number: String(ex.phone_number || existingRow?.mobile_presence?.phone_number || ""),
    imei: String(ex.imei || existingRow?.mobile_presence?.imei || ""),
    unit_wifi_ssids: ssids,
    timeout_minutes: Number(ex.timeout_minutes || 15),
  };
  mobileQrDataUrl.value = "";
  mobileQrResult.value = null;
  showMobileEnrollDialog.value = true;
}

async function generateMobileQr() {
  if (!mobileForm.value.site_id) {
    notifyError("Selecione a Empresa / Unidade do celular.");
    return;
  }
  generatingMobileQr.value = true;
  try {
    const res = await createMobileEnrollToken({
      site_id: mobileForm.value.site_id,
      asset_id: mobileForm.value.asset_id,
      patrimonio: mobileForm.value.patrimonio.trim(),
      device_label: mobileForm.value.device_label.trim(),
      sector_location: mobileForm.value.sector_location.trim(),
      responsible: mobileForm.value.responsible.trim(),
      phone_number: mobileForm.value.phone_number.trim(),
      imei: mobileForm.value.imei.trim(),
      unit_wifi_ssids: mobileForm.value.unit_wifi_ssids.trim(),
      timeout_minutes: mobileForm.value.timeout_minutes || 15,
    });
    mobileQrResult.value = {
      enroll_url: res.enroll_url,
      apk_ready: res.apk_ready,
      apk_url: res.apk_url,
      site_label: res.site_label,
    };
    mobileQrDataUrl.value = await QRCode.toDataURL(res.enroll_url, {
      width: 240,
      margin: 1,
      color: { dark: "#14221F", light: "#FFFFFF" },
    });
    notifySuccess("QR Code gerado! Aponte a câmera do celular conectado no Wi-Fi da unidade.");
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao gerar QR Code de vínculo mobile."));
  } finally {
    generatingMobileQr.value = false;
  }
}

function copyMobileEnrollUrl() {
  if (!mobileQrResult.value?.enroll_url) return;
  copyToClipboard(mobileQrResult.value.enroll_url).then(() => {
    notifySuccess("Link de vínculo copiado!");
  });
}

async function runMobilePresenceScan() {
  scanningMobilePresence.value = true;
  try {
    const scope = resolveSelectedScopeIds();
    const res = await scanFleetMobilePresence(scope.site_id ?? null);
    if (res.checked === 0) {
      notifySuccess("Nenhum celular cadastrado ainda nesta seleção. Clique em 'Vincular Celular (QR)' para adicionar.");
    } else {
      notifySuccess(
        `Presença Wi-Fi atualizada: ${res.in_unit} celular(es) NA UNIDADE e ${res.outside_unit} FORA / sem sinal.`,
      );
    }
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Falha ao verificar presença Wi-Fi dos celulares."));
  } finally {
    scanningMobilePresence.value = false;
  }
}

function openHistoryDialog(row: InventoryAssetRow) {
  historyRow.value = row;
  movementPerson.value = row.responsible || "";
  movementNote.value = "";
  showHistoryDialog.value = true;
}

async function submitMobileMovement(action: "checkout" | "return") {
  if (!historyRow.value?.asset_id) return;
  savingMovement.value = true;
  try {
    await recordMobileMovement(historyRow.value.asset_id, {
      action,
      responsible: movementPerson.value.trim(),
      note: movementNote.value.trim(),
    });
    notifySuccess(
      action === "checkout" ? "Saída da unidade registrada!" : "Retorno à unidade registrado!",
    );
    await loadInventory();
    const refreshed = items.value.find((i) => i.asset_id === historyRow.value?.asset_id);
    if (refreshed) historyRow.value = refreshed;
    movementNote.value = "";
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao registrar movimentação do celular."));
  } finally {
    savingMovement.value = false;
  }
}

async function submitForm() {
  if (!form.value.agent_id) {
    if (!form.value.site_id) {
      notifyError("Selecione a Unidade / Site.");
      return;
    }
    if (!form.value.name.trim()) {
      notifyError("Informe o Nome / Identificação do equipamento.");
      return;
    }
  }

  if ((form.value.category === "emprestado" || form.value.status === "emprestado") && !form.value.lifecycle_borrower.trim()) {
    notifyError("Informe o nome da pessoa para quem o equipamento foi emprestado.");
    return;
  }

  savingForm.value = true;
  try {
    const isMaint = form.value.category === "em_manutencao" || form.value.status === "manutencao";
    const isLoan = form.value.category === "emprestado" || form.value.status === "emprestado";
    await saveInventoryAsset({
      asset_id: form.value.asset_id,
      agent_id: form.value.agent_id,
      site_id: form.value.site_id ?? undefined,
      category: form.value.category,
      asset_subtype: form.value.asset_subtype,
      patrimonio: form.value.patrimonio,
      name: form.value.name,
      ip_address: form.value.ip_address,
      mac_address: form.value.mac_address,
      manufacturer: form.value.manufacturer,
      model_name: form.value.model_name,
      serial_number: form.value.serial_number,
      sector_location: form.value.sector_location,
      responsible: form.value.responsible,
      status: form.value.status,
      notes: form.value.notes,
      imei: form.value.category === "celular_mobile" ? form.value.imei : undefined,
      phone_number: form.value.category === "celular_mobile" ? form.value.phone_number : undefined,
      unit_wifi_ssids: form.value.category === "celular_mobile" ? form.value.unit_wifi_ssids : undefined,
      lifecycle_vendor: isMaint ? form.value.lifecycle_vendor : undefined,
      lifecycle_ticket: isMaint ? form.value.lifecycle_ticket : undefined,
      lifecycle_borrower: isLoan ? form.value.lifecycle_borrower : undefined,
      lifecycle_borrower_contact: isLoan ? form.value.lifecycle_borrower_contact : undefined,
      lifecycle_reason: isMaint || isLoan ? form.value.lifecycle_reason : undefined,
      lifecycle_started_at: isMaint || isLoan ? form.value.lifecycle_started_at : undefined,
      lifecycle_expected_return: isMaint || isLoan ? form.value.lifecycle_expected_return : undefined,
    });
    notifySuccess("Registro salvo no inventário com sucesso!");
    showFormDialog.value = false;
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao salvar item no inventário."));
  } finally {
    savingForm.value = false;
  }
}

function confirmDeleteRow(row: InventoryAssetRow) {
  if (!row.asset_id) return;
  $q.dialog({
    title: "Remover ativo sem agente",
    message: `Deseja remover "${row.name}"${row.patrimonio ? ` (Patrimônio: ${row.patrimonio})` : ""} do inventário?`,
    cancel: true,
    ok: { label: "Remover", color: "negative" },
  }).onOk(async () => {
    try {
      await deleteInventoryAsset(row.asset_id!);
      notifySuccess("Item removido do inventário.");
      await loadInventory();
    } catch (e: unknown) {
      notifyError(extractErrMsg(e, "Erro ao remover item."));
    }
  });
}

function openImportDialog() {
  importSiteId.value = defaultSiteId();
  importFile.value = null;
  importRawText.value = "";
  parsedImportRows.value = [];
  showImportDialog.value = true;
}

async function onImportFileSelected(file: File | null) {
  if (!file) return;
  try {
    const buffer = await file.arrayBuffer();
    let text = new TextDecoder("utf-8").decode(buffer);
    if (text.includes("\uFFFD")) {
      text = new TextDecoder("windows-1252").decode(buffer);
    }
    importRawText.value = text.replace(/^\uFEFF/, "");
    parseImportText(importRawText.value);
  } catch {
    notifyError("Falha ao ler arquivo selecionado.");
  }
}

function normalizeHeader(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function detectDelimiter(sampleLine: string): string {
  const counts = [
    { d: ";", n: (sampleLine.match(/;/g) || []).length },
    { d: "\t", n: (sampleLine.match(/\t/g) || []).length },
    { d: ",", n: (sampleLine.match(/,/g) || []).length },
  ];
  counts.sort((a, b) => b.n - a.n);
  return counts[0].n > 0 ? counts[0].d : ";";
}

function splitCsvLine(line: string, delim: string): string[] {
  const out: string[] = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === delim && !inQuotes) {
      out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur.trim());
  return out;
}

function mapCsvFieldKey(headerNorm: string): keyof InventoryImportRowInput | null {
  const aliases: { keys: string[]; field: keyof InventoryImportRowInput }[] = [
    { keys: ["patrimonio", "n patrimonio", "no patrimonio", "numero patrimonio", "plaqueta", "tombamento", "asset tag", "asset_tag", "tag"], field: "patrimonio" },
    { keys: ["nome", "name", "hostname", "host", "computador", "equipamento", "dispositivo", "device", "netbios"], field: "name" },
    { keys: ["ip", "ip address", "endereco ip", "ipv4", "ip_address"], field: "ip_address" },
    { keys: ["mac", "mac address", "endereco mac", "mac_address"], field: "mac_address" },
    { keys: ["fabricante", "manufacturer", "vendor", "marca"], field: "manufacturer" },
    { keys: ["modelo", "model", "model_name"], field: "model_name" },
    { keys: ["serial", "serial number", "n de serie", "numero de serie", "service tag", "sn"], field: "serial_number" },
    { keys: ["categoria", "classificacao", "category", "ativo passivo", "ativo_passivo"], field: "category" },
    { keys: ["tipo", "subtipo", "type", "asset_subtype"], field: "asset_subtype" },
    { keys: ["setor", "local", "localizacao", "sector", "location", "sala", "departamento", "rack"], field: "sector_location" },
    { keys: ["responsavel", "responsible", "usuario", "user"], field: "responsible" },
    { keys: ["os", "so", "sistema", "sistema operacional", "operating system"], field: "operating_system" },
    { keys: ["status", "estado", "situacao"], field: "status" },
    { keys: ["comments", "comentarios", "comentario", "observacoes", "observacao", "notes", "obs", "description", "descricao"], field: "notes" },
  ];
  for (const group of aliases) {
    if (group.keys.includes(headerNorm)) return group.field;
  }
  return null;
}

function parseImportText(text: string | number | null) {
  const cleanText = String(text || "").replace(/^\uFEFF/, "").trim();
  if (!cleanText) {
    parsedImportRows.value = [];
    return;
  }
  const lines = cleanText.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (!lines.length) {
    parsedImportRows.value = [];
    return;
  }

  const delim = detectDelimiter(lines[0]);
  detectedDelimiter.value = delim;

  const firstCells = splitCsvLine(lines[0], delim);
  const mappedHeaders = firstCells.map((h) => mapCsvFieldKey(normalizeHeader(h)));
  const hasHeaderRow = mappedHeaders.some(Boolean);

  const dataLines = hasHeaderRow ? lines.slice(1) : lines;
  const rows: (InventoryImportRowInput & { __idx: number })[] = [];

  dataLines.forEach((line, idx) => {
    const cols = splitCsvLine(line, delim);
    const row: InventoryImportRowInput & { __idx: number } = {
      __idx: idx + 1,
      name: "",
    };

    if (hasHeaderRow) {
      cols.forEach((val, colIdx) => {
        const key = mappedHeaders[colIdx];
        if (!key || !val) return;
        row[key] = val;
      });
    } else {
      // Positional fallback matching typical Advanced IP Scanner layout: Status;Name;IP;Manufacturer;MAC
      row.status = cols[0] || "ativo";
      row.name = cols[1] || cols[2] || "";
      row.ip_address = cols[2] || "";
      row.manufacturer = cols[3] || "";
      row.mac_address = cols[4] || "";
    }

    if (row.status) {
      const st = row.status.toLowerCase();
      if (st === "alive" || st === "vivo" || st === "on") row.status = "ativo";
      else if (st === "dead" || st === "morto" || st === "off") row.status = "offline";
      else if (st === "unknown" || st === "desconhecido") row.status = "desconhecido";
    }

    if (!row.name && row.ip_address) {
      row.name = row.ip_address;
    }
    if (row.name || row.ip_address || row.patrimonio) {
      rows.push(row);
    }
  });

  parsedImportRows.value = rows;
}

async function submitImport() {
  if (!importSiteId.value || !parsedImportRows.value.length) return;
  importing.value = true;
  try {
    const cleanRows: InventoryImportRowInput[] = parsedImportRows.value.map((r) => ({
      name: r.name,
      ip_address: r.ip_address,
      mac_address: r.mac_address,
      patrimonio: r.patrimonio,
      manufacturer: r.manufacturer,
      model_name: r.model_name,
      serial_number: r.serial_number,
      operating_system: r.operating_system,
      sector_location: r.sector_location,
      responsible: r.responsible,
      status: r.status,
      notes: r.notes,
      category: r.category,
      asset_subtype: r.asset_subtype,
    }));
    const res = await importInventoryAssets({
      site_id: importSiteId.value,
      default_category: importDefaultCategory.value,
      default_source: "advanced_ip_scanner",
      replace_site_imports: importReplacePrevious.value,
      skip_matched_agents: importSkipAgents.value,
      rows: cleanRows,
    });
    notifySuccess(
      `Importação em ${res.site_name}: ${res.created} criado(s), ${res.updated} atualizado(s)` +
        (res.skipped_agents ? `, ${res.skipped_agents} já monitorado(s) ignorado(s)` : "") +
        ".",
    );
    showImportDialog.value = false;
    await loadInventory();
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao importar tabela para o inventário."));
  } finally {
    importing.value = false;
  }
}

function downloadTemplateCsv() {
  const csv = [
    "Patrimonio;Classificacao;Subtipo;Nome;IP;MAC;Fabricante;Modelo;Serie;Setor;Responsavel;Status;Observacoes",
    "PAT-00101;ativo_rede;Switch Gerenciável;SW-CORE-CERES-01;192.168.10.2;AA:BB:CC:DD:EE:01;Ubiquiti;USW-24-PoE;SN123456;Sala TI - Rack 01;TI CRD;ativo;Switch principal 24 portas PoE",
    "PAT-00102;passivo_rede;Patch Panel;PP-01-CAT6-CERES;;;Furukawa;Cat6 24 Portas;SN987654;Sala TI - Rack 01 - U02;TI CRD;ativo;24 pontos identificados",
    "PAT-00103;equipamento_medico;Ultrassom;US-SALA02-CERES;192.168.10.45;AA:BB:CC:DD:EE:02;GE Healthcare;Voluson;;Sala Exame 02;Coord. Imagem;ativo;Sem agente - DICOM",
  ].join("\n");
  const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "modelo-inventario-ativos-passivos.csv";
  a.click();
  URL.revokeObjectURL(url);
}

function exportCsv() {
  const rows = [...filteredRows.value].sort((a, b) =>
    `${a.client_name} ${a.site_name} ${a.name}`.localeCompare(`${b.client_name} ${b.site_name} ${b.name}`),
  );
  const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const headers = [
    "Patrimonio",
    "Equipamento / Hostname",
    "Classificacao",
    "Subtipo",
    "Funcao Exata / Descricao",
    "Empresa / Cliente",
    "Unidade / Site",
    "Setor / Localizacao",
    "Responsavel",
    "IP Local",
    "MAC",
    "Marca / Fabricante",
    "Modelo",
    "N Serie",
    "Monitoramento / Presenca",
    "Computador Vinculado (PC / IP)",
    "Telas Conectadas / Detalhes",
    "Situacao Controle",
    "Emprestado Para / Assistencia",
    "Contato / OS",
    "Previsao Retorno",
    "Atrasado",
    "Status",
    "Origem",
  ];
  const lines = [headers.map(esc).join(";")];
  for (const r of rows) {
    const lc = r.lifecycle;
    const lcTarget = lc?.state === "emprestado" ? lc.borrower : lc?.state === "manutencao" ? lc.vendor : "";
    const lcRef = lc?.state === "emprestado" ? lc.borrower_contact : lc?.state === "manutencao" ? lc.ticket : "";
    const linkedPcCsv =
      r.category === "monitor" && (r.linked_pc?.hostname || r.matched_agent_hostname)
        ? `${r.linked_pc?.hostname || r.matched_agent_hostname}${r.linked_pc?.ip ? ` (${r.linked_pc.ip})` : ""}${r.linked_pc?.total_screens ? ` - Tela ${r.linked_pc.screen_index}/${r.linked_pc.total_screens}` : ""}`
        : "-";
    const monSummary =
      r.has_agent && r.monitors && r.monitors.length > 0
        ? `${r.monitors.length} tela(s): ${r.monitors.map((m) => m.short_label).join(" | ")}`
        : r.category === "monitor"
          ? `${r.operating_system || "-"}${r.extra_data?.physical_dims ? ` (${r.extra_data.physical_dims})` : ""}`
          : r.category === "celular_mobile" && r.mobile_presence
            ? `${r.mobile_presence.presence_label}${r.mobile_presence.battery_percent !== null ? ` (Bat: ${r.mobile_presence.battery_percent}%)` : ""}${r.mobile_presence.imei ? ` IMEI: ${r.mobile_presence.imei}` : ""}`
            : "-";
    const monStatus =
      r.category === "celular_mobile" && r.mobile_presence
        ? r.mobile_presence.presence_label
        : r.has_agent
          ? "Com Agente Tactical"
          : r.matched_agent_id
            ? `Vinculado (${r.matched_agent_hostname})`
            : "Sem Agente";
    lines.push(
      [
        r.patrimonio || "-",
        r.name,
        shortCategoryLabel(r.category),
        r.asset_subtype || "-",
        extractRowFunction(r) || "-",
        r.client_name,
        r.site_name,
        r.sector_location || "-",
        r.responsible || r.logged_in_username || "-",
        r.ip_address || "-",
        r.mac_address || "-",
        r.manufacturer || "-",
        r.model_name || "-",
        r.serial_number && r.serial_number !== r.mac_address ? r.serial_number : "-",
        monStatus,
        linkedPcCsv,
        monSummary,
        lc?.state_label || "Em Operacao",
        lcTarget || "-",
        lcRef || "-",
        lc?.expected_return_br || "-",
        lc?.is_overdue ? `SIM (+${lc.days_overdue}d)` : "Nao",
        r.status || "ativo",
        sourceLabel(r.source),
      ]
        .map(esc)
        .join(";"),
    );
  }
  const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `inventario-${activeFileSlug.value}-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
  notifySuccess(`Excel (.CSV) exportado com ${rows.length} ativo(s) — ${activeScopeBadge.value}!`);
}

function printReport() {
  const rows = [...filteredRows.value].sort((a, b) =>
    `${a.client_name} ${a.site_name} ${a.category} ${a.name}`.localeCompare(
      `${b.client_name} ${b.site_name} ${b.category} ${b.name}`,
    ),
  );
  const w = window.open("", "_blank");
  if (!w) {
    notifyError("Desbloqueie pop-ups para gerar a versão de impressão/PDF.");
    return;
  }
  const escHtml = (s: unknown) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const exportedWithAgent = rows.filter((r) => r.has_agent).length;
  const exportedMonitors = rows.filter((r) => r.category === "monitor").length;
  const exportedMobiles = rows.filter((r) => r.category === "celular_mobile").length;
  const exportedMaint = rows.filter((r) => r.lifecycle?.state === "manutencao").length;
  const exportedLoaned = rows.filter((r) => r.lifecycle?.state === "emprestado").length;
  const exportedMed = rows.filter((r) => r.category === "equipamento_medico").length;
  const exportedNetAct = rows.filter((r) => r.category === "ativo_rede").length;
  const exportedWithPat = rows.filter((r) => Boolean((r.patrimonio || "").trim())).length;

  const catFilterLabel =
    categoryFilterOptions.find((o) => o.value === filterCategory.value)?.label || "Todas as Classificações";
  const modeFilterLabel =
    modeFilterOptions.find((o) => o.value === filterMode.value)?.label || "Todos os Itens";

  const rowsHtml = rows
    .map((r) => {
      const lc = r.lifecycle;
      const lcHtml =
        lc?.state === "emprestado"
          ? `<span style="background:#7c3aed;color:#fff;padding:1px 4px;border-radius:3px;font-size:8.5px;font-weight:700">EMPRESTADO</span> <b>${escHtml(lc.borrower || "-")}</b>${lc.expected_return_br ? `<br><small>Prev: ${escHtml(lc.expected_return_br)}</small>` : ""}${lc.is_overdue ? ' <span style="background:#dc2626;color:#fff;padding:1px 4px;border-radius:3px;font-size:8px;font-weight:700">ATRASADO</span>' : ""}`
          : lc?.state === "manutencao"
            ? `<span style="background:#ea580c;color:#fff;padding:1px 4px;border-radius:3px;font-size:8.5px;font-weight:700">MANUTENÇÃO</span> <b>${escHtml(lc.vendor || "Assistência")}</b>${lc.ticket ? ` (OS ${escHtml(lc.ticket)})` : ""}${lc.expected_return_br ? `<br><small>Prev: ${escHtml(lc.expected_return_br)}</small>` : ""}${lc.is_overdue ? ' <span style="background:#dc2626;color:#fff;padding:1px 4px;border-radius:3px;font-size:8px;font-weight:700">ATRASADO</span>' : ""}`
            : "";
      const extraNote =
        r.has_agent && r.monitors && r.monitors.length > 0
          ? `${r.monitors.length} tela(s): ${r.monitors.map((m) => m.short_label).join(", ")}`
          : r.category === "celular_mobile" && r.mobile_presence
            ? `${r.mobile_presence.presence_label}${r.mobile_presence.battery_percent !== null ? ` • Bat ${r.mobile_presence.battery_percent}%` : ""}`
            : r.category === "monitor" && r.matched_agent_hostname
              ? `PC: ${r.matched_agent_hostname} • ${r.operating_system || ""}`
              : extractRowFunction(r) || "-";
      const combinedDetails = [lcHtml, escHtml(extraNote)].filter(Boolean).join("<br>");
      return `<tr>
        <td style="white-space:nowrap">${escHtml(r.patrimonio || "-")}</td>
        <td><b>${escHtml(r.name)}</b><br><small style="color:#555">${escHtml(r.asset_subtype || "-")}</small></td>
        <td style="white-space:nowrap">${escHtml(shortCategoryLabel(r.category))}</td>
        <td><b>${escHtml(r.client_name)}</b><br><small>${escHtml(r.site_name)}</small></td>
        <td>${escHtml(r.sector_location || "-")}${r.responsible ? `<br><small style="color:#555">Resp: ${escHtml(r.responsible)}</small>` : ""}</td>
        <td style="white-space:nowrap">${r.category === "monitor" && (r.linked_pc?.hostname || r.matched_agent_hostname) ? `<b>PC: ${escHtml(r.linked_pc?.hostname || r.matched_agent_hostname)}</b><br><small style="color:#555">${escHtml(r.linked_pc?.ip || "-")}${r.linked_pc?.total_screens ? ` • Tela ${r.linked_pc.screen_index}/${r.linked_pc.total_screens}` : ""}</small>` : `${escHtml(r.ip_address || "-")}<br><small style="color:#555">${escHtml(r.mac_address || "")}</small>`}</td>
        <td>${escHtml(formatHardwareLabel(r.manufacturer, r.model_name))}${r.serial_number && r.serial_number !== r.mac_address ? `<br><small style="color:#555">S/N: ${escHtml(r.serial_number)}</small>` : ""}</td>
        <td>${combinedDetails}</td>
        <td style="white-space:nowrap">${escHtml(r.has_agent ? "Com Agente" : sourceLabel(r.source))}</td>
      </tr>`;
    })
    .join("");

  w.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Inventário ${escHtml(activeScopeBadge.value)} - Suporte CRD</title>
    <style>
      @page { size: landscape; margin: 10mm; }
      body { font-family: "Segoe UI", Arial, sans-serif; margin: 16px; color: #090C0B; }
      .header { display: flex; justify-content: space-between; align-items: flex-start; background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff; padding: 12px 16px; border-radius: 8px; border-bottom: 4px solid #659B5E; margin-bottom: 12px; }
      h1 { font-size: 16px; margin: 0 0 4px 0; color: #fff; }
      .meta { font-size: 10.5px; color: #99DDC8; line-height: 1.5; }
      .scope-pill { display: inline-block; background: #659B5E; color: #fff; font-weight: bold; font-size: 11px; padding: 4px 10px; border-radius: 5px; }
      .kpis { display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; margin-bottom: 10px; }
      .kpi { border: 1px solid #cbd5e1; border-radius: 5px; padding: 6px 4px; text-align: center; background: #f8fafc; }
      .kpi-lbl { font-size: 8.5px; color: #475569; text-transform: uppercase; font-weight: 700; }
      .kpi-val { font-size: 14px; font-weight: 800; color: #1E332F; margin-top: 2px; }
      table { width: 100%; border-collapse: collapse; font-size: 9.5px; }
      thead { display: table-header-group; }
      tr { page-break-inside: avoid; }
      th, td { border: 1px solid #cbd5e1; padding: 4px 6px; text-align: left; vertical-align: top; }
      th { background: #283F3B; color: #fff; font-weight: 600; }
      tr:nth-child(even) { background: #f8fafc; }
      @media print { body { margin: 0; } }
    </style></head><body>
    <div class="header">
      <div>
        <h1>Suporte CRD — Relatório Consolidado de Inventário, Manutenção &amp; Empréstimos</h1>
        <div class="meta">
          <strong>Escopo / Unidade:</strong> ${escHtml(activeScopeBadge.value)} &bull;
          <strong>Classificação:</strong> ${escHtml(catFilterLabel)} &bull;
          <strong>Filtro:</strong> ${escHtml(modeFilterLabel)}<br>
          <strong>Gerado em:</strong> ${escHtml(new Date().toLocaleString("pt-BR"))} &bull;
          <strong>Total exato neste relatório:</strong> ${rows.length} equipamento(s) único(s)
        </div>
      </div>
      <div class="scope-pill">${escHtml(activeScopeBadge.value)} (${rows.length})</div>
    </div>
    <div class="kpis">
      <div class="kpi"><div class="kpi-lbl">Total Listado</div><div class="kpi-val">${rows.length}</div></div>
      <div class="kpi"><div class="kpi-lbl">Com Agente</div><div class="kpi-val">${exportedWithAgent}</div></div>
      <div class="kpi"><div class="kpi-lbl">Monitores</div><div class="kpi-val">${exportedMonitors}</div></div>
      <div class="kpi"><div class="kpi-lbl">Celulares</div><div class="kpi-val">${exportedMobiles}</div></div>
      <div class="kpi"><div class="kpi-lbl">Manutenção</div><div class="kpi-val" style="color:#ea580c">${exportedMaint}</div></div>
      <div class="kpi"><div class="kpi-lbl">Emprestados</div><div class="kpi-val" style="color:#7c3aed">${exportedLoaned}</div></div>
      <div class="kpi"><div class="kpi-lbl">Equip. Médicos</div><div class="kpi-val">${exportedMed}</div></div>
      <div class="kpi"><div class="kpi-lbl">Ativos Rede</div><div class="kpi-val">${exportedNetAct}</div></div>
    </div>
    <div style="margin-bottom: 8px; font-size: 11px; color: #334155;">
      <strong>Patrimônio preenchido:</strong> ${exportedWithPat} de ${rows.length} (${rows.length - exportedWithPat} pendente(s) de tombamento)
    </div>
    <table><thead><tr>
      <th>Patrimônio</th><th>Equipamento / Subtipo</th><th>Classificação</th><th>Empresa / Unidade</th><th>Setor / Responsável</th><th>IP / MAC</th><th>Marca / Modelo</th><th>Controle / Telas / Detalhes</th><th>Origem</th>
    </tr></thead><tbody>${rowsHtml}</tbody></table>
    <script>window.onload = () => window.print();<\/script>
  </body></html>`);
  w.document.close();
}

async function loadInventory() {
  loading.value = true;
  try {
    const res = await fetchInventoryAssets();
    items.value = res.items || [];
    sites.value = res.sites || [];
    summary.value = res.summary || summary.value;
    if (props.initialSiteId) {
      const targetSite = sites.value.find((s) => s.id === props.initialSiteId);
      if (targetSite) {
        filterClient.value = targetSite.client_name;
        filterSite.value = targetSite.name;
      }
    }
  } catch (e: unknown) {
    notifyError(extractErrMsg(e, "Erro ao carregar inventário geral."));
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadInventory();
});
</script>

<style lang="sass">
.inventory-modal-card
  display: flex
  flex-direction: column

.inventory-sticky-table
  display: flex
  flex-direction: column
  height: 100%

  .q-table__middle
    flex: 1 1 auto
    min-height: 0
    overflow-y: auto !important
    overflow-x: auto !important
    overscroll-behavior: contain

  .q-table__bottom
    flex: 0 0 auto

  thead tr th
    position: sticky
    top: 0
    z-index: 2

.inv-name-link:hover
  text-decoration: underline
  color: #99DDC8
</style>
