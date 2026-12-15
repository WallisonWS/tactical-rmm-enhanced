<template>
  <q-page class="column no-wrap overflow-hidden" style="height: calc(100vh - 44px)">
    <FileBar style="flex: 0 0 auto" />
    <ExecutiveKPIBar v-if="showKpiBar" style="flex: 0 0 auto" />
    <q-splitter
      v-model="clientTreeSplitter"
      :limits="[0, 40]"
      class="col full-width"
      style="min-height: 0"
    >
      <template v-slot:before>
        <div
          v-if="!treeReady"
          class="q-pa-sm q-gutter-sm text-center"
          style="height: 30vh"
        >
          <q-spinner size="40px" color="primary" />
        </div>
        <div
          v-else
          class="q-pa-sm q-gutter-sm trmm-scroll-pane"
          style="height: 100%; overflow-y: auto; overscroll-behavior: contain"
        >
          <q-list dense class="rounded-borders">
            <q-item
              clickable
              v-ripple
              :active="allClientsActive"
              @click="clearTreeSelected"
            >
              <q-item-section avatar>
                <q-icon name="fas fa-home" />
              </q-item-section>
              <q-item-section>{{ t("nav.allClients") }}</q-item-section>
              <q-menu context-menu>
                <q-list dense style="min-width: 210px">
                  <q-item clickable v-close-popup @click="setDefaultStartupTree('ALL', t('nav.allClients'))">
                    <q-item-section side>
                      <q-icon name="push_pin" color="primary" />
                    </q-item-section>
                    <q-item-section>Definir como tela inicial</q-item-section>
                  </q-item>
                </q-list>
              </q-menu>
            </q-item>
            <q-tree
              ref="tree"
              :nodes="clientsTree"
              node-key="raw"
              no-nodes-label="No Clients"
              selected-color="primary"
              v-model:selected="selectedTree"
              @update:selected="$store.dispatch('refreshDashboard')"
            >
              <template v-slot:default-header="props">
                <div class="row items-center no-wrap full-width">
                  <q-icon
                    :name="props.node.icon"
                    :color="props.node.color"
                    size="16px"
                    class="q-mr-xs"
                  />
                  <div class="ellipsis text-weight-medium">
                    {{ props.node.label }}
                    <q-tooltip :delay="600">
                      ID: {{ props.node.id }}<br />
                      Equipamentos:
                      {{
                        props.node.children
                          ? props.node.client.agent_count
                          : props.node.site.agent_count
                      }}
                    </q-tooltip>
                  </div>
                  <q-space />
                  <q-badge
                    rounded
                    :color="$q.dark.isActive ? 'blue-grey-9' : 'blue-grey-2'"
                    :text-color="$q.dark.isActive ? 'grey-3' : 'blue-grey-9'"
                    class="q-ml-xs text-weight-bold"
                    style="font-size: 10px; padding: 2px 6px"
                  >
                    {{
                      props.node.children
                        ? props.node.client.agent_count
                        : props.node.site.agent_count
                    }}
                  </q-badge>

                  <q-menu context-menu>
                    <q-list dense style="min-width: 200px">
                      <q-item
                        clickable
                        v-close-popup
                        @click="setDefaultStartupTree(props.node.raw, props.node.label)"
                      >
                        <q-item-section side>
                          <q-icon name="push_pin" color="primary" />
                        </q-item-section>
                        <q-item-section>Definir como tela inicial</q-item-section>
                      </q-item>
                      <q-separator />
                      <q-item
                        clickable
                        v-close-popup
                        @click="showEditModal(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="edit" />
                        </q-item-section>
                        <q-item-section>Edit</q-item-section>
                      </q-item>
                      <q-item
                        clickable
                        v-close-popup
                        @click="showDeleteModal(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="delete" />
                        </q-item-section>
                        <q-item-section>Delete</q-item-section>
                      </q-item>

                      <q-separator></q-separator>

                      <q-item
                        v-if="props.node.children"
                        clickable
                        v-close-popup
                        @click="showAddSiteModal(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="add" />
                        </q-item-section>
                        <q-item-section>Add Site</q-item-section>
                      </q-item>

                      <q-item
                        clickable
                        v-close-popup
                        @click="showToggleMaintenance(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="construction" />
                        </q-item-section>
                        <q-item-section>{{
                          props.node.color === "green"
                            ? "Disable Maintenance Mode"
                            : "Enable Maintenance Mode"
                        }}</q-item-section>
                      </q-item>

                      <q-item
                        v-if="props.node.children === undefined"
                        clickable
                        v-close-popup
                        @click="showInstallAgent(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="cloud_download" />
                        </q-item-section>
                        <q-item-section>Install Agent</q-item-section>
                      </q-item>

                      <q-item
                        clickable
                        v-close-popup
                        @click="showPolicyAdd(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="policy" />
                        </q-item-section>
                        <q-item-section
                          >Assign Automation Policy</q-item-section
                        >
                      </q-item>

                      <q-item
                        clickable
                        v-close-popup
                        @click="showAlertTemplateAdd(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="error" />
                        </q-item-section>
                        <q-item-section>Assign Alert Template</q-item-section>
                      </q-item>

                      <q-item clickable v-ripple @click="getURLActions">
                        <q-item-section side>
                          <q-icon name="open_in_new" />
                        </q-item-section>
                        <q-item-section>Run URL Action</q-item-section>
                        <q-item-section side>
                          <q-icon name="keyboard_arrow_right" />
                        </q-item-section>
                        <q-menu auto-close anchor="top end" self="top start">
                          <q-list>
                            <q-item
                              v-for="action in urlActions"
                              :key="action.id"
                              dense
                              clickable
                              v-close-popup
                              @click="
                                runURLAction(
                                  props.node.id,
                                  action.id,
                                  props.node.children ? 'client' : 'site',
                                )
                              "
                            >
                              {{ action.name }}
                            </q-item>
                          </q-list>
                        </q-menu>
                      </q-item>

                      <!-- Bulk Run Checks -->
                      <q-item
                        clickable
                        v-close-popup
                        @click="runChecks(props.node)"
                      >
                        <q-item-section side>
                          <q-icon name="fas fa-check-double" />
                        </q-item-section>
                        <q-item-section>Run Checks</q-item-section>
                      </q-item>

                      <q-item
                        clickable
                        v-if="
                          (props.node.children &&
                            $integrations?.clientMenuIntegrations?.length >
                              0) ||
                          (!props.node.children &&
                            $integrations?.siteMenuIntegrations.length > 0)
                        "
                      >
                        <q-item-section side>
                          <q-icon name="analytics" />
                        </q-item-section>
                        <q-item-section>Reporting</q-item-section>
                        <q-item-section side>
                          <q-icon name="keyboard_arrow_right" />
                        </q-item-section>
                        <integrations-context-menu
                          :type="props.node.children ? 'client' : 'site'"
                          :id="props.node.id"
                        />
                      </q-item>

                      <q-separator></q-separator>

                      <q-item clickable v-close-popup>
                        <q-item-section>Close</q-item-section>
                      </q-item>
                    </q-list>
                  </q-menu>
                </div>
              </template>
            </q-tree>
          </q-list>
        </div>
      </template>

      <template v-slot:after>
        <q-splitter
          v-model="innerModel"
          reverse
          unit="px"
          horizontal
          class="fit"
          @update:model-value="$store.commit('SET_SPLITTER', innerModel)"
          after-class="column no-wrap overflow-hidden"
          before-class="column no-wrap overflow-hidden"
          emit-immediately
        >
          <template v-slot:before>
            <div class="trmm-dash-toolbar column no-wrap" style="flex: 0 0 auto">
              <!-- Row 1: Navigation Tabs + Search + Filter + View/Columns -->
              <div class="row items-center justify-between wrap q-px-xs q-pt-xs q-pb-xs" style="gap: 6px">
                <div class="row items-center no-wrap" style="gap: 4px; min-width: 0">
                  <!-- Sidebar Toggle Button -->
                  <q-btn
                    dense
                    flat
                    round
                    size="sm"
                    :icon="clientTreeSplitter > 2 ? 'menu_open' : 'menu'"
                    color="primary"
                    @click="toggleClientSidebar"
                  >
                    <q-tooltip>{{ t("dash.toggleSidebar") }}</q-tooltip>
                  </q-btn>

                  <q-tabs
                    v-model="tab"
                    dense
                    no-caps
                    inline-label
                    class="text-grey trmm-compact-tabs"
                    active-color="primary"
                    indicator-color="primary"
                    align="left"
                    narrow-indicator
                  >
                    <q-tab
                      name="server"
                      icon="fas fa-server"
                      :label="`${t('nav.servers')} (${serverTabCount})`"
                    />
                    <q-tab
                      name="workstation"
                      icon="computer"
                      :label="`${t('nav.workstations')} (${workstationTabCount})`"
                    />
                    <q-tab
                      name="mixed"
                      :label="`${t('dash.mixed')} (${agents.length})`"
                    />
                  </q-tabs>
                </div>

                <!-- Right Controls: Search + Advanced Filters + Visualização/Colunas -->
                <div class="row items-center no-wrap" style="gap: 6px; margin-left: auto; max-width: 100%">
                  <q-input
                    v-model="search"
                    class="trmm-search-input"
                    placeholder="Pesquisar PC, usuário, IP..."
                    dense
                    outlined
                    clearable
                    @clear="search = ''"
                  >
                    <template v-slot:prepend>
                      <q-icon name="search" color="primary" size="18px" />
                    </template>
                  </q-input>

                  <!-- Advanced Filters Popover -->
                  <q-btn
                    round
                    dense
                    flat
                    icon="tune"
                    :color="isFilteringTable ? 'positive' : 'grey-4'"
                    class="trmm-filter-trigger"
                    :class="{ 'trmm-filter-trigger--active': isFilteringTable }"
                  >
                    <q-badge v-if="activeFilterCount > 0" color="positive" floating rounded>
                      {{ activeFilterCount }}
                    </q-badge>
                    <q-tooltip>Filtros Avançados ({{ activeFilterCount }} ativos)</q-tooltip>
                    <q-menu
                      anchor="bottom end"
                      self="top end"
                      :offset="[0, 8]"
                      class="trmm-popover-menu"
                    >
                      <div class="trmm-filter-panel column no-wrap">
                        <!-- Sticky Filter Header -->
                        <div
                          class="trmm-filter-header row items-center justify-between no-wrap q-px-md q-py-sm"
                          :class="$q.dark.isActive ? 'trmm-filter-header--dark' : 'trmm-filter-header--light'"
                        >
                          <div class="row items-center no-wrap" style="gap: 8px">
                            <div class="trmm-filter-hdr-icon">
                              <q-icon name="tune" size="16px" />
                            </div>
                            <span class="text-subtitle2 text-weight-bold">Filtros Avançados</span>
                            <q-badge
                              v-if="activeFilterCount > 0"
                              rounded
                              color="positive"
                              text-color="white"
                              class="text-weight-bold"
                              style="font-size: 10.5px; padding: 2px 7px"
                            >
                              {{ activeFilterCount }} {{ activeFilterCount === 1 ? "ativo" : "ativos" }}
                            </q-badge>
                          </div>
                          <q-btn dense flat round size="xs" icon="close" color="grey-5" v-close-popup />
                        </div>

                        <!-- Single-Layer Scrollable Filter Sections -->
                        <div class="trmm-filter-body trmm-menu-scroll q-pa-sm q-gutter-y-sm">
                          <!-- Group 1: Health & Maintenance -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="health_and_safety" size="15px" color="teal-4" class="q-mr-xs" />
                              <span>Saúde &amp; Manutenção</span>
                            </div>

                            <q-list dense>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="red-5" v-model="filterChecksFailing" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="error_outline" size="16px" color="red-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.checksFailing") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="primary" v-model="filterPatchesPending" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="system_update_alt" size="16px" color="blue-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.patchesPending") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="amber-6" v-model="filterActionsPending" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="pending_actions" size="16px" color="amber-5" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.actionsPending") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="orange-6" v-model="filterRebootNeeded" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="restart_alt" size="16px" color="orange-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.rebootNeeded") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="positive" v-model="filterMaintenance" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="engineering" size="16px" color="green-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Em Modo de Manutenção</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" color="deep-orange-6" v-model="filterMeshDisabled" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="account_balance" size="16px" color="deep-orange-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Mesh Desativado (Modo Banco)</q-item-label>
                                </q-item-section>
                              </q-item>
                            </q-list>
                          </div>

                          <!-- Group 2: Availability -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="sensors" size="15px" color="green-4" class="q-mr-xs" />
                              <span>{{ t("kpi.availability") }}</span>
                            </div>

                            <q-list dense>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" val="all" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="grid_view" size="15px" color="blue-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.showAllAgents") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" color="positive" val="online" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <span class="trmm-status-dot trmm-status-dot--online" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.showOnlineOnly") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" color="orange-6" val="disconnected" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="wifi_off" size="15px" color="orange-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Desconectados (Offline + Vencidos)</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" color="amber-6" val="offline" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="cloud_off" size="15px" color="amber-5" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.showOfflineOnly") }}</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" color="red-5" val="overdue" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="schedule" size="15px" color="red-4" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Apenas Vencidos / Overdue</q-item-label>
                                </q-item-section>
                              </q-item>

                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-radio dense size="sm" color="grey-5" val="offline_30days" v-model="filterAvailability" @update:model-value="applyFilter" />
                                </q-item-section>
                                <q-item-section side class="q-pr-xs">
                                  <q-icon name="history_toggle_off" size="15px" color="grey-5" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">{{ t("dash.showOffline30Days") }}</q-item-label>
                                </q-item-section>
                              </q-item>
                            </q-list>
                          </div>

                          <!-- Group 3: Operating System (Compact 2x2 Segmented Grid) -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="devices" size="15px" color="indigo-4" class="q-mr-xs" />
                              <span>Sistema Operacional</span>
                            </div>

                            <div class="trmm-filter-seg-grid q-pa-xs">
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterPlatform === 'all' }"
                                icon="apps"
                                label="Todos"
                                @click="filterPlatform = 'all'; applyFilter()"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterPlatform === 'windows' }"
                                icon="mdi-microsoft-windows"
                                label="Windows"
                                @click="filterPlatform = 'windows'; applyFilter()"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterPlatform === 'linux' }"
                                icon="mdi-linux"
                                label="Linux"
                                @click="filterPlatform = 'linux'; applyFilter()"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterPlatform === 'darwin' }"
                                icon="mdi-apple"
                                label="macOS"
                                @click="filterPlatform = 'darwin'; applyFilter()"
                              />
                            </div>
                          </div>

                          <!-- Group 4: Active Directory (Compact 3-way Segmented Row) -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="hub" size="15px" color="purple-4" class="q-mr-xs" />
                              <span>Active Directory (AD)</span>
                            </div>

                            <div class="trmm-filter-seg-row q-pa-xs">
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterAdStatus === 'all' }"
                                icon="apps"
                                label="Todos"
                                @click="filterAdStatus = 'all'; applyFilter()"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': filterAdStatus === 'inad' }"
                                icon="verified_user"
                                label="No AD"
                                @click="filterAdStatus = 'inad'; applyFilter()"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active-amber': filterAdStatus === 'outsidead' }"
                                icon="domain_disabled"
                                label="Fora do AD"
                                @click="filterAdStatus = 'outsidead'; applyFilter()"
                              />
                            </div>
                          </div>
                        </div>

                        <!-- Sticky Filter Footer -->
                        <div
                          class="trmm-filter-footer row no-wrap q-px-md q-py-xs justify-between items-center"
                          :class="$q.dark.isActive ? 'trmm-filter-header--dark' : 'trmm-filter-header--light'"
                        >
                          <q-btn
                            flat
                            no-caps
                            dense
                            size="sm"
                            icon="filter_alt_off"
                            color="grey-5"
                            :disable="activeFilterCount === 0"
                            :label="t('dash.clear')"
                            @click="clearFilter"
                          />
                          <q-btn
                            v-close-popup
                            unelevated
                            no-caps
                            dense
                            size="sm"
                            icon="check"
                            color="primary"
                            label="Aplicar"
                            class="q-px-md"
                            style="border-radius: 7px"
                          />
                        </div>
                      </div>
                    </q-menu>
                  </q-btn>

                  <!-- View Density & Column Chooser Popover (Eliminates browser zoom!) -->
                  <q-btn
                    round
                    dense
                    flat
                    icon="view_column"
                    color="grey-4"
                    class="trmm-filter-trigger"
                  >
                    <q-tooltip>Visualização, Densidade e Colunas (sem precisar dar zoom)</q-tooltip>
                    <q-menu
                      anchor="bottom end"
                      self="top end"
                      :offset="[0, 8]"
                      class="trmm-popover-menu"
                    >
                      <div class="trmm-filter-panel column no-wrap" style="width: 310px">
                        <div
                          class="trmm-filter-header row items-center justify-between no-wrap q-px-md q-py-sm"
                          :class="$q.dark.isActive ? 'trmm-filter-header--dark' : 'trmm-filter-header--light'"
                        >
                          <div class="row items-center no-wrap" style="gap: 8px">
                            <div class="trmm-filter-hdr-icon">
                              <q-icon name="view_column" size="16px" />
                            </div>
                            <span class="text-subtitle2 text-weight-bold">Visualização da Tabela</span>
                          </div>
                          <q-btn dense flat round size="xs" icon="close" color="grey-5" v-close-popup />
                        </div>

                        <div class="trmm-filter-body trmm-menu-scroll q-pa-sm q-gutter-y-sm">
                          <!-- Density / Font Scale -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="format_size" size="15px" color="light-blue-4" class="q-mr-xs" />
                              <span>Tamanho / Conforto Visual (100% Zoom)</span>
                            </div>
                            <div class="trmm-filter-seg-row q-px-xs q-pb-xs">
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': tableDensity === 'compact' }"
                                label="Compacto"
                                @click="setTableDensity('compact')"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': tableDensity === 'normal' }"
                                label="Padrão"
                                @click="setTableDensity('normal')"
                              />
                              <q-btn
                                dense
                                no-caps
                                unelevated
                                class="trmm-filter-seg-btn"
                                :class="{ 'trmm-filter-seg-btn--active': tableDensity === 'comfortable' }"
                                label="Grande"
                                @click="setTableDensity('comfortable')"
                              />
                            </div>
                          </div>

                          <!-- Optional Columns -->
                          <div
                            class="trmm-filter-group q-pa-xs"
                            :class="$q.dark.isActive ? 'trmm-filter-group--dark' : 'trmm-filter-group--light'"
                          >
                            <div class="trmm-filter-group-title row items-center q-px-xs q-pt-xs q-pb-xs">
                              <q-icon name="table_chart" size="15px" color="teal-4" class="q-mr-xs" />
                              <span>Colunas Opcionais</span>
                            </div>
                            <q-list dense>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.description" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Descrição / Setor AD</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.boot_time" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Tempo Ligado / Boot</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.patchespending" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Patches Pendentes</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.needs_reboot" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Ícone de Reinício</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.alwaysClientSite" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Sempre mostrar Cliente / Unidade</q-item-label>
                                  <q-item-label caption>Por padrão exibe só em "Todos os Clientes"</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.mon_type" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Ícone Tipo (Servidor / PC)</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.pendingactions" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Ações Pendentes</q-item-label>
                                </q-item-section>
                              </q-item>
                              <q-item tag="label" clickable v-ripple class="trmm-filter-row">
                                <q-item-section side class="q-pr-xs">
                                  <q-checkbox dense size="sm" v-model="colPrefs.alerts" @update:model-value="saveColPrefs" />
                                </q-item-section>
                                <q-item-section>
                                  <q-item-label class="text-body2">Checkboxes de Alerta (SMS/E-mail/Painel)</q-item-label>
                                </q-item-section>
                              </q-item>
                            </q-list>
                          </div>
                        </div>

                        <div class="trmm-filter-footer row items-center justify-between q-px-sm q-py-xs">
                          <q-btn
                            dense
                            flat
                            no-caps
                            size="sm"
                            icon="restart_alt"
                            color="grey-5"
                            label="Restaurar padrão"
                            @click="resetViewPrefs"
                          />
                          <q-btn
                            dense
                            unelevated
                            no-caps
                            size="sm"
                            color="primary"
                            label="Fechar"
                            class="q-px-md"
                            style="border-radius: 7px"
                            v-close-popup
                          />
                        </div>
                      </div>
                    </q-menu>
                  </q-btn>
                </div>
              </div>

              <!-- Row 2: Compact Status Filter Pills (left) + Enterprise Action Buttons (right) -->
              <div class="row items-center justify-between wrap q-px-xs q-pb-xs" style="gap: 6px">
                <div class="row items-center wrap trmm-toolbar-group">
                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-primary': !hasAnyTokenFilter }"
                    @click="clearFilter"
                  >
                    <q-icon name="grid_view" size="14px" class="q-mr-xs" :color="!hasAnyTokenFilter ? 'white' : 'primary'" />
                    <span>{{ t("dash.quickAll") }}</span>
                    <span class="trmm-pill-count">{{ filteredAgents.length }}</span>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-positive': hasToken('is:online') }"
                    @click="setQuickFilter('is:online')"
                  >
                    <span class="trmm-status-dot trmm-status-dot--online q-mr-xs" />
                    <span>{{ t("dash.quickOnline") }}</span>
                    <span class="trmm-pill-count">{{ onlineCount }}</span>
                    <q-tooltip>Máquinas conectadas e respondendo em tempo real</q-tooltip>
                  </q-btn>

                  <q-btn
                    v-if="offlineOnlyCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-warning': hasToken('is:offline') }"
                    @click="setQuickFilter('is:offline')"
                  >
                    <q-icon name="cloud_off" size="14px" class="q-mr-xs" :color="hasToken('is:offline') ? 'black' : 'amber-5'" />
                    <span>{{ t("dash.quickOffline") }}</span>
                    <span class="trmm-pill-count">{{ offlineOnlyCount }}</span>
                  </q-btn>

                  <q-btn
                    v-if="overdueOnlyCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-negative': hasToken('is:overdue') }"
                    @click="setQuickFilter('is:overdue')"
                  >
                    <q-icon name="schedule" size="14px" class="q-mr-xs" :color="hasToken('is:overdue') ? 'white' : 'deep-orange-4'" />
                    <span>{{ t("dash.overdue") }}</span>
                    <span class="trmm-pill-count">{{ overdueOnlyCount }}</span>
                    <q-tooltip>Máquinas que passaram do tempo de check-in (Overdue)</q-tooltip>
                  </q-btn>

                  <q-btn
                    v-if="offlineOrOverdueCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-negative': hasToken('is:disconnected') }"
                    @click="setQuickFilter('is:disconnected')"
                  >
                    <q-icon name="wifi_off" size="14px" class="q-mr-xs" :color="hasToken('is:disconnected') ? 'white' : 'orange-4'" />
                    <span>Desconectados</span>
                    <span class="trmm-pill-count">{{ offlineOrOverdueCount }}</span>
                    <q-tooltip>Mostra todos Offline ({{ offlineOnlyCount }}) + Vencidos ({{ overdueOnlyCount }}) juntos</q-tooltip>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-amber': hasToken('is:meshdisabled') }"
                    @click="setQuickFilter('is:meshdisabled')"
                  >
                    <q-icon
                      name="account_balance"
                      size="14px"
                      class="q-mr-xs"
                      :color="hasToken('is:meshdisabled') ? 'white' : meshDisabledCount > 0 ? 'deep-orange-4' : 'grey-5'"
                    />
                    <span>Mesh Desativado</span>
                    <span class="trmm-pill-count">{{ meshDisabledCount }}</span>
                    <q-tooltip max-width="320px">
                      <b>Categoria: Mesh Desativado (Modo Banco)</b><br />
                      Permanente: <b>{{ meshPermanentCount }}</b> &bull; Temporário: <b>{{ meshTempCount }}</b><br />
                      Clique para filtrar e ver/editar a nota da equipe de TI.
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    v-if="failingChecksCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-negative': hasToken('is:checksfailing') }"
                    @click="setQuickFilter('is:checksfailing')"
                  >
                    <q-icon name="error_outline" size="14px" class="q-mr-xs" :color="hasToken('is:checksfailing') ? 'white' : 'red-4'" />
                    <span>{{ t("dash.quickFailing") }}</span>
                    <span class="trmm-pill-count">{{ failingChecksCount }}</span>
                  </q-btn>

                  <q-btn
                    v-if="rebootNeededCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-warning': hasToken('is:rebootneeded') }"
                    @click="setQuickFilter('is:rebootneeded')"
                  >
                    <q-icon name="restart_alt" size="14px" class="q-mr-xs" :color="hasToken('is:rebootneeded') ? 'black' : 'orange-4'" />
                    <span>{{ t("dash.quickReboot") }}</span>
                    <span class="trmm-pill-count">{{ rebootNeededCount }}</span>
                  </q-btn>

                  <q-btn
                    v-if="outsideAdCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-amber': hasToken('is:outsidead') }"
                    @click="setQuickFilter('is:outsidead')"
                  >
                    <q-icon name="domain_disabled" size="14px" class="q-mr-xs" :color="hasToken('is:outsidead') ? 'white' : 'amber-5'" />
                    <span>Fora do AD</span>
                    <span class="trmm-pill-count">{{ outsideAdCount }}</span>
                  </q-btn>

                  <q-btn
                    v-if="linuxCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-primary': hasToken('is:linux') }"
                    @click="setQuickFilter('is:linux')"
                  >
                    <q-icon name="terminal" size="14px" class="q-mr-xs" :color="hasToken('is:linux') ? 'white' : 'light-blue-4'" />
                    <span>Linux</span>
                    <span class="trmm-pill-count">{{ linuxCount }}</span>
                  </q-btn>

                  <q-btn
                    v-if="darwinCount > 0"
                    dense
                    no-caps
                    unelevated
                    class="trmm-filter-pill"
                    :class="{ 'trmm-filter-pill--active-primary': hasToken('is:darwin') }"
                    @click="setQuickFilter('is:darwin')"
                  >
                    <q-icon name="laptop_mac" size="14px" class="q-mr-xs" :color="hasToken('is:darwin') ? 'white' : 'blue-grey-3'" />
                    <span>macOS</span>
                    <span class="trmm-pill-count">{{ darwinCount }}</span>
                  </q-btn>
                </div>

                <!-- Enterprise Action Buttons -->
                <div class="row items-center wrap trmm-toolbar-group" style="margin-left: auto">
                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-action-btn trmm-action-btn--sync"
                    @click="runFullFleetSync"
                  >
                    <q-icon name="autorenew" size="15px" class="q-mr-xs" />
                    <span>Sincronizar</span>
                    <q-tooltip>
                      Verifica todos os agentes offline/vencidos via NATS em tempo real, remove duplicatas e atualiza todos os contadores
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-action-btn trmm-action-btn--shield"
                    @click="showFleetAccessShieldModal = true"
                  >
                    <q-icon name="verified_user" size="15px" class="q-mr-xs" />
                    <span>Blindar Sinal</span>
                    <span v-if="overdueOnlyCount > 0" class="trmm-pill-count q-ml-xs" style="background: rgba(239,68,68,0.85); color: #fff">
                      {{ overdueOnlyCount }}
                    </span>
                    <q-tooltip>
                      Diagnostica bloqueios de Mesh/NATS, recupera máquinas vermelhas (Overdue) via Rede AD e instala Watchdog HA 5 min em toda a frota
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-action-btn trmm-action-btn--ad"
                    @click="showADDirectoryAuditModal = true"
                  >
                    <q-icon name="hub" size="15px" class="q-mr-xs" />
                    <span>Auditoria AD</span>
                    <q-tooltip>
                      Consulta o Active Directory e mostra computadores faltantes no Tactical RMM com Push Remoto em 1 clique
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-action-btn trmm-action-btn--inventory"
                    @click="showInventoryManagerModal = true"
                  >
                    <q-icon name="inventory_2" size="15px" class="q-mr-xs" />
                    <span>Inventário</span>
                    <q-tooltip>
                      Inventário &amp; Patrimônio — gerencia Nº de Patrimônio, Ativos e Passivos de Rede, Equipamentos Clínicos, importação CSV e exportação Excel/PDF por unidade
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    dense
                    no-caps
                    unelevated
                    class="trmm-action-btn trmm-action-btn--reports"
                    @click="showFleetReportsModal = true"
                  >
                    <q-icon name="assessment" size="15px" class="q-mr-xs" />
                    <span>Relatórios</span>
                    <q-tooltip>
                      Abre a Central de Relatórios Corporativos (AD, Patches, Offline e Exportação Excel/PDF)
                    </q-tooltip>
                  </q-btn>
                </div>
              </div>
            </div>
            <!-- Banner da Categoria: Mesh Desativado com Nota Editável da Equipe -->
            <div
              v-if="hasToken('is:meshdisabled')"
              class="row items-center justify-between wrap q-px-md q-py-xs"
              :style="
                $q.dark.isActive
                  ? 'background: rgba(194, 65, 12, 0.16); border-bottom: 1px solid rgba(251, 146, 60, 0.35); gap: 8px'
                  : 'background: #fff7ed; border-bottom: 1px solid #fed7aa; gap: 8px'
              "
            >
              <div class="row items-center wrap" style="gap: 8px; min-width: 0; flex: 1">
                <q-icon name="account_balance" size="18px" color="deep-orange-5" />
                <span class="text-weight-bold text-caption" :class="$q.dark.isActive ? 'text-orange-3' : 'text-deep-orange-9'">
                  Categoria: Mesh Desativado
                </span>
                <q-badge color="deep-orange-8" text-color="white" class="text-weight-bold">
                  Permanente: {{ meshPermanentCount }}
                </q-badge>
                <q-badge color="amber-9" text-color="white" class="text-weight-bold">
                  Temporário: {{ meshTempCount }}
                </q-badge>
                <span
                  class="text-caption"
                  :class="$q.dark.isActive ? 'text-grey-2' : 'text-grey-9'"
                  style="white-space: normal"
                >
                  <b>Nota da Equipe:</b>
                  {{
                    meshCategoryNote.note ||
                    "Nenhuma nota geral cadastrada ainda — clique em 'Editar Nota da Categoria' para orientar a equipe de TI (ex.: setor Financeiro / bancos)."
                  }}
                </span>
                <span
                  v-if="meshCategoryNote.updated_by"
                  class="text-caption"
                  :class="$q.dark.isActive ? 'text-grey-5' : 'text-grey-7'"
                >
                  (por {{ meshCategoryNote.updated_by }})
                </span>
              </div>
              <div class="row items-center no-wrap" style="gap: 6px">
                <q-btn
                  dense
                  unelevated
                  no-caps
                  size="sm"
                  color="deep-orange-7"
                  icon="edit_note"
                  label="Editar Nota da Categoria"
                  @click="openEditMeshCategoryNoteDialog"
                />
                <q-btn
                  dense
                  flat
                  no-caps
                  size="sm"
                  :color="$q.dark.isActive ? 'grey-4' : 'grey-7'"
                  icon="close"
                  label="Ver Todos"
                  @click="clearFilter"
                />
              </div>
            </div>

            <div class="col full-width overflow-hidden" style="min-height: 0">
              <AgentTable
                :agents="filteredAgents"
                :columns="localizedColumns"
                :search="effectiveSearch"
                :visibleColumns="effectiveVisibleColumns"
                :density="tableDensity"
              />
            </div>
          </template>
          <template v-slot:separator>
            <div class="trmm-splitter-grip" title="Arraste para redimensionar" />
          </template>
          <template v-slot:after>
            <SubTableTabs />
          </template>
        </q-splitter>
      </template>
    </q-splitter>

    <!-- install agent modal -->
    <q-dialog v-model="showInstallAgentModal" @hide="closeInstallAgent">
      <InstallAgent @close="closeInstallAgent" :sitepk="parseInt(sitePk)" />
    </q-dialog>

    <!-- active directory full audit modal -->
    <q-dialog v-model="showADDirectoryAuditModal">
      <ADDirectoryAuditModal @close="showADDirectoryAuditModal = false" />
    </q-dialog>

    <!-- Fleet Access Shield & Signal Recovery Modal (NATS + Mesh HA Watchdog + LAN AD Recovery) -->
    <q-dialog v-model="showFleetAccessShieldModal">
      <FleetAccessShieldModal @close="showFleetAccessShieldModal = false" />
    </q-dialog>

    <!-- consolidated inventory, patrimonio & network active/passive modal -->
    <q-dialog
      v-model="showInventoryManagerModal"
      maximized
      transition-show="slide-up"
      transition-hide="slide-down"
    >
      <InventoryManagerModal
        :initialSiteId="sitePk ? parseInt(sitePk) : null"
        @close="showInventoryManagerModal = false"
      />
    </q-dialog>

    <!-- Fleet Reports Modal -->
    <q-dialog
      v-model="showFleetReportsModal"
      maximized
      transition-show="slide-up"
      transition-hide="slide-down"
    >
      <FleetReportsModal
        initialReportType="all"
        @close="showFleetReportsModal = false"
      />
    </q-dialog>
  </q-page>
