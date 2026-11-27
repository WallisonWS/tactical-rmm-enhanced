<template>
  <div class="fit q-pa-none overflow-hidden">
    <q-table
      dense
      :table-class="{
        'table-bgcolor': !$q.dark.isActive,
        'table-bgcolor-dark': $q.dark.isActive,
      }"
      class="agents-tbl-sticky trmm-fill-table"
      :table-style="{ 'max-height': '100%' }"
      :rows="agents"
      :filter="search"
      :filter-method="filterTable"
      :columns="columns"
      :visible-columns="visibleColumns"
      row-key="id"
      binary-state-sort
      virtual-scroll
      :virtual-scroll-item-size="30"
      :virtual-scroll-slice-size="30"
      :virtual-scroll-slice-ratio-before="1"
      :virtual-scroll-slice-ratio-after="1"
      v-model:pagination="pagination"
      :rows-per-page-options="[0]"
      no-data-label="No Agents"
      :loading="agentTableLoading"
    >
      <!-- header slots -->
      <template v-slot:header-cell-smsalert="props">
        <q-th auto-width :props="props">
          <q-icon name="phone_android" size="1.5em">
            <q-tooltip>{{ sms_overdue_text }}</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-emailalert="props">
        <q-th auto-width :props="props">
          <q-icon name="email" size="1.5em">
            <q-tooltip>{{ email_overdue_text }}</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-dashboardalert="props">
        <q-th auto-width :props="props">
          <q-icon name="notifications" size="1.5em">
            <q-tooltip>{{ dashboard_overdue_text }}</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-plat="props">
        <q-th auto-width :props="props"></q-th>
      </template>
      <template v-slot:header-cell-mon-type="props">
        <q-th auto-width :props="props"></q-th>
      </template>
      <template v-slot:header-cell-checks-status="props">
        <q-th :props="props">
          <q-icon name="fas fa-check-double" size="1.2em">
            <q-tooltip>Checks Status</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-patchespending="props">
        <q-th auto-width :props="props">
          <q-icon name="verified_user" size="1.5em">
            <q-tooltip>Patches Pending</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-pendingactions="props">
        <q-th auto-width :props="props">
          <q-icon name="far fa-clock" size="1.5em">
            <q-tooltip>Pending Actions</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-agentstatus="props">
        <q-th auto-width :props="props">
          <q-icon name="fas fa-signal" size="1.2em">
            <q-tooltip>Agent Status</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <template v-slot:header-cell-needs_reboot="props">
        <q-th auto-width :props="props">
          <q-icon name="fas fa-power-off" size="1.2em">
            <q-tooltip>Reboot</q-tooltip>
          </q-icon>
        </q-th>
      </template>
      <!-- body slots -->
      <template v-slot:body="props">
        <q-tr
          data-no-translate="true"
          @contextmenu="agentRowSelected(props.row.agent_id, props.row.plat)"
          :props="props"
          :class="rowSelectedClass(props.row.agent_id)"
          @click="agentRowSelected(props.row.agent_id, props.row.plat)"
          @dblclick="rowDoubleClicked(props.row.agent_id, props.row.plat)"
        >
          <q-menu context-menu class="trmm-popover-menu">
            <AgentActionMenu :agent="props.row" />
          </q-menu>
          <q-td>
            <q-checkbox
              v-if="
                props.row.alert_template &&
                props.row.alert_template.always_text !== null
              "
              v-model="props.row.alert_template.always_text"
              disable
              dense
            >
              <q-tooltip>
                Setting is overridden by alert template:
                {{ props.row.alert_template.name }}
              </q-tooltip>
            </q-checkbox>

            <q-checkbox
              v-else
              dense
              @update:model-value="
                overdueAlert('text', props.row, props.row.overdue_text_alert)
              "
              v-model="props.row.overdue_text_alert"
            >
              <q-tooltip>{{ sms_overdue_text }}</q-tooltip>
            </q-checkbox>
          </q-td>
          <q-td>
            <q-checkbox
              v-if="
                props.row.alert_template &&
                props.row.alert_template.always_email !== null
              "
              v-model="props.row.alert_template.always_email"
              disable
              dense
            >
              <q-tooltip>
                Setting is overridden by alert template:
                {{ props.row.alert_template.name }}
              </q-tooltip>
            </q-checkbox>

            <q-checkbox
              v-else
              dense
              @update:model-value="
                overdueAlert('email', props.row, props.row.overdue_email_alert)
              "
              v-model="props.row.overdue_email_alert"
            >
              <q-tooltip>{{ email_overdue_text }}</q-tooltip>
            </q-checkbox>
          </q-td>
          <q-td>
            <q-checkbox
              v-if="
                props.row.alert_template &&
                props.row.alert_template.always_alert !== null
              "
              v-model="props.row.alert_template.always_alert"
              disable
              dense
            >
              <q-tooltip>
                Setting is overridden by alert template:
                {{ props.row.alert_template.name }}
              </q-tooltip>
            </q-checkbox>

            <q-checkbox
              v-else
              dense
              @update:model-value="
                overdueAlert(
                  'dashboard',
                  props.row,
                  props.row.overdue_dashboard_alert,
                )
              "
              v-model="props.row.overdue_dashboard_alert"
            >
              <q-tooltip>{{ dashboard_overdue_text }}</q-tooltip>
            </q-checkbox>
          </q-td>

          <q-td key="plat" :props="props">
            <q-icon
              v-if="props.row.plat === 'windows'"
              name="mdi-microsoft-windows"
              size="sm"
              color="primary"
            >
              <q-tooltip>Microsoft Windows</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.plat === 'linux'"
              name="mdi-linux"
              size="sm"
              color="primary"
            >
              <q-tooltip>Linux</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.plat === 'darwin'"
              name="mdi-apple"
              size="sm"
              color="primary"
            >
              <q-tooltip>macOS</q-tooltip>
            </q-icon>
          </q-td>

          <q-td key="mon-type" :props="props">
            <q-icon
              v-if="props.row.monitoring_type === 'server'"
              name="dns"
              size="sm"
              color="primary"
            >
              <q-tooltip>Server</q-tooltip>
            </q-icon>
            <q-icon v-else name="computer" size="sm" color="primary">
              <q-tooltip>Workstation</q-tooltip>
            </q-icon>
          </q-td>

          <q-td key="checks-status" :props="props">
            <q-icon
              v-if="props.row.maintenance_mode"
              name="construction"
              size="1.2em"
              :color="dash_positive_color"
            >
              <q-tooltip>Maintenance Mode Enabled</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.checks.failing > 0"
              name="fas fa-check-double"
              size="1.2em"
              :color="dash_negative_color"
            >
              <q-tooltip>Checks failing</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.checks.warning > 0"
              name="fas fa-check-double"
              size="1.2em"
              :color="dash_warning_color"
            >
              <q-tooltip>Checks warning</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.checks.info > 0"
              name="fas fa-check-double"
              size="1.2em"
              :color="dash_info_color"
            >
              <q-tooltip>Checks info</q-tooltip>
            </q-icon>
            <q-icon
              v-else
              name="fas fa-check-double"
              size="1.2em"
              :color="dash_positive_color"
            >
              <q-tooltip>Checks passing</q-tooltip>
            </q-icon>
          </q-td>

          <q-td key="client_name" :props="props">
            <q-badge
              :color="entityBadgeColor(props.row.client_name)"
              text-color="white"
              class="text-weight-bold q-px-sm"
            >
              {{ props.row.client_name }}
              <q-tooltip>Empresa / Cliente: {{ props.row.client_name }}</q-tooltip>
            </q-badge>
          </q-td>
          <q-td key="site_name" :props="props">
            <q-badge
              outline
              :color="entityBadgeColor(props.row.site_name)"
              class="text-weight-bold q-px-sm"
            >
              {{ props.row.site_name }}
              <q-tooltip>Unidade / Filial: {{ props.row.site_name }}</q-tooltip>
            </q-badge>
          </q-td>
          <q-td key="hostname" :props="props">
            <div class="row no-wrap items-center" style="gap: 4px">
              <span>{{ props.row.hostname }}</span>
              <q-badge
                v-if="props.row.mesh_pause_mode === 'permanent' || props.row.mesh_pause_mode === 'temporary'"
                :color="props.row.mesh_pause_mode === 'permanent' ? 'deep-orange-8' : 'amber-9'"
                text-color="white"
                class="cursor-pointer row no-wrap items-center"
                style="font-size: 10px; padding: 2px 6px; gap: 3px"
                @click.stop="editMeshPauseNote(props.row)"
              >
                <q-icon
                  :name="props.row.mesh_pause_mode === 'permanent' ? 'account_balance' : 'pause_circle_outline'"
                  size="11px"
                />
                <span>{{ props.row.mesh_pause_mode === "permanent" ? "Mesh Desativado" : "Mesh Pausado" }}</span>
                <q-tooltip max-width="340px">
                  <b>{{
                    props.row.mesh_pause_mode === "permanent"
                      ? "Mesh Desativado Permanentemente (Modo Banco)"
                      : "Mesh Pausado Temporariamente (Modo Banco)"
                  }}</b><br />
                  <span v-if="props.row.mesh_pause_info?.note">
                    <b>Nota da TI:</b> {{ props.row.mesh_pause_info.note }}<br />
                  </span>
                  <span v-if="props.row.mesh_pause_info?.updated_by">
                    Por: {{ props.row.mesh_pause_info.updated_by }}<br />
                  </span>
                  <i>Clique aqui para adicionar ou editar a nota para a equipe.</i>
                </q-tooltip>
              </q-badge>
              <q-badge
                v-if="props.row.mesh_pause_mode === 'permanent' || props.row.mesh_pause_mode === 'temporary'"
                outline
                :color="props.row.mesh_pause_info?.note ? 'orange-4' : 'grey-5'"
                class="cursor-pointer row no-wrap items-center"
                style="font-size: 10px; padding: 1px 5px; gap: 3px; max-width: 190px"
                @click.stop="editMeshPauseNote(props.row)"
              >
                <q-icon name="edit_note" size="12px" />
                <span class="ellipsis">
                  {{ props.row.mesh_pause_info?.note || "+ Nota" }}
                </span>
                <q-tooltip max-width="340px">
                  {{
                    props.row.mesh_pause_info?.note
                      ? `Nota da equipe: ${props.row.mesh_pause_info.note} (clique para editar)`
                      : "Clique para adicionar uma nota de identificação para a equipe de TI"
                  }}
                </q-tooltip>
              </q-badge>
              <q-badge
                v-if="domainInfoFor(props.row.agent_id)?.part_of_domain === false"
                color="amber-9"
                text-color="white"
                class="q-ml-xs"
                style="font-size: 10px; padding: 2px 5px"
              >
                Fora do AD
                <q-tooltip>
                  Fora do Active Directory ({{ domainInfoFor(props.row.agent_id)?.domain || "WORKGROUP" }})
                </q-tooltip>
              </q-badge>
            </div>
          </q-td>
          <q-td key="quick_actions" :props="props">
            <div class="row no-wrap items-center q-gutter-x-xs">
              <q-btn
                dense
                flat
                round
                size="sm"
                :color="
                  props.row.mesh_pause_mode === 'permanent'
                    ? 'deep-orange-5'
                    : props.row.mesh_pause_mode === 'temporary'
                      ? 'amber-6'
                      : 'primary'
                "
                :icon="props.row.mesh_pause_mode === 'permanent' ? 'account_balance' : 'computer'"
                @click.stop="
                  agentRowSelected(props.row.agent_id, props.row.plat);
                  runTakeControl(props.row.agent_id);
                "
              >
                <q-tooltip max-width="320px">
                  <template v-if="props.row.mesh_pause_mode === 'permanent'">
                    <b>Mesh Desativado Permanentemente (Modo Banco)</b><br />
                    <span v-if="props.row.mesh_pause_info?.note">Nota: {{ props.row.mesh_pause_info.note }}<br /></span>
                    Clique para ver opções ou use Conectar RDP / Segundo Plano.
                  </template>
                  <template v-else-if="props.row.mesh_pause_mode === 'temporary'">
                    <b>Mesh Pausado Temporariamente</b> — clique para acordar Controle Remoto.
                  </template>
                  <template v-else>
                    {{ t("agentMenu.takeControl") }}
                  </template>
                </q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="sm"
                color="teal-5"
                icon="terminal"
                @click.stop="
                  agentRowSelected(props.row.agent_id, props.row.plat);
                  runRemoteBackground(props.row.agent_id, props.row.plat);
                "
              >
                <q-tooltip>{{ t("agentMenu.remoteBackground") }}</q-tooltip>
              </q-btn>
              <q-btn
                v-if="props.row.plat === 'windows'"
                dense
                flat
                round
                size="sm"
                color="indigo-4"
                icon="desktop_windows"
                @click.stop="
                  agentRowSelected(props.row.agent_id, props.row.plat);
                  quickConnectRDP(props.row);
                "
              >
                <q-tooltip>Conectar RDP (.rdp)</q-tooltip>
              </q-btn>
            </div>
          </q-td>
          <q-td key="description" :props="props">{{
            props.row.description
          }}</q-td>
          <q-td key="user" :props="props">
            <span class="text-italic" v-if="props.row.italic">{{
              props.row.logged_username
            }}</span>
            <span v-else>{{ props.row.logged_username }}</span>
          </q-td>
          <q-td :props="props" key="patchespending">
            <q-icon
              v-if="props.row.has_patches_pending"
              name="verified_user"
              size="1.5em"
              color="primary"
            >
              <q-tooltip>Patches Pending</q-tooltip>
            </q-icon>
          </q-td>
          <q-td :props="props" key="pendingactions">
            <q-icon
              v-if="props.row.pending_actions_count > 0"
              @click="showPendingActionsModal(props.row)"
              name="far fa-clock"
              size="1.4em"
              :color="dash_warning_color"
              class="cursor-pointer"
            >
              <q-tooltip
                >Pending Action Count:
                {{ props.row.pending_actions_count }}</q-tooltip
              >
            </q-icon>
          </q-td>
          <!-- needs reboot -->
          <q-td key="needsreboot">
            <q-icon
              v-if="props.row.needs_reboot"
              name="fas fa-power-off"
              color="primary"
            >
              <q-tooltip>Reboot required</q-tooltip>
            </q-icon>
          </q-td>
          <q-td key="agentstatus">
            <q-icon
              v-if="props.row.status === 'overdue'"
              name="fas fa-signal"
              size="1.2em"
              :color="dash_negative_color"
            >
              <q-tooltip>Agent overdue</q-tooltip>
            </q-icon>
            <q-icon
              v-else-if="props.row.status === 'offline'"
              name="fas fa-signal"
              size="1.2em"
              :color="dash_warning_color"
            >
              <q-tooltip>Agent offline</q-tooltip>
            </q-icon>
            <q-icon
              v-else
              name="fas fa-signal"
              size="1.2em"
              :color="dash_positive_color"
            >
              <q-tooltip>Agent online</q-tooltip>
            </q-icon>
          </q-td>
          <q-td key="last_seen" :props="props">{{
            formatDate(props.row.last_seen)
          }}</q-td>
          <q-td key="boot_time" :props="props">{{
            bootTime(props.row.boot_time)
          }}</q-td>
        </q-tr>
      </template>
    </q-table>
  </div>
