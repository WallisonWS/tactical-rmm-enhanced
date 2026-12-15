import { createStore } from "vuex";
import { Screen, LoadingBar } from "quasar";
import axios from "axios";
import { formatDate } from "@/utils/format";
import { useDashboardStore } from "@/stores/dashboard";
import { syncDarkModeWithSavedPalette } from "@/utils/themePalettes";

let _loadAgentsSeq = 0;
let _initialTreeAutoSelected = false;
const DEFAULT_TREE_STORAGE_KEY = "trmm_default_tree";

function findNodeInTree(tree, rawKey) {
  if (!rawKey || !Array.isArray(tree)) return null;
  for (const clientNode of tree) {
    if (clientNode.raw === rawKey) return clientNode;
    if (Array.isArray(clientNode.children)) {
      for (const siteNode of clientNode.children) {
        if (siteNode.raw === rawKey) return siteNode;
      }
    }
  }
  return null;
}

function pickPrimaryClientNode(tree) {
  if (!Array.isArray(tree) || tree.length === 0) return null;
  const ranked = [...tree].sort((a, b) => {
    const countA = Number(a?.client?.agent_count || 0);
    const countB = Number(b?.client?.agent_count || 0);
    if (countB !== countA) return countB - countA;
    return String(a?.label || "").localeCompare(String(b?.label || ""));
  });
  return ranked[0] || null;
}

