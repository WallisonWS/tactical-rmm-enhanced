<template>
  <q-layout view="hHh lpR fFf">
    <q-header elevated class="bg-grey-9 text-white">
      <q-banner
        v-if="needRefresh"
        inline-actions
        class="bg-red text-white text-center"
      >
        You are viewing an outdated version of this page.
        <q-btn
          color="dark"
          icon="refresh"
          label="Refresh"
          @click="$store.dispatch('reload')"
        />
      </q-banner>
      <q-banner
        v-if="!hosted && tokenExpired"
        inline-actions
        class="bg-yellow text-black text-center"
      >
        <q-icon size="xl" name="warning" />
        <span
          ><br />Your license is currently inactive, usually due to a payment
          issue.<br /><br />To restore access, please update your payment
          method.<br /><br />
          If you’ve intentionally cancelled your sponsorship, you can remove
          your license key to stop seeing this message.<br /><br />
          If you need help, please contact our support team at
          <a
            href="https://support.amidaware.com"
            target="_blank"
            rel="noopener"
            class="text-primary"
            >https://support.amidaware.com</a
          ><br /><br
        /></span>
        <q-btn
          color="dark"
          icon="refresh"
          label="Refresh"
          @click="$store.dispatch('reload')"
        />
      </q-banner>
      <q-toolbar style="min-height: 44px; padding: 0 8px">
        <q-btn
          dense
          flat
          @click="$store.dispatch('refreshDashboard')"
          icon="refresh"
          v-if="$route.name === 'Dashboard'"
        />
        <q-btn
          v-else
          dense
          flat
          @click="$router.push({ name: 'Dashboard' })"
          icon="dashboard"
        >
          <q-tooltip>{{ t("nav.backToDashboard") }}</q-tooltip>
        </q-btn>
        <q-toolbar-title class="ellipsis" style="min-width: 0; font-size: 16px">
          Suporte CRD<span class="text-overline q-ml-xs"
            >v{{ currentTRMMVersion }}</span
          >
          <!-- update check -->
          <q-chip
            v-if="updateAvailable"
            class="text-overline q-ml-sm"
            :color="dash_warning_color"
            icon="update"
            dense
            ><a :href="latestReleaseURL" target="_blank"
              >v{{ latestTRMMVersion }} available</a
            ></q-chip
          >
          <!-- cert expiring soon check -->
          <q-chip
            v-if="daysUntilCertExpires <= 15"
            dense
            :color="dash_negative_color"
            text-color="black"
            icon="warning"
            >SSL certificate expires in {{ daysUntilCertExpires }} days</q-chip
          >
        </q-toolbar-title>
        <!-- Theme & Color Palette Switcher -->
        <ThemePaletteSwitcher />
        <!-- Language Switcher Icon (Português / English / Español) -->
        <LanguageSwitcher />
        <!-- temp dark mode toggle -->
        <q-toggle
          v-model="darkMode"
          dense
          class="q-mr-sm"
          checked-icon="nights_stay"
          unchecked-icon="wb_sunny"
          color="primary"
        >
          <q-tooltip :delay="350">Alternar Modo Escuro / Claro</q-tooltip>
        </q-toggle>
        <!-- Central CLI & Web Terminal button -->
        <q-btn
          dense
          flat
          no-caps
          icon="terminal"
          label="CLI"
          @click="openWebTerm"
          class="q-mr-sm q-px-sm"
          style="border-radius: 7px; border: 1px solid rgba(255, 255, 255, 0.18); background: rgba(255, 255, 255, 0.07); font-size: 12px; font-weight: 600"
        >
          <q-tooltip :delay="350">Central CLI da Frota &amp; Terminal do Servidor</q-tooltip>
        </q-btn>
        <!-- Devices Chip -->
        <q-chip dense class="cursor-pointer q-mr-xs" data-no-translate="true">
          <q-avatar size="24px" icon="devices" color="primary" />
          <q-tooltip :delay="600" anchor="top middle" self="top middle"
            >{{ t("nav.agentCount") }}</q-tooltip
          >
          <span data-no-translate="true">{{ serverCount + workstationCount }}</span>
          <q-menu>
            <q-list dense data-no-translate="true">
              <q-item-label header>{{ t("nav.servers") }}</q-item-label>
              <q-item>
                <q-item-section avatar>
                  <q-icon name="dns" size="sm" color="primary" />
                </q-item-section>

                <q-item-section no-wrap>
                  <q-item-label>{{ t("nav.total") }}: {{ serverCount }}</q-item-label>
                </q-item-section>
              </q-item>
              <q-item>
                <q-item-section avatar>
                  <q-icon
                    name="power_off"
                    size="sm"
                    :color="dash_negative_color"
                  />
                </q-item-section>

                <q-item-section no-wrap>
                  <q-item-label>{{ t("nav.offline") }}: {{ serverOfflineCount }}</q-item-label>
                </q-item-section>
              </q-item>
              <q-item-label header>{{ t("nav.workstations") }}</q-item-label>
              <q-item>
                <q-item-section avatar>
                  <q-icon name="computer" size="sm" color="primary" />
                </q-item-section>

                <q-item-section no-wrap>
                  <q-item-label>{{ t("nav.total") }}: {{ workstationCount }}</q-item-label>
                </q-item-section>
              </q-item>
              <q-item>
                <q-item-section avatar>
                  <q-icon
                    name="power_off"
                    size="sm"
                    :color="dash_negative_color"
                  />
                </q-item-section>

                <q-item-section no-wrap>
                  <q-item-label
                    >{{ t("nav.offline") }}: {{ workstationOfflineCount }}</q-item-label
                  >
                </q-item-section>
              </q-item>
            </q-list>
          </q-menu>
        </q-chip>

        <AlertsIcon />

        <q-btn-dropdown flat dense no-caps stretch class="q-px-xs" :label="displayName || ''">
          <q-list>
            <q-item
              clickable
              v-ripple
              @click="showUserPreferences"
              v-close-popup
            >
              <q-item-section>
                <q-item-label>{{ t("nav.preferences") }}</q-item-label>
              </q-item-section>
            </q-item>
            <q-item clickable>
              <q-item-section>{{ t("nav.account") }}</q-item-section>
              <q-item-section side>
                <q-icon name="keyboard_arrow_right" />
              </q-item-section>

              <q-menu anchor="top end" self="top start">
                <q-list>
                  <q-item
                    clickable
                    v-ripple
                    @click="resetPassword"
                    v-close-popup
                  >
                    <q-item-section>
                      <q-item-label>{{ t("nav.resetPassword") }}</q-item-label>
                    </q-item-section>
                  </q-item>
                  <q-item clickable v-ripple @click="reset2FA" v-close-popup>
                    <q-item-section>
                      <q-item-label>{{ t("nav.reset2fa") }}</q-item-label>
                    </q-item-section>
                  </q-item>
                </q-list>
              </q-menu>
            </q-item>
            <q-item to="/expired" exact>
              <q-item-section>
                <q-item-label>{{ t("nav.logout") }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>
        </q-btn-dropdown>
      </q-toolbar>
    </q-header>
    <q-page-container>
      <router-view />
    </q-page-container>
    <q-dialog v-model="showFleetCLIModal">
      <FleetServerCLIModal @close="showFleetCLIModal = false" />
    </q-dialog>
  </q-layout>
</template>
<script setup lang="ts">
// composition imports
import { computed, onMounted, onBeforeUnmount, ref } from "vue";
import { useQuasar } from "quasar";
import { useStore } from "vuex";
import { useDashboardStore } from "@/stores/dashboard";
import { useAuthStore } from "@/stores/auth";
import { storeToRefs } from "pinia";
import { resetTwoFactor } from "@/api/accounts";
import { notifySuccess } from "@/utils/notify";
import { useI18n } from "@/i18n";
import axios from "axios";

// ui imports
import AlertsIcon from "@/components/AlertsIcon.vue";
import LanguageSwitcher from "@/components/LanguageSwitcher.vue";
import ThemePaletteSwitcher from "@/components/ThemePaletteSwitcher.vue";
import FleetServerCLIModal from "@/components/modals/core/FleetServerCLIModal.vue";
import UserPreferences from "@/components/modals/coresettings/UserPreferences.vue";
import ResetPass from "@/components/accounts/ResetPass.vue";
import { initSavedThemePalette, toggleLightDarkWithPalette } from "@/utils/themePalettes";

const { t } = useI18n();
const store = useStore();
const $q = useQuasar();
const showFleetCLIModal = ref(false);

const {
  serverCount,
  serverOfflineCount,
  workstationCount,
  workstationOfflineCount,
  daysUntilCertExpires,
} = storeToRefs(useDashboardStore());

const { displayName } = storeToRefs(useAuthStore());

const darkMode = computed({
  get: () => {
    return $q.dark.isActive;
  },
  set: (value) => {
    axios.patch("/accounts/users/ui/", { dark_mode: value });
    toggleLightDarkWithPalette(value);
  },
});

const currentTRMMVersion = computed(() => store.state.currentTRMMVersion);
const latestTRMMVersion = computed(() => store.state.latestTRMMVersion);
const needRefresh = computed(() => store.state.needrefresh);
const hosted = computed(() => store.state.hosted);
const tokenExpired = computed(() => store.state.tokenExpired);
const dash_warning_color = computed(() => store.state.dash_warning_color);
const dash_negative_color = computed(() => store.state.dash_negative_color);

const latestReleaseURL = computed(() => {
  return latestTRMMVersion.value
    ? `https://github.com/amidaware/tacticalrmm/releases/tag/v${latestTRMMVersion.value}`
    : "";
});

function showUserPreferences() {
  $q.dialog({
    component: UserPreferences,
  }).onOk(() => store.dispatch("getDashInfo"));
}

function resetPassword() {
  $q.dialog({
    component: ResetPass,
  });
}

function reset2FA() {
  $q.dialog({
    title: "Reset 2FA",
    message: "Are you sure you would like to reset your 2FA token?",
    cancel: true,
    persistent: true,
  }).onOk(async () => {
    try {
      const ret = await resetTwoFactor();
      notifySuccess(ret, 3000);
    } catch {}
  });
}

async function openWebTerm() {
  showFleetCLIModal.value = true;
}

const updateAvailable = computed(() => {
  if (
    latestTRMMVersion.value === "error" ||
    hosted.value ||
    currentTRMMVersion.value?.includes("-dev")
  )
    return false;
  return currentTRMMVersion.value !== latestTRMMVersion.value;
});

const poll = ref(null);

function livePoll() {
  poll.value = setInterval(
    () => {
      if (typeof document !== "undefined" && document.hidden) return;
      store.dispatch("checkVer");
      store.dispatch("getDashInfo", false);
    },
    60 * 4 * 1000,
  );
}

onMounted(() => {
  initSavedThemePalette();
  store.dispatch("getDashInfo");
  store.dispatch("checkVer");
  livePoll();
});

onBeforeUnmount(() => {
  clearInterval(poll.value);
});
</script>