</template>

<script>
import mixins from "@/mixins/mixins";
import { openURL } from "quasar";
import { mapState } from "vuex";
import FileBar from "@/components/FileBar.vue";
import ExecutiveKPIBar from "@/components/dashboard/ExecutiveKPIBar.vue";
import AgentTable from "@/components/AgentTable.vue";
import SubTableTabs from "@/components/SubTableTabs.vue";
import PolicyAdd from "@/components/automation/modals/PolicyAdd.vue";
import ClientsForm from "@/components/clients/ClientsForm.vue";
import SitesForm from "@/components/clients/SitesForm.vue";
import DeleteClient from "@/components/clients/DeleteClient.vue";
import InstallAgent from "@/components/modals/agents/InstallAgent.vue";
import ADDirectoryAuditModal from "@/components/modals/agents/ADDirectoryAuditModal.vue";
import FleetAccessShieldModal from "@/components/modals/agents/FleetAccessShieldModal.vue";
import InventoryManagerModal from "@/components/modals/agents/InventoryManagerModal.vue";
import FleetReportsModal from "@/components/modals/reports/FleetReportsModal.vue";
import AlertTemplateAdd from "@/components/modals/alerts/AlertTemplateAdd.vue";
import IntegrationsContextMenu from "@/components/ui/IntegrationsContextMenu.vue";