export default function () {
  const Store = new createStore({
    state() {
      return {
        tree: [],
        agents: [],
        treeReady: false,
        selectedTree: "",
        selectedRow: null,
        agentPlatform: "windows",
        agentTableLoading: false,
        needrefresh: false,
        tokenExpired: false,
        refreshSummaryTab: false,
        tableHeight: "300px",
        tabHeight: "300px",
        showCommunityScripts: false,
        agentDblClickAction: "",
        agentUrlAction: null,
        defaultAgentTblTab: null,
        clientTreeSort: "alphafail",
        clientTreeSplitter: 15,
        showKpiBar: false,
        noCodeSign: false,
        hosted: false,
        clearSearchWhenSwitching: false,
        currentTRMMVersion: null,
        latestTRMMVersion: null,
        dateFormat: "MMM-DD-YYYY - HH:mm",
        openAIIntegrationEnabled: false,
        dash_info_color: "info",
        dash_positive_color: "positive",
        dash_negative_color: "negative",
        dash_warning_color: "warning",
        run_cmd_placeholder_text: {
          cmd: "rmdir /S /Q C:\\Windows\\System32",
          powershell: "Remove-Item -Recurse -Force C:\\Windows\\System32",
          shell: "rm -rf --no-preserve-root /",
        },
        server_scripts_enabled: true,
        web_terminal_enabled: true,
        sso_enabled: false,
        block_local_user_logon: false,
      };
    },
    getters: {
      clientTreeSplitterModel(state) {
        return state.clientTreeSplitter;
      },
      selectedAgentId(state) {
        return state.selectedRow;
      },
      showCommunityScripts(state) {
        return state.showCommunityScripts;
      },
      allClientsSelected(state) {
        return !state.selectedTree;
      },
      formatDate: (state) => (date) => {
        if (!state.dateFormat) return formatDate(date);
        else return formatDate(date, state.dateFormat);
      },
    },
    mutations: {
      AGENT_TABLE_LOADING(state, visible) {
        state.agentTableLoading = visible;
      },
      setActiveRow(state, agent_id) {
        state.selectedRow = agent_id;
      },
      setAgentPlatform(state, agentPlatform) {
        state.agentPlatform = agentPlatform;
      },
      loadTree(state, treebar) {
        state.tree = treebar;
        state.treeReady = true;
      },
      destroySubTable(state) {
        state.selectedRow = null;
      },
      SET_REFRESH_NEEDED(state, action) {
        state.needrefresh = action;
      },
      SET_TOKEN_EXPIRED(state, action) {
        state.tokenExpired = action;
      },
      SET_SPLITTER(state, val) {
        // top toolbar is 44px. Filebar is 30px and agent filter + pagination bars are 74px
        const kpiOffset = state.showKpiBar ? 92 : 0;
        const availTable = Math.max(180, Screen.height - 44 - 30 - 74 - kpiOffset - val);
        state.tableHeight = `${availTable}px`;

        // q-tabs + separator + borders are ~42px
        state.tabHeight = `${Math.max(40, val - 42)}px`;
      },
      SET_SHOW_KPI_BAR(state, val) {
        state.showKpiBar = val;
      },
      SET_CLIENT_SPLITTER(state, val) {
        state.clientTreeSplitter = val;
      },
      setShowCommunityScripts(state, show) {
        state.showCommunityScripts = show;
      },
      SET_AGENT_DBLCLICK_ACTION(state, action) {
        state.agentDblClickAction = action;
      },
      SET_URL_ACTION(state, action) {
        state.agentUrlAction = action;
      },
      SET_DEFAULT_AGENT_TBL_TAB(state, tab) {
        state.defaultAgentTblTab = tab;
      },
      SET_CLIENT_TREE_SORT(state, val) {
        state.clientTreeSort = val;
      },
      SET_HOSTED(state, val) {
        state.hosted = val;
      },
      setClearSearchWhenSwitching(state, val) {
        state.clearSearchWhenSwitching = val;
      },
      setLatestTRMMVersion(state, val) {
        state.latestTRMMVersion = val;
      },
      setCurrentTRMMVersion(state, val) {
        state.currentTRMMVersion = val;
      },
      setAgents(state, agents) {
        state.agents = agents;
      },
      setRefreshSummaryTab(state, val) {
        state.refreshSummaryTab = val;
      },
      setSelectedTree(state, val) {
        state.selectedTree = val ? String(val) : "";
      },
      setDateFormat(state, val) {
        state.dateFormat = val;
      },
      setOpenAIIntegrationStatus(state, val) {
        state.openAIIntegrationEnabled = val;
      },
      setDashInfoColor(state, val) {
        state.dash_info_color = val;
      },
      setDashPositiveColor(state, val) {
        state.dash_positive_color = val;
      },
      setDashNegativeColor(state, val) {
        state.dash_negative_color = val;
      },
      setDashWarningColor(state, val) {
        state.dash_warning_color = val;
      },
      setRunCmdPlaceholders(state, obj) {
        state.run_cmd_placeholder_text = obj;
      },
      setServerScriptsEnabled(state, obj) {
        state.server_scripts_enabled = obj;
      },
      setWebTerminalEnabled(state, obj) {
        state.web_terminal_enabled = obj;
      },
      setSSOEnabled(state, obj) {
        state.sso_enabled = obj;
      },
      setBlockLocalUserLogon(state, obj) {
        state.block_local_user_logon = obj;
      },
    },
    actions: {
      setClientTreeSplitter(context, val) {
        axios
          .patch("/accounts/users/ui/", {
            client_tree_splitter: Math.trunc(val),
          })
          .then(() => {
            context.commit("SET_CLIENT_SPLITTER", val);
          });
      },
      setShowCommunityScripts(context, data) {
        axios
          .patch("/accounts/users/ui/", { show_community_scripts: data })
          .then(() => {
            context.commit("setShowCommunityScripts", data);
          });
      },
      refreshDashboard({ state, commit, dispatch }, clearTreeSelected = false) {
        if (clearTreeSelected) {
          _initialTreeAutoSelected = true;
          commit("setSelectedTree", "");
          commit("destroySubTable");
        } else if (!state.selectedTree) {
          commit("setSelectedTree", "");
        }

        dispatch("getDashInfo", false);
        dispatch("loadAgents");
        dispatch("loadTree");
      },
      async loadAgents({ state, commit }, options = {}) {
        const silent = Boolean(options && options.silent);
        // On initial boot, wait for loadTree to select the primary unit so we never flash all clients first
        if (!_initialTreeAutoSelected && !state.treeReady && !state.selectedTree) {
          return;
        }
        const seq = ++_loadAgentsSeq;
        if (!silent) {
          commit("AGENT_TABLE_LOADING", true);
        }

        let localParams = null;
        if (state.defaultAgentTblTab && state.defaultAgentTblTab !== "mixed") {
          if (localParams)
            localParams += `&monitoring_type=${state.defaultAgentTblTab}`;
          else localParams = `?monitoring_type=${state.defaultAgentTblTab}`;
        }

        if (state.selectedTree.includes("Client")) {
          if (localParams)
            localParams += `&client=${state.selectedTree.split("|")[1]}`;
          else localParams = `?client=${state.selectedTree.split("|")[1]}`;
        } else if (state.selectedTree.includes("Site")) {
          if (localParams)
            localParams += `&site=${state.selectedTree.split("|")[1]}`;
          else localParams = `?site=${state.selectedTree.split("|")[1]}`;
        }
        try {
          const { data } = await axios.get(
            `/agents/${localParams ? localParams : ""}`,
          );
          if (seq === _loadAgentsSeq) {
            commit("setAgents", data);
          }
        } catch (e) {
          console.error(e);
        }

        if (!silent && seq === _loadAgentsSeq) {
          commit("AGENT_TABLE_LOADING", false);
        }
      },
      async getDashInfo({ commit }, edited = true) {
        const { data } = await axios.get("/core/dashinfo/");
        commit("setDashInfoColor", data.dash_info_color);
        commit("setDashPositiveColor", data.dash_positive_color);
        commit("setDashNegativeColor", data.dash_negative_color);
        commit("setDashWarningColor", data.dash_warning_color);
        if (edited) {
          LoadingBar.setDefaults({ color: data.loading_bar_color });
          commit(
            "setClearSearchWhenSwitching",
            data.clear_search_when_switching,
          );
          commit("SET_DEFAULT_AGENT_TBL_TAB", data.default_agent_tbl_tab);
          commit("SET_CLIENT_TREE_SORT", data.client_tree_sort);
          commit("SET_CLIENT_SPLITTER", data.client_tree_splitter);
        }
        syncDarkModeWithSavedPalette(data.dark_mode);
        try {
          useDashboardStore().setAgentCounts(data);
        } catch (e) {
          // Ignore if called before Pinia is ready
        }
        commit("setCurrentTRMMVersion", data.trmm_version);
        commit("setLatestTRMMVersion", data.latest_trmm_ver);
        commit("SET_AGENT_DBLCLICK_ACTION", data.dbl_click_action);
        commit("SET_URL_ACTION", data.url_action);
        commit("setShowCommunityScripts", data.show_community_scripts);
        commit("SET_HOSTED", data.hosted);
        commit("SET_TOKEN_EXPIRED", data.token_is_expired);
        commit("setOpenAIIntegrationStatus", data.open_ai_integration_enabled);
        commit("setRunCmdPlaceholders", data.run_cmd_placeholder_text);
        commit("setServerScriptsEnabled", data.server_scripts_enabled);
        commit("setWebTerminalEnabled", data.web_terminal_enabled);
        commit("setBlockLocalUserLogon", data.block_local_user_logon);

        if (data?.date_format !== "") commit("setDateFormat", data.date_format);
        else commit("setDateFormat", data.default_date_format);
      },
      loadTree({ commit, dispatch, state }) {
        axios
          .get("/clients/")
          .then((r) => {
            if (r.data.length === 0) {
              this.$router.push({ name: "InitialSetup" });
            }

            let output = [];
            for (let client of r.data) {
              let childSites = [];
              for (let site of client.sites) {
                let siteNode = {
                  label: site.name,
                  id: site.id,
                  raw: `Site|${site.id}`,
                  header: "generic",
                  icon: "apartment",
                  selectable: true,
                  site: site,
                };

                if (site.maintenance_mode) {
                  siteNode["color"] = "green";
                } else if (site.failing_checks.error) {
                  siteNode["color"] = "negative";
                } else if (site.failing_checks.warning) {
                  siteNode["color"] = "warning";
                }

                childSites.push(siteNode);
              }

              let clientNode = {
                label: client.name,
                id: client.id,
                raw: `Client|${client.id}`,
                header: "root",
                icon: "business",
                children: childSites,
                client: client,
              };

              if (client.maintenance_mode) clientNode["color"] = "green";
              else if (client.failing_checks.error) {
                clientNode["color"] = "negative";
              } else if (client.failing_checks.warning) {
                clientNode["color"] = "warning";
              }

              output.push(clientNode);
            }

            const sorted = output.sort((a, b) =>
              a.label.localeCompare(b.label),
            );
            let finalTree = sorted;
            if (state.clientTreeSort === "alphafail") {
              // move failing clients to the top
              const failing = sorted.filter(
                (i) => i.color === "negative" || i.color === "warning",
              );
              const ok = sorted.filter(
                (i) => i.color !== "negative" && i.color !== "warning",
              );
              finalTree = [...failing, ...ok];
            }
            commit("loadTree", finalTree);

            // Auto-select pinned startup unit or primary unit (most agents) on initial entry
            if (!_initialTreeAutoSelected) {
              _initialTreeAutoSelected = true;
              if (!state.selectedTree && finalTree.length > 0) {
                let savedPref = "";
                try {
                  savedPref = String(localStorage.getItem(DEFAULT_TREE_STORAGE_KEY) || "").trim();
                } catch (e) {
                  savedPref = "";
                }

                if (savedPref === "ALL") {
                  dispatch("loadAgents");
                } else {
                  const pinnedNode = savedPref ? findNodeInTree(finalTree, savedPref) : null;
                  const targetNode = pinnedNode || pickPrimaryClientNode(finalTree);
                  if (targetNode && targetNode.raw) {
                    commit("setSelectedTree", targetNode.raw);
                  }
                  dispatch("loadAgents");
                }
              } else {
                dispatch("loadAgents");
              }
            } else if (state.selectedTree && finalTree.length > 0 && !findNodeInTree(finalTree, state.selectedTree)) {
              const fallbackNode = pickPrimaryClientNode(finalTree);
              commit("setSelectedTree", fallbackNode ? fallbackNode.raw : "");
              dispatch("loadAgents");
            }
          })
          .catch(() => {
            state.treeReady = true;
            if (!_initialTreeAutoSelected) {
              _initialTreeAutoSelected = true;
              dispatch("loadAgents");
            }
          });
      },
      checkVer(context) {
        axios.get("/core/version/").then((r) => {
          const version = r.data;

          if (localStorage.getItem("rmmver")) {
            if (localStorage.getItem("rmmver") === version) {
              return;
            } else {
              localStorage.setItem("rmmver", "0.0.1");
              context.commit("SET_REFRESH_NEEDED", true);
            }
          } else {
            localStorage.setItem("rmmver", version);
            return;
          }
        });
      },
      reload() {
        localStorage.removeItem("rmmver");
        location.reload();
      },
    },
  });

  return Store;
}