</template>

<script>
import mixins from "@/mixins/mixins";
import { mapState } from "vuex";
import { date } from "quasar";
import EditAgent from "@/components/modals/agents/EditAgent.vue";
import PendingActions from "@/components/logs/PendingActions.vue";
import AgentActionMenu from "@/components/agents/AgentActionMenu.vue";
import { runURLAction } from "@/api/core";
import { runTakeControl, runRemoteBackground, fetchAgent } from "@/api/agents";
import {
  fleetDomainMap,
  manageAgentRDP,
  downloadNativeRDPFile,
  resolveFirstReachableHost,
  getEntityBadgeColor,
  updateAgentMeshPauseNote,
} from "@/api/enhanced";
import { notifySuccess, notifyError, notifyWarning } from "@/utils/notify";
import { t } from "@/i18n";
import { capitalize } from "@vue/shared";

export default {
  name: "AgentTable",
  components: {
    AgentActionMenu,
  },
  props: ["agents", "columns", "search", "visibleColumns"],
  inject: ["refreshDashboard"],
  mixins: [mixins],
  data() {
    return {
      pagination: {
        rowsPerPage: 0,
        sortBy: "hostname",
        descending: false,
      },
      dashboard_overdue_text: "Show a dashboard alert when agent is overdue",
      email_overdue_text: "Send an email alert when agent is overdue",
      sms_overdue_text: "Send a SMS alert when agent is overdue",
    };
  },
  methods: {
    t,
    runTakeControl,
    runRemoteBackground,
    async quickConnectRDP(row) {
      let rdpConfirmed = false;
      try {
        await manageAgentRDP(row.agent_id, "enable_rdp", false);
        rdpConfirmed = true;
      } catch (e) {
        rdpConfirmed = false;
      }
      let targetHost = resolveFirstReachableHost(
        row.local_ips || row.local_ip,
        "",
        "",
      );
      if (!targetHost) {
        try {
          const detail = await fetchAgent(row.agent_id);
          targetHost = resolveFirstReachableHost(
            detail?.local_ips || detail?.local_ip,
            row.hostname,
            detail?.public_ip,
          );
        } catch (e) {
          targetHost = row.hostname;
        }
      }
      if (!targetHost) {
        targetHost = row.hostname;
      }
      downloadNativeRDPFile(row.hostname, targetHost, 3389);
      if (rdpConfirmed) {
        notifySuccess(`Conexão RDP (${targetHost}) habilitada e arquivo ${row.hostname}.rdp baixado!`);
      } else {
        notifyWarning(
          `Agente não respondeu via NATS para habilitar o TermService; arquivo ${row.hostname}.rdp baixado com IP ${targetHost}.`,
        );
      }
    },
    domainInfoFor(agent_id) {
      const map = fleetDomainMap.value || {};
      return map[agent_id] || null;
    },
    editMeshPauseNote(row) {
      const existingNote = row?.mesh_pause_info?.note || "";
      this.$q
        .dialog({
          title: `Nota de Mesh Desativado — ${row.hostname}`,
          message:
            "Informe o motivo / orientação para que toda a equipe de TI identifique facilmente este computador:",
          prompt: {
            model: existingNote,
            type: "text",
            isValid: () => true,
          },
          cancel: { label: "Cancelar", flat: true },
          ok: { label: "Salvar Nota", color: "deep-orange-7", unelevated: true },
          persistent: true,
        })
        .onOk(async (text) => {
          try {
            const res = await updateAgentMeshPauseNote(
              row.agent_id,
              String(text || "").trim(),
              row.mesh_pause_mode === "temporary" ? "temporary" : "permanent",
            );
            notifySuccess(res.message);
            this.$store.commit("setRefreshSummaryTab", true);
            this.refreshDashboard();
          } catch (e) {
            notifyError(e?.response?.data || "Falha ao salvar nota de Mesh Desativado.");
          }
        });
    },
    entityBadgeColor(name) {
      return getEntityBadgeColor(name);
    },
    filterTable(rows, terms, cols, cellValue) {
      const hiddenFields = [
        "version",
        "operating_system",
        "public_ip",
        "cpu_model",
        "graphics",
        "local_ips",
        "make_model",
        "physical_disks",
        "custom_fields",
        "serial_number",
      ];
      // quasar filter only does visible columns so this is a hack to add hidden columns we want to filter
      // originally I was modifying cols directly but this led to phantom colum so doing it this way now
      // https://github.com/amidaware/tacticalrmm/issues/1264
      const allColumns = [...cols, ...hiddenFields.map((field) => ({ field }))];

      const lowerTerms = terms ? terms.toLowerCase() : "";
      let advancedFilter = false;
      let availability = null;
      let platformFilter = null;
      let checks = false;
      let patches = false;
      let actions = false;
      let reboot = false;
      let maintenance = false;
      let meshDisabled = false;
      let outsideAd = false;
      let inAd = false;
      const searchWords = [];

      const params = lowerTerms.trim().split(/\s+/).filter(Boolean);
      // parse search text and set variables
      params.forEach((param) => {
        if (param.startsWith("is:")) {
          advancedFilter = true;
          const filter = param.slice(3);
          if (filter === "patchespending") patches = true;
          else if (filter === "actionspending") actions = true;
          else if (filter === "checksfailing") checks = true;
          else if (filter === "rebootneeded") reboot = true;
          else if (filter === "maintenance") maintenance = true;
          else if (filter === "meshdisabled") meshDisabled = true;
          else if (filter === "outsidead") outsideAd = true;
          else if (filter === "inad") inAd = true;
          else if (filter === "windows" || filter === "linux" || filter === "darwin")
            platformFilter = filter;
          else if (
            filter === "online" ||
            filter === "offline" ||
            filter === "expired" ||
            filter === "overdue" ||
            filter === "disconnected"
          )
            availability = filter;
        } else {
          searchWords.push(param);
        }
      });

      return rows.filter((row) => {
        if (advancedFilter) {
          if (checks && !row.checks.has_failing_checks) return false;
          if (patches && !row.has_patches_pending) return false;
          if (actions && row.pending_actions_count === 0) return false;
          if (reboot && !row.needs_reboot) return false;
          if (maintenance && !row.maintenance_mode) return false;
          if (meshDisabled && row.mesh_pause_mode !== "permanent" && row.mesh_pause_mode !== "temporary")
            return false;
          if (platformFilter && row.plat !== platformFilter) return false;
          if (outsideAd) {
            const info = this.domainInfoFor(row.agent_id);
            if (!info || info.part_of_domain !== false) return false;
          }
          if (inAd) {
            const info = this.domainInfoFor(row.agent_id);
            if (!info || info.part_of_domain !== true) return false;
          }
          if (availability === "online" && row.status !== "online")
            return false;
          else if (availability === "offline" && row.status !== "offline")
            return false;
          else if (availability === "overdue" && row.status !== "overdue")
            return false;
          else if (availability === "disconnected" && row.status === "online")
            return false;
          else if (availability === "expired") {
            let now = new Date();
            let last_seen = new Date(row.last_seen);
            let diff = date.getDateDiff(now, last_seen, "days");
            if (diff < 30) return false;
          }
        }

        if (searchWords.length === 0) return true;

        // Multi-word text filter: every word must match at least one column or Mesh pause note
        const meshNoteHaystack = `${row.mesh_pause_mode || ""} ${row.mesh_pause_info?.note || ""}`.toLowerCase();
        return searchWords.every(
          (word) =>
            meshNoteHaystack.indexOf(word) !== -1 ||
            allColumns.some((col) => {
              let valObj = cellValue(col, row);
              if (Array.isArray(valObj)) {
                valObj = valObj.map((item) => (item.value ? item.value : item));
              }
              const val = valObj + "";
              const haystack =
                val === "undefined" || val === "null" ? "" : val.toLowerCase();
              return haystack.indexOf(word) !== -1;
            }),
        );
      });
    },
    rowDoubleClicked(agent_id, agentPlatform) {
      this.$store.commit("setActiveRow", agent_id);
      this.$q.loading.show();
      // give time for store to change active row
      setTimeout(() => {
        this.$q.loading.hide();
        switch (this.agentDblClickAction) {
          case "editagent":
            this.showEditAgent(agent_id);
            break;
          case "takecontrol":
            runTakeControl(agent_id);
            break;
          case "remotebg":
            runRemoteBackground(agent_id, agentPlatform);
            break;
          case "urlaction":
            runURLAction({ agent_id: agent_id, action: this.agentUrlAction });
            break;
        }
      }, 500);
    },
    showPendingActionsModal(agent) {
      this.$q.dialog({
        component: PendingActions,
        componentProps: {
          agent: agent,
        },
      });
    },
    agentRowSelected(agent_id, agentPlatform) {
      this.$store.commit("setActiveRow", agent_id);
      this.$store.commit("setAgentPlatform", agentPlatform);
    },
    overdueAlert(category, agent, alert_action) {
      let db_field = "";
      if (category === "email") db_field = "overdue_email_alert";
      else if (category === "text") db_field = "overdue_text_alert";
      else if (category === "dashboard") db_field = "overdue_dashboard_alert";

      const action = !alert_action ? "enabled" : "disabled";
      const data = {
        [db_field]: !alert_action,
      };
      const alertColor = !alert_action
        ? this.dash_positive_color
        : this.dash_info_color;
      this.$axios.put(`/agents/${agent.agent_id}/`, data).then(() => {
        this.$q.notify({
          color: alertColor,
          textColor: "black",
          icon: "fas fa-check-circle",
          message: `${capitalize(category)} alerts will now be ${action} when ${
            agent.hostname
          } is overdue.`,
          timeout: 5000,
        });
      });
    },
    agentClass(status) {
      if (status === "offline") {
        return "agent-offline";
      } else if (status === "overdue") {
        return "agent-overdue";
      } else {
        return "agent-normal";
      }
    },
    rowSelectedClass(agent_id) {
      if (agent_id === this.selectedRow) {
        return this.$q.dark.isActive ? "highlight-dark" : "highlight";
      } else {
        return "";
      }
    },
    showEditAgent(agent_id) {
      this.$q
        .dialog({
          component: EditAgent,
          componentProps: {
            agent_id: agent_id,
          },
        })
        .onOk(() => {
          this.refreshDashboard();
          this.$store.commit("setRefreshSummaryTab", true);
        });
    },
  },
  computed: {
    ...mapState([
      "tableHeight",
      "dash_info_color",
      "dash_positive_color",
      "dash_negative_color",
      "dash_warning_color",
    ]),
    agentDblClickAction() {
      return this.$store.state.agentDblClickAction;
    },
    agentUrlAction() {
      return this.$store.state.agentUrlAction;
    },
    selectedRow() {
      return this.$store.state.selectedRow;
    },
    agentTableLoading() {
      return this.$store.state.agentTableLoading;
    },
    formatDate() {
      return this.$store.getters.formatDate;
    },
  },
};
</script>