import { removeClient, removeSite } from "@/api/clients";
import {
  fetchFleetExecutiveSummary,
  fleetDomainMap,
  syncAndCleanupFleet,
  fetchMeshCategoryNote,
  saveMeshCategoryNote,
} from "@/api/enhanced";
import { useDashboardStore } from "@/stores/dashboard";
import { t } from "@/i18n";

export default {
  name: "DashboardView",
  components: {
    FileBar,
    ExecutiveKPIBar,
    AgentTable,
    SubTableTabs,
    InstallAgent,
    ADDirectoryAuditModal,
    FleetAccessShieldModal,
    InventoryManagerModal,
    FleetReportsModal,
    IntegrationsContextMenu,
  },
  // allow child components to refresh table
  provide() {
    return {
      refreshDashboard: (clearTreeSelected, clearSubTable) => {
        if (clearSubTable) this.$store.commit("destroySubTable");

        this.$store.dispatch("refreshDashboard", clearTreeSelected);
      },
    };
  },
  mixins: [mixins],
  data() {
    return {
      showInstallAgentModal: false,
      showADDirectoryAuditModal: false,
      showFleetAccessShieldModal: false,
      showInventoryManagerModal: false,
      showFleetReportsModal: false,
      sitePk: null,
      savedSidebarWidth: 13,
      innerModel: Math.min(250, Math.max(170, Math.round((this.$q.screen.height - 110) * 0.28))),
      tableDensity: "normal",
      colPrefs: {
        description: true,
        boot_time: true,
        patchespending: true,
        needs_reboot: true,
        alwaysClientSite: false,
        mon_type: false,
        pendingactions: false,
        alerts: false,
      },
      search: this.$route.query.search ? this.$route.query.search : "",
      filterTextLength: 0,
      filterAvailability: "all",
      filterPlatform: "all",
      filterAdStatus: "all",
      filterPatchesPending: false,
      filterActionsPending: false,
      filterChecksFailing: false,
      filterRebootNeeded: false,
      filterMaintenance: false,
      filterMeshDisabled: false,
      meshCategoryNote: {
        note: "",
        updated_at: "",
        updated_by: "",
      },
      urlActions: [],
      columns: [
        {
          name: "smsalert",
          align: "left",
        },
        {
          name: "emailalert",
          align: "left",
        },
        {
          name: "dashboardalert",
          align: "left",
        },
        {
          name: "plat",
          label: "",
          field: "plat",
          sortable: true,
          align: "left",
        },
        {
          name: "mon-type",
          label: "",
          field: "monitoring_type",
          sortable: true,
          align: "left",
        },
        {
          name: "checks-status",
          align: "left",
          field: "checks",
          sortable: true,
          sort: (a, b) =>
            parseInt(b.failing) - parseInt(a.failing) ||
            parseInt(b.warning) - parseInt(a.warning) ||
            parseInt(b.info) - parseInt(a.info),
        },
        {
          name: "client_name",
          label: "Client",
          field: "client_name",
          sortable: true,
          align: "left",
        },
        {
          name: "site_name",
          label: "Site",
          field: "site_name",
          sortable: true,
          align: "left",
        },
        {
          name: "hostname",
          label: "Hostname",
          field: "hostname",
          sortable: true,
          align: "left",
        },
        {
          name: "quick_actions",
          label: "Quick Actions",
          field: "agent_id",
          sortable: false,
          align: "left",
        },
        {
          name: "description",
          label: "Description",
          field: "description",
          sortable: true,
          align: "left",
        },
        {
          name: "user",
          label: "User",
          field: "logged_username",
          sortable: true,
          align: "left",
        },
        {
          name: "italic",
          field: "italic",
        },
        {
          name: "patchespending",
          field: "has_patches_pending",
          align: "left",
          sortable: true,
        },
        {
          name: "pendingactions",
          field: "pending_actions_count",
          align: "left",
          sortable: true,
        },
        {
          name: "needs_reboot",
          field: "needs_reboot",
          align: "left",
          sortable: true,
        },
        {
          name: "agentstatus",
          field: "status",
          align: "left",
          sort: (a, b) => {
            const statusRank = {
              online: 0,
              offline: 1,
              overdue: 2,
            };
            return (statusRank[a] ?? 3) - (statusRank[b] ?? 3);
          },
          sortable: true,
        },
        {
          name: "last_seen",
          label: "Last Response",
          field: "last_seen",
          sortable: true,
          align: "left",
        },
        {
          name: "boot_time",
          label: "Boot Time",
          field: "boot_time",
          sortable: true,
          align: "left",
        },
      ],
      visibleColumns: [
        "smsalert",
        "plat",
        "mon-type",
        "emailalert",
        "dashboardalert",
        "checks-status",
        "client_name",
        "site_name",
        "hostname",
        "quick_actions",
        "description",
        "user",
        "patchespending",
        "pendingactions",
        "agentstatus",
        "needs_reboot",
        "last_seen",
        "boot_time",
      ],
    };
  },
  watch: {
    selectedTree() {
      if (this.clearSearchWhenSwitching) this.clearFilter();
    },
    tab() {
      this.$store.dispatch("loadAgents");
    },
  },
  methods: {
    t,
    hasToken(token) {
      return this.activeFilterTokens.includes(String(token || "").toLowerCase());
    },
    resetFilterStateOnly() {
      this.filterTextLength = 0;
      this.filterPatchesPending = false;
      this.filterRebootNeeded = false;
      this.filterChecksFailing = false;
      this.filterActionsPending = false;
      this.filterMaintenance = false;
      this.filterMeshDisabled = false;
      this.filterAvailability = "all";
      this.filterPlatform = "all";
      this.filterAdStatus = "all";
    },
    syncFiltersFromSearch(val) {
      const rawParts = String(val || "")
        .trim()
        .split(/\s+/)
        .filter(Boolean);
      const tokens = rawParts.filter((p) => p.toLowerCase().startsWith("is:")).map((p) => p.toLowerCase());
      const plainWords = rawParts.filter((p) => !p.toLowerCase().startsWith("is:"));

      if (tokens.length === 0) return;

      this.filterChecksFailing = tokens.includes("is:checksfailing");
      this.filterPatchesPending = tokens.includes("is:patchespending");
      this.filterActionsPending = tokens.includes("is:actionspending");
      this.filterRebootNeeded = tokens.includes("is:rebootneeded");
      this.filterMaintenance = tokens.includes("is:maintenance");
      this.filterMeshDisabled = tokens.includes("is:meshdisabled");

      if (tokens.includes("is:online")) this.filterAvailability = "online";
      else if (tokens.includes("is:disconnected")) this.filterAvailability = "disconnected";
      else if (tokens.includes("is:offline")) this.filterAvailability = "offline";
      else if (tokens.includes("is:overdue")) this.filterAvailability = "overdue";
      else if (tokens.includes("is:expired")) this.filterAvailability = "offline_30days";
      else this.filterAvailability = "all";

      if (tokens.includes("is:windows")) this.filterPlatform = "windows";
      else if (tokens.includes("is:linux")) this.filterPlatform = "linux";
      else if (tokens.includes("is:darwin")) this.filterPlatform = "darwin";
      else this.filterPlatform = "all";

      if (tokens.includes("is:outsidead")) this.filterAdStatus = "outsidead";
      else if (tokens.includes("is:inad")) this.filterAdStatus = "inad";
      else this.filterAdStatus = "all";

      this.search = plainWords.join(" ");
    },
    async loadMeshCategoryNote() {
      try {
        const res = await fetchMeshCategoryNote();
        this.meshCategoryNote = res;
      } catch (e) {
        // ignore transient error
      }
    },
    openEditMeshCategoryNoteDialog() {
      this.$q
        .dialog({
          title: "Nota da Categoria — Mesh Desativado",
          message:
            "Escreva uma nota visível para toda a equipe de TI sempre que abrir a categoria 'Mesh Desativado' (ex.: motivo, procedimento de suporte com RDP/2º Plano, responsável):",
          prompt: {
            model:
              this.meshCategoryNote.note ||
              "Computadores do setor Financeiro com Mesh desativado para acesso a bancos (Warsaw / Topaz). Usar Conectar RDP (.rdp) ou Segundo Plano Remoto.",
            type: "textarea",
            isValid: () => true,
          },
          cancel: { label: "Cancelar", flat: true },
          ok: { label: "Salvar Nota da Categoria", color: "deep-orange-7", unelevated: true },
          persistent: true,
        })
        .onOk(async (text) => {
          try {
            const saved = await saveMeshCategoryNote(String(text || "").trim());
            this.meshCategoryNote = saved;
            this.notifySuccess("Nota da categoria 'Mesh Desativado' atualizada para toda a equipe!");
          } catch (e) {
            this.notifyError("Falha ao salvar a nota da categoria.");
          }
        });
    },
    async runFullFleetSync() {
      this.$q.loading.show({ message: "Sincronizando 100% dos agentes via NATS e limpando duplicatas..." });
      try {
        const res = await syncAndCleanupFleet({ deduplicate: true, wake_overdue: true, verify_online: true });
        await this.$store.dispatch("refreshDashboard");
        useDashboardStore().triggerSummaryRefresh();
        const demotedPart = res.demoted_count ? `, Falso-online corrigidos: ${res.demoted_count}` : "";
        this.notifySuccess(
          `Sincronização concluída! Online: ${res.online} | Offline: ${res.offline} | Vencidos: ${res.overdue} (Reativados: ${res.recovered_count}${demotedPart}, Duplicatas limpas: ${res.deduplicated_count})`,
        );
      } catch (e) {
        this.$store.dispatch("refreshDashboard");
      } finally {
        this.$q.loading.hide();
      }
    },
    toggleClientSidebar() {
      if (this.clientTreeSplitter > 2) {
        this.savedSidebarWidth = this.clientTreeSplitter;
        this.clientTreeSplitter = 0;
      } else {
        this.clientTreeSplitter = this.savedSidebarWidth || 15;
      }
    },
    toggleKpiBar() {
      this.$store.commit("SET_SHOW_KPI_BAR", !this.showKpiBar);
      this.$store.commit("SET_SPLITTER", this.innerModel);
    },
    toggleBottomPanel() {
      if (this.innerModel > 90) {
        this.innerModel = 48;
      } else {
        this.innerModel = Math.round(Math.max(270, (this.$q.screen.height - 110) * 0.44));
      }
      this.$store.commit("SET_SPLITTER", this.innerModel);
    },
    setQuickFilter(token) {
      const lowToken = String(token || "").toLowerCase();
      const wasOnlyActive =
        this.activeFilterTokens.length === 1 && this.activeFilterTokens[0] === lowToken;

      // Switch cleanly between category pills without stacking conflicting categories or polluting search input
      this.resetFilterStateOnly();
      if (wasOnlyActive) return;

      if (lowToken === "is:online") this.filterAvailability = "online";
      else if (lowToken === "is:offline") this.filterAvailability = "offline";
      else if (lowToken === "is:overdue") this.filterAvailability = "overdue";
      else if (lowToken === "is:disconnected") this.filterAvailability = "disconnected";
      else if (lowToken === "is:expired") this.filterAvailability = "offline_30days";
      else if (lowToken === "is:meshdisabled") this.filterMeshDisabled = true;
      else if (lowToken === "is:checksfailing") this.filterChecksFailing = true;
      else if (lowToken === "is:patchespending") this.filterPatchesPending = true;
      else if (lowToken === "is:actionspending") this.filterActionsPending = true;
      else if (lowToken === "is:rebootneeded") this.filterRebootNeeded = true;
      else if (lowToken === "is:maintenance") this.filterMaintenance = true;
      else if (lowToken === "is:outsidead") this.filterAdStatus = "outsidead";
      else if (lowToken === "is:inad") this.filterAdStatus = "inad";
      else if (lowToken === "is:windows") this.filterPlatform = "windows";
      else if (lowToken === "is:linux") this.filterPlatform = "linux";
      else if (lowToken === "is:darwin") this.filterPlatform = "darwin";
    },
    getTree() {
      this.$store.dispatch("loadTree");
    },
    setTableDensity(mode) {
      const valid = ["compact", "normal", "comfortable"].includes(mode) ? mode : "normal";
      this.tableDensity = valid;
      try {
        localStorage.setItem("trmm_table_density", valid);
      } catch (e) {
        // ignore storage errors
      }
    },
    saveColPrefs() {
      try {
        localStorage.setItem("trmm_col_prefs_v1", JSON.stringify(this.colPrefs));
      } catch (e) {
        // ignore storage errors
      }
    },
    loadViewPrefs() {
      try {
        const savedDensity = localStorage.getItem("trmm_table_density");
        if (["compact", "normal", "comfortable"].includes(savedDensity)) {
          this.tableDensity = savedDensity;
        }
        const rawCols = localStorage.getItem("trmm_col_prefs_v1");
        if (rawCols) {
          const parsed = JSON.parse(rawCols);
          if (parsed && typeof parsed === "object") {
            this.colPrefs = { ...this.colPrefs, ...parsed };
          }
        }
      } catch (e) {
        // ignore malformed storage
      }
    },
    resetViewPrefs() {
      this.tableDensity = "normal";
      this.colPrefs = {
        description: true,
        boot_time: true,
        patchespending: true,
        needs_reboot: true,
        alwaysClientSite: false,
        mon_type: false,
        pendingactions: false,
        alerts: false,
      };
      this.setTableDensity("normal");
      this.saveColPrefs();
      this.notifySuccess("Visualização padrão (otimizada para 100% de zoom) restaurada!");
    },
    clearTreeSelected() {
      if (this.clearSearchWhenSwitching) this.clearFilter();
      this.$store.dispatch("refreshDashboard", true);
    },
    setDefaultStartupTree(rawKey, label) {
      try {
        localStorage.setItem("trmm_default_tree", String(rawKey || ""));
      } catch (e) {
        // ignore storage errors
      }
      if (rawKey === "ALL") {
        this.clearTreeSelected();
      } else if (rawKey) {
        this.$store.commit("setSelectedTree", rawKey);
        this.$store.commit("destroySubTable");
        this.$store.dispatch("refreshDashboard");
      }
      this.notifySuccess(`Tela inicial definida para: ${label}`);
    },
    showPolicyAdd(node) {
      this.$q
        .dialog({
          component: PolicyAdd,
          componentProps: {
            type: node.children ? "client" : "site",
            object: node.children ? node.client : node.site,
          },
        })
        .onOk(() => this.$store.dispatch("loadTree"));
    },
    showAddSiteModal(node) {
      this.$q
        .dialog({
          component: SitesForm,
          componentProps: {
            client: node.id,
          },
        })
        .onOk(() => this.$store.dispatch("loadTree"));
    },
    showEditModal(node) {
      let props = {};
      if (node.children) {
        props.client = { id: node.id, name: node.label };
      } else {
        props.site = { id: node.id, name: node.label, client: node.client };
      }

      this.$q
        .dialog({
          component: node.children ? ClientsForm : SitesForm,
          componentProps: node.children
            ? { client: node.client }
            : { site: node.site },
        })
        .onOk(() => this.$store.dispatch("loadTree"));
    },
    showDeleteModal(node) {
      if (
        (node.children && node.client.agent_count > 0) ||
        (!node.children && node.site.agent_count > 0)
      ) {
        this.$q
          .dialog({
            component: DeleteClient,
            componentProps: {
              object: node.children ? node.client : node.site,
              type: node.children ? "client" : "site",
            },
          })
          .onOk(this.clearTreeSelected);
      } else {
        this.$q
          .dialog({
            title: "Are you sure?",
            message: `Delete ${node.children ? "client" : "site"}: ${node.label}.`,
            cancel: true,
            ok: { label: "Delete", color: "negative" },
          })
          .onOk(async () => {
            this.$q.loading.show();
            try {
              const result = node.children
                ? await removeClient(node.id)
                : await removeSite(node.id);
              this.notifySuccess(result);
              this.clearTreeSelected();
            } catch (e) {
              console.error(e);
            }
            this.$q.loading.hide();
          });
      }
    },
    showInstallAgent(node) {
      this.sitePk = node.id;
      this.showInstallAgentModal = true;
    },
    closeInstallAgent() {
      this.showInstallAgentModal = false;
      this.sitePk = null;
    },
    showAlertTemplateAdd(node) {
      this.$q
        .dialog({
          component: AlertTemplateAdd,
          componentProps: {
            type: node.children ? "client" : "site",
            object: node.children ? node.client : node.site,
          },
        })
        .onOk(() => this.$store.dispatch("refreshDashboard"));
    },
    runChecks(node) {
      const target = node.children ? "client" : "site";
      this.$axios
        .post(`/checks/${target}/${node.id}/csbulkrun/`)
        .then((r) => {
          this.notifySuccess(r.data);
        })
        .catch((e) => {
          console.error(e);
        });
    },
    showToggleMaintenance(node) {
      let data = {
        id: node.id,
        type: node.raw.split("|")[0],
        action: node.color === "green" ? false : true,
      };

      this.$axios
        .post("/agents/maintenance/bulk/", data)
        .then((r) => {
          this.notifySuccess(r.data);
          this.$store.dispatch("refreshDashboard");
          this.$store.commit("setRefreshSummaryTab", true);
        })
        .catch((e) => {
          console.error(e);
        });
    },
    clearFilter() {
      this.resetFilterStateOnly();
      this.search = "";
    },
    applyFilter() {
      // Filter controls bind reactively to activeFilterTokens / effectiveSearch without cluttering the search input
      this.filterTextLength = this.effectiveSearch.length;
    },
    getURLActions() {
      this.$axios.get("/core/urlaction/").then((r) => {
        this.urlActions = r.data
          .filter((action) => action.action_type === "web")
          .sort((a, b) => a.name.localeCompare(b.name));
        if (this.urlActions.length === 0) {
          this.notifyWarning(
            "No URL Actions configured. Go to Settings > Global Settings > URL Actions",
          );
        }
      });
    },
    runURLAction(id, action, model) {
      const data = {
        [model]: id,
        action: action,
      };
      this.$axios.patch("/core/urlaction/run/", data).then((r) => {
        openURL(r.data);
      });
    },
  },
  computed: {
    ...mapState({
      clientsTree: (state) => state.tree,
      treeReady: (state) => state.treeReady,
      clearSearchWhenSwitching: (state) => state.clearSearchWhenSwitching,
      agents: (state) => state.agents,
      selectedRow: (state) => state.selectedRow,
      showKpiBar: (state) => state.showKpiBar,
    }),
    clientTreeSplitter: {
      get() {
        return this.$store.state.clientTreeSplitter;
      },
      set(newVal) {
        this.$store.dispatch("setClientTreeSplitter", newVal);
      },
    },
    tab: {
      get() {
        return this.$store.state.defaultAgentTblTab;
      },
      set(newVal) {
        this.$store.commit("SET_DEFAULT_AGENT_TBL_TAB", newVal);
        this.$store.commit("destroySubTable");
      },
    },
    selectedTree: {
      get() {
        return this.$store.state.selectedTree;
      },
      set(newVal) {
        this.$store.commit("setSelectedTree", newVal);
        this.$store.commit("destroySubTable");
      },
    },
    allClientsActive() {
      return this.selectedTree === "";
    },
    tabTypeCounts() {
      let servers = 0;
      let workstations = 0;
      const list = this.agents || [];
      for (let i = 0; i < list.length; i += 1) {
        const mt = list[i].monitoring_type;
        if (mt === "server") servers += 1;
        else if (mt === "workstation") workstations += 1;
      }
      return { servers, workstations };
    },
    serverTabCount() {
      return this.tabTypeCounts.servers;
    },
    workstationTabCount() {
      return this.tabTypeCounts.workstations;
    },
    filteredAgents() {
      if (this.tab === "mixed") return this.agents;
      else return this.agents.filter((k) => k.monitoring_type === this.tab);
    },
    filteredStats() {
      const list = this.filteredAgents || [];
      const map = fleetDomainMap.value || {};
      let windows = 0;
      let linux = 0;
      let darwin = 0;
      let online = 0;
      let offline = 0;
      let overdue = 0;
      let disconnected = 0;
      let failing = 0;
      let patches = 0;
      let reboot = 0;
      let outsideAd = 0;
      let insideAd = 0;
      let meshDisabled = 0;
      let meshPermanent = 0;
      let meshTemp = 0;
      for (let i = 0; i < list.length; i += 1) {
        const a = list[i];
        if (a.plat === "windows") windows += 1;
        else if (a.plat === "linux") linux += 1;
        else if (a.plat === "darwin") darwin += 1;

        if (a.status === "online") {
          online += 1;
        } else {
          disconnected += 1;
          if (a.status === "offline") offline += 1;
          else if (a.status === "overdue") overdue += 1;
        }

        if (a.checks && a.checks.has_failing_checks) failing += 1;
        if (a.has_patches_pending) patches += 1;
        if (a.needs_reboot) reboot += 1;
        if (a.mesh_pause_mode === "permanent") {
          meshDisabled += 1;
          meshPermanent += 1;
        } else if (a.mesh_pause_mode === "temporary") {
          meshDisabled += 1;
          meshTemp += 1;
        }

        const dm = map[a.agent_id];
        if (dm) {
          if (dm.part_of_domain === false) outsideAd += 1;
          else if (dm.part_of_domain === true) insideAd += 1;
        }
      }
      return {
        windows,
        linux,
        darwin,
        online,
        offline,
        overdue,
        disconnected,
        failing,
        patches,
        reboot,
        outsideAd,
        insideAd,
        meshDisabled,
        meshPermanent,
        meshTemp,
      };
    },
    windowsCount() {
      return this.filteredStats.windows;
    },
    linuxCount() {
      return this.filteredStats.linux;
    },
    darwinCount() {
      return this.filteredStats.darwin;
    },
    onlineCount() {
      return this.filteredStats.online;
    },
    offlineOnlyCount() {
      return this.filteredStats.offline;
    },
    overdueOnlyCount() {
      return this.filteredStats.overdue;
    },
    offlineOrOverdueCount() {
      return this.filteredStats.disconnected;
    },
    failingChecksCount() {
      return this.filteredStats.failing;
    },
    patchesPendingCount() {
      return this.filteredStats.patches;
    },
    rebootNeededCount() {
      return this.filteredStats.reboot;
    },
    outsideAdCount() {
      return this.filteredStats.outsideAd;
    },
    insideAdCount() {
      return this.filteredStats.insideAd;
    },
    meshDisabledCount() {
      return this.filteredStats.meshDisabled;
    },
    meshPermanentCount() {
      return this.filteredStats.meshPermanent;
    },
    meshTempCount() {
      return this.filteredStats.meshTemp;
    },
    activeFilterTokens() {
      const tokens = [];
      if (this.filterChecksFailing) tokens.push("is:checksfailing");
      if (this.filterPatchesPending) tokens.push("is:patchespending");
      if (this.filterActionsPending) tokens.push("is:actionspending");
      if (this.filterRebootNeeded) tokens.push("is:rebootneeded");
      if (this.filterMaintenance) tokens.push("is:maintenance");
      if (this.filterMeshDisabled) tokens.push("is:meshdisabled");

      if (this.filterAvailability === "online") tokens.push("is:online");
      else if (this.filterAvailability === "disconnected") tokens.push("is:disconnected");
      else if (this.filterAvailability === "offline") tokens.push("is:offline");
      else if (this.filterAvailability === "overdue") tokens.push("is:overdue");
      else if (this.filterAvailability === "offline_30days") tokens.push("is:expired");

      if (this.filterPlatform !== "all") tokens.push(`is:${this.filterPlatform}`);
      if (this.filterAdStatus !== "all") tokens.push(`is:${this.filterAdStatus}`);
      return tokens;
    },
    effectiveSearch() {
      const freeText = String(this.search || "").trim();
      return [...this.activeFilterTokens, ...(freeText ? [freeText] : [])].join(" ").trim();
    },
    hasAnyTokenFilter() {
      return this.activeFilterTokens.length > 0;
    },
    activeFilterCount() {
      let c = 0;
      if (this.filterPatchesPending) c += 1;
      if (this.filterActionsPending) c += 1;
      if (this.filterChecksFailing) c += 1;
      if (this.filterRebootNeeded) c += 1;
      if (this.filterMaintenance) c += 1;
      if (this.filterMeshDisabled) c += 1;
      if (this.filterAvailability !== "all") c += 1;
      if (this.filterPlatform !== "all") c += 1;
      if (this.filterAdStatus !== "all") c += 1;
      return c;
    },
    isFilteringTable() {
      return this.activeFilterCount > 0;
    },
    localizedColumns() {
      const labelMap = {
        client_name: this.t("dash.colClient"),
        site_name: this.t("dash.colSite"),
        hostname: this.t("dash.colHostname"),
        quick_actions: this.t("dash.colQuickActions"),
        description: this.t("dash.colDescription"),
        user: this.t("dash.colUser"),
        last_seen: this.t("dash.colLastSeen"),
        boot_time: this.t("dash.colBootTime"),
      };
      return this.columns.map((col) =>
        labelMap[col.name] ? { ...col, label: labelMap[col.name] } : col,
      );
    },
    effectiveVisibleColumns() {
      const cols = [];
      if (this.colPrefs.alerts) {
        cols.push("smsalert", "emailalert", "dashboardalert");
      }
      cols.push("plat");
      if (this.colPrefs.mon_type) cols.push("mon-type");
      cols.push("checks-status");
      if (this.allClientsActive || this.colPrefs.alwaysClientSite) {
        cols.push("client_name", "site_name");
      }
      cols.push("hostname", "quick_actions");
      if (this.colPrefs.description) cols.push("description");
      cols.push("user");
      if (this.colPrefs.patchespending) cols.push("patchespending");
      if (this.colPrefs.pendingactions) cols.push("pendingactions");
      if (this.colPrefs.needs_reboot) cols.push("needs_reboot");
      cols.push("agentstatus", "last_seen");
      if (this.colPrefs.boot_time) cols.push("boot_time");
      return cols;
    },
  },
  mounted() {
    this.loadViewPrefs();
    if (this.search) {
      this.syncFiltersFromSearch(this.search);
    }
    this.getTree();
    this.loadMeshCategoryNote();
    if (Object.keys(fleetDomainMap.value || {}).length === 0) {
      fetchFleetExecutiveSummary().catch(() => {});
    }
    if (this.$q.screen.width < 1100 && this.clientTreeSplitter > 12) {
      this.clientTreeSplitter = 0;
    } else if (this.$q.screen.width <= 1460 && this.clientTreeSplitter > 14) {
      this.$store.commit("SET_CLIENT_SPLITTER", 13);
    }

    // set initial value for agent table and agent tabs
    this.$store.commit("SET_SPLITTER", this.innerModel);

    // Silent background auto-refresh every 60s (paused when browser tab is hidden)
    this._lastBgSyncAt = Date.now();
    const runSilentBackgroundSync = () => {
      if (typeof document !== "undefined" && document.hidden) return;
      this._lastBgSyncAt = Date.now();
      this.$store.dispatch("getDashInfo", false);
      this.$store.dispatch("loadAgents", { silent: true });
      this.$store.dispatch("loadTree");
      useDashboardStore().triggerSummaryRefresh();
    };
    this._dashSyncTimer = setInterval(runSilentBackgroundSync, 60000);
    this._onVisibilityChange = () => {
      if (!document.hidden && Date.now() - (this._lastBgSyncAt || 0) >= 60000) {
        runSilentBackgroundSync();
      }
    };
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", this._onVisibilityChange);
    }
  },
  beforeUnmount() {
    if (this._dashSyncTimer) {
      clearInterval(this._dashSyncTimer);
    }
    if (this._onVisibilityChange && typeof document !== "undefined") {
      document.removeEventListener("visibilitychange", this._onVisibilityChange);
    }
  },
};
</script>

<style>
.my-menu-link {
  color: white;
  background: lightgray;
}

.trmm-toolbar-group {
  gap: 5px;
}

.trmm-dash-toolbar {
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.trmm-compact-tabs .q-tab {
  min-height: 30px !important;
  padding: 0 10px !important;
  font-size: 12.5px !important;
}

.trmm-search-input {
  width: 245px;
  min-width: 170px;
  max-width: 280px;
}

.trmm-search-input .q-field__control {
  min-height: 30px !important;
  height: 30px !important;
}

.trmm-search-input .q-field__marginal {
  height: 30px !important;
}

.trmm-search-input input {
  font-size: 12.5px !important;
}

.trmm-filter-pill {
  border-radius: 7px !important;
  padding: 2px 8px !important;
  min-height: 27px !important;
  font-size: 12px !important;
  font-weight: 500;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(148, 163, 184, 0.1);
  transition: all 0.15s ease;
}

.trmm-filter-pill:hover {
  border-color: rgba(148, 163, 184, 0.5);
  background: rgba(148, 163, 184, 0.18);
}

.trmm-filter-pill--active-primary {
  background: var(--q-primary, #1976d2) !important;
  border-color: var(--q-primary, #1976d2) !important;
  color: #ffffff !important;
  box-shadow: 0 1px 6px rgba(25, 118, 210, 0.35);
}

.trmm-filter-pill--active-positive {
  background: #16a34a !important;
  border-color: #16a34a !important;
  color: #ffffff !important;
  box-shadow: 0 1px 6px rgba(22, 163, 74, 0.35);
}

.trmm-filter-pill--active-warning {
  background: #f59e0b !important;
  border-color: #f59e0b !important;
  color: #111827 !important;
}

.trmm-filter-pill--active-amber {
  background: #d97706 !important;
  border-color: #d97706 !important;
  color: #ffffff !important;
}

.trmm-filter-pill--active-negative {
  background: #dc2626 !important;
  border-color: #dc2626 !important;
  color: #ffffff !important;
}

.trmm-pill-count {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  line-height: 17px;
  background: rgba(0, 0, 0, 0.24);
}

body.body--light .trmm-filter-pill:not([class*="trmm-filter-pill--active"]) .trmm-pill-count {
  background: rgba(15, 23, 42, 0.1);
  color: #0f172a;
}

.trmm-status-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.trmm-status-dot--online {
  background: #22c55e;
  box-shadow: 0 0 0 2px rgba(34, 197, 94, 0.28);
}

.trmm-filter-pill--active-positive .trmm-status-dot--online {
  background: #ffffff;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.35);
}

.trmm-action-btn {
  border-radius: 7px !important;
  padding: 2px 9px !important;
  min-height: 27px !important;
  font-size: 12px !important;
  font-weight: 600;
  transition: all 0.15s ease;
}

.trmm-action-btn--sync {
  background: rgba(13, 148, 136, 0.18) !important;
  border: 1px solid rgba(45, 212, 191, 0.42);
  color: #2dd4bf !important;
}
.trmm-action-btn--sync:hover {
  background: rgba(13, 148, 136, 0.32) !important;
}
body.body--light .trmm-action-btn--sync {
  color: #0f766e !important;
  border-color: rgba(15, 118, 110, 0.4);
}

.trmm-action-btn--shield {
  background: rgba(101, 155, 94, 0.2) !important;
  border: 1px solid rgba(153, 221, 200, 0.45);
  color: #99DDC8 !important;
}
.trmm-action-btn--shield:hover {
  background: rgba(101, 155, 94, 0.35) !important;
}
body.body--light .trmm-action-btn--shield {
  color: #1E332F !important;
  border-color: rgba(30, 51, 47, 0.4);
}

.trmm-action-btn--ad {
  background: rgba(99, 102, 241, 0.18) !important;
  border: 1px solid rgba(129, 140, 248, 0.42);
  color: #a5b4fc !important;
}
.trmm-action-btn--ad:hover {
  background: rgba(99, 102, 241, 0.32) !important;
}
body.body--light .trmm-action-btn--ad {
  color: #4338ca !important;
  border-color: rgba(67, 56, 202, 0.4);
}

.trmm-action-btn--inventory {
  background: linear-gradient(135deg, #0d9488 0%, #0f766e 100%) !important;
  border: 1px solid rgba(45, 212, 191, 0.45);
  color: #ffffff !important;
  box-shadow: 0 1px 6px rgba(13, 148, 136, 0.35);
}
.trmm-action-btn--inventory:hover {
  filter: brightness(1.1);
}

.trmm-action-btn--reports {
  background: rgba(2, 132, 199, 0.18) !important;
  border: 1px solid rgba(56, 189, 248, 0.42);
  color: #38bdf8 !important;
}
.trmm-action-btn--reports:hover {
  background: rgba(2, 132, 199, 0.32) !important;
}
body.body--light .trmm-action-btn--reports {
  color: #0369a1 !important;
  border-color: rgba(3, 105, 161, 0.4);
}

/* Advanced Filter Popover Menu */
.trmm-filter-trigger {
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(148, 163, 184, 0.08);
  transition: all 0.15s ease;
}

.trmm-filter-trigger:hover {
  background: rgba(148, 163, 184, 0.2);
}

.trmm-filter-trigger--active {
  border-color: rgba(34, 197, 94, 0.5);
  background: rgba(34, 197, 94, 0.15);
}

.trmm-filter-panel {
  width: 348px;
  max-width: 92vw;
  max-height: min(76vh, 630px);
  overflow: hidden;
}

.trmm-filter-header {
  flex: 0 0 auto;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}

.trmm-filter-footer {
  flex: 0 0 auto;
  min-height: 44px;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}

.trmm-filter-header--dark {
  background: rgba(15, 23, 42, 0.72);
}

.trmm-filter-header--light {
  background: #f1f5f9;
}

.trmm-filter-hdr-icon {
  width: 26px;
  height: 26px;
  border-radius: 7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(25, 118, 210, 0.2);
  color: #60a5fa;
}

body.body--light .trmm-filter-hdr-icon {
  color: #1d4ed8;
  background: rgba(25, 118, 210, 0.12);
}

.trmm-filter-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

.trmm-filter-group {
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.14);
}

.trmm-filter-group--dark {
  background: rgba(148, 163, 184, 0.05);
}

.trmm-filter-group--light {
  background: #f8fafc;
  border-color: rgba(15, 23, 42, 0.08);
}

.trmm-filter-group-title {
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.055em;
  color: #94a3b8;
}

body.body--light .trmm-filter-group-title {
  color: #64748b;
}

.trmm-filter-row {
  min-height: 32px !important;
  border-radius: 7px;
  padding: 2px 6px !important;
  transition: background-color 0.13s ease;
}

.trmm-filter-row:hover {
  background: rgba(148, 163, 184, 0.12);
}

.trmm-filter-seg-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 6px;
}

.trmm-filter-seg-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}

.trmm-filter-seg-btn {
  border-radius: 7px !important;
  min-height: 30px !important;
  font-size: 11.5px !important;
  font-weight: 500;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(148, 163, 184, 0.08);
  transition: all 0.14s ease;
}

.trmm-filter-seg-btn:hover {
  background: rgba(148, 163, 184, 0.18);
}

.trmm-filter-seg-btn--active {
  background: var(--q-primary, #1976d2) !important;
  border-color: var(--q-primary, #1976d2) !important;
  color: #ffffff !important;
  font-weight: 600;
}

.trmm-filter-seg-btn--active-amber {
  background: #d97706 !important;
  border-color: #d97706 !important;
  color: #ffffff !important;
  font-weight: 600;
}
</style>
