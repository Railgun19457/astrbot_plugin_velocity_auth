<template>
  <v-app :theme="themeName">
    <v-main class="stats-page" :class="{ 'is-dark': isDark }">
      <div class="stats-shell">
        <header class="page-topbar">
          <div class="page-topbar__left">
            <nav class="plugin-tabs" role="tablist">
              <button
                v-for="item in navTabs"
                :key="item.value"
                type="button"
                role="tab"
                class="plugin-tab"
                :class="{ 'plugin-tab--active': tab === item.value }"
                :aria-selected="tab === item.value"
                @click="tab = item.value"
              >
                <v-icon :icon="item.icon" size="16" />
                <span>{{ item.label }}</span>
              </button>
            </nav>
          </div>

          <div class="page-topbar__right">
            <div
              v-if="serverOptions.length > 1"
              class="server-picker"
              :title="currentServer ? `${currentServer.name} @ ${currentServer.address}` : ''"
            >
              <span
                class="status-dot"
                :class="currentServer?.ready ? 'status-dot--ok' : 'status-dot--err'"
              />
              <select
                v-model="selectedServer"
                class="server-picker__select"
                aria-label="服务器"
              >
                <option
                  v-for="option in serverOptions"
                  :key="option.value"
                  :value="option.value"
                >
                  {{ option.title }}
                </option>
              </select>
              <svg class="server-picker__chevron" viewBox="0 0 16 16" aria-hidden="true">
                <path
                  d="M4.2 6.2 8 10l3.8-3.8"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.6"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
            </div>

            <span v-if="currentServer && serverOptions.length <= 1" class="status-pill">
              <span
                class="status-dot"
                :class="currentServer.ready ? 'status-dot--ok' : 'status-dot--err'"
              />
              <span>{{ currentServer.name }} @ {{ currentServer.address }}</span>
            </span>
            <span v-else-if="currentServer" class="status-pill status-pill--muted mono">
              {{ currentServer.address }}
            </span>

            <span
              v-if="currentServer && !currentServer.supports_admin"
              class="status-pill status-pill--warning"
            >
              只读
            </span>

            <span
              v-if="pluginState?.plugin_version"
              class="status-pill status-pill--muted"
            >
              v{{ pluginState.plugin_version }}
            </span>

            <button
              type="button"
              class="action-btn"
              :disabled="loadingState"
              @click="reloadAll"
            >
              <v-icon
                icon="$refresh"
                size="16"
                :class="{ 'spin-icon': loadingState }"
              />
              <span>{{ t("refresh", "刷新") }}</span>
            </button>
          </div>
        </header>

        <v-alert
          v-if="loadError"
          type="error"
          variant="tonal"
          density="comfortable"
          rounded="lg"
          closable
          class="mb-4"
          :text="loadError"
          @click:close="loadError = ''"
        />

        <v-alert
          v-if="pluginState && !pluginState.initialized"
          type="warning"
          variant="tonal"
          density="comfortable"
          rounded="lg"
          class="mb-4"
          text="尚未配置任何服务器模板，请先在插件配置里添加 servers 条目。"
        />

        <div v-if="initialLoading && !pluginState" class="loading-wrap">
          <v-progress-circular indeterminate color="grey-darken-1" />
        </div>

        <template v-else-if="selectedServer">
          <OverviewView
            v-if="tab === 'overview'"
            :key="selectedServer"
            :server="selectedServer"
            :refresh-key="refreshKey"
            @error="notify"
          />
          <AccountsView
            v-else-if="tab === 'accounts'"
            :key="selectedServer"
            :server="selectedServer"
            :refresh-key="refreshKey"
            :can-admin="Boolean(currentServer?.supports_admin)"
            @error="notify"
            @toast="(message) => notify(message, 'success')"
            @refresh="refreshKey += 1"
          />
          <AuditView
            v-else
            :key="selectedServer"
            :server="selectedServer"
            :refresh-key="refreshKey"
            @error="notify"
          />
        </template>
      </div>
    </v-main>

    <v-snackbar v-model="snackbar.show" :color="snackbar.color" timeout="2600">
      {{ snackbar.text }}
    </v-snackbar>
  </v-app>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { waitForBridge } from "./bridge";
import { apiGet } from "./api";
import { isDark, syncContext, t } from "./i18n";
import { THEME_DARK, THEME_LIGHT } from "./theme";
import OverviewView from "./views/OverviewView.vue";
import AccountsView from "./views/AccountsView.vue";
import AuditView from "./views/AuditView.vue";

const tab = ref("overview");
const pluginState = ref(null);
const initialLoading = ref(true);
const loadingState = ref(false);
const loadError = ref("");
const refreshKey = ref(0);
const selectedServer = ref("");

const snackbar = reactive({ show: false, text: "", color: "success" });

const themeName = computed(() => (isDark.value ? THEME_DARK : THEME_LIGHT));

const navTabs = computed(() => [
  { value: "overview", label: t("nav.overview", "仪表盘"), icon: "$dashboard" },
  { value: "accounts", label: t("nav.accounts", "账号管理"), icon: "$accounts" },
  { value: "audit", label: t("nav.audit", "审计日志"), icon: "$audit" },
]);

const serverOptions = computed(() =>
  (pluginState.value?.servers || []).map((server) => ({
    title: server.ready ? `${server.name}（已连接）` : server.name,
    value: server.name,
  })),
);

const currentServer = computed(() => {
  const servers = pluginState.value?.servers || [];
  return servers.find((server) => server.name === selectedServer.value) || null;
});

function notify(message, color = "error") {
  if (!message) {
    return;
  }
  snackbar.text = message;
  snackbar.color = color;
  snackbar.show = true;
}

async function loadState() {
  loadingState.value = true;
  loadError.value = "";
  try {
    pluginState.value = await apiGet("page/state");
    if (!serverOptions.value.some((server) => server.value === selectedServer.value)) {
      selectedServer.value = pluginState.value?.default_server || serverOptions.value[0]?.value || "";
    }
  } catch (error) {
    loadError.value = error?.message || "加载插件状态失败";
  } finally {
    loadingState.value = false;
    initialLoading.value = false;
  }
}

async function reloadAll() {
  await loadState();
  refreshKey.value += 1;
}

onMounted(async () => {
  const bridge = await waitForBridge();
  syncContext(bridge.getContext?.());
  if (typeof bridge.onContext === "function") {
    bridge.onContext(syncContext);
  }
  await loadState();
});
</script>

<style>
:root {
  --astrbot-radius-control: 12px;
  --astrbot-radius-menu: 16px;
  --astrbot-radius-card: 16px;
  --astrbot-radius-pill: 999px;
  --astrbot-menu-shadow: 0 12px 28px rgba(15, 23, 42, 0.1);
}

html,
body {
  margin: 0;
  padding: 0;
  background: rgb(var(--v-theme-background));
  color: rgb(var(--v-theme-on-surface));
  font-family:
    "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont,
    "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC",
    "Microsoft YaHei", sans-serif;
  -webkit-font-smoothing: antialiased;
}

.v-application {
  background: rgb(var(--v-theme-background));
}

/* Three-tier light elevation (#f2f2f7 chrome -> #f8f9fb canvas -> #ffffff cards) */
.stats-page {
  --stats-bg: rgb(var(--v-theme-background));
  --stats-surface: rgb(var(--v-theme-surface));
  --stats-card: #ffffff;
  --stats-card-border: rgba(15, 23, 42, 0.06);
  --stats-card-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
  --stats-text: rgb(var(--v-theme-on-surface));
  --stats-muted: rgba(var(--v-theme-on-surface), 0.68);
  --stats-subtle: rgba(var(--v-theme-on-surface), 0.56);
  --stats-border: rgba(var(--v-theme-on-surface), 0.08);
  --stats-border-strong: rgba(var(--v-theme-on-surface), 0.14);
  --stats-soft: rgba(var(--v-theme-primary), 0.1);
  --stats-soft-strong: rgba(var(--v-theme-primary), 0.16);
  --stats-success-soft: rgba(var(--v-theme-success), 0.12);
  --stats-warning-soft: rgba(var(--v-theme-warning), 0.14);
  --stats-error-soft: rgba(var(--v-theme-error), 0.12);
  min-height: 100vh;
  background: var(--stats-bg);
}

.stats-page.is-dark {
  --stats-card: rgba(var(--v-theme-on-surface), 0.06);
  --stats-card-border: transparent;
  --stats-card-shadow: none;
  --stats-border: rgba(var(--v-theme-on-surface), 0.14);
  --stats-border-strong: rgba(var(--v-theme-on-surface), 0.18);
  --stats-soft: rgba(var(--v-theme-primary), 0.12);
  --stats-soft-strong: rgba(var(--v-theme-primary), 0.2);
  --stats-success-soft: rgba(var(--v-theme-success), 0.18);
  --stats-warning-soft: rgba(var(--v-theme-warning), 0.18);
  --stats-error-soft: rgba(var(--v-theme-error), 0.18);
}

.stats-shell {
  max-width: 1560px;
  margin: 0 auto;
  padding: 16px 20px 32px;
  color: var(--stats-text);
  font-family:
    "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont,
    "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC",
    "Microsoft YaHei", sans-serif;
}

.loading-wrap {
  display: flex;
  justify-content: center;
  padding: 80px 0;
}

/* Topbar & AstrBot 4.30 PluginWorkspace-style tabs */
.page-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.page-topbar__left {
  display: flex;
  align-items: center;
  min-width: 0;
}

.page-topbar__right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.plugin-tabs {
  align-items: center;
  display: inline-flex;
  gap: 2px;
  flex-wrap: wrap;
}

.plugin-tab {
  align-items: center;
  background: transparent;
  border: 1px solid transparent;
  border-radius: var(--astrbot-radius-control);
  color: rgba(var(--v-theme-on-surface), 0.58);
  cursor: pointer;
  display: inline-flex;
  font-family: inherit;
  font-size: 0.8125rem;
  font-weight: 500;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease;
}

.plugin-tab:hover {
  background: rgba(var(--v-theme-on-surface), 0.045);
  color: rgba(var(--v-theme-on-surface), 0.8);
}

.plugin-tab--active {
  background: var(--stats-card);
  border-color: var(--stats-card-border);
  box-shadow: var(--stats-card-shadow);
  color: rgba(var(--v-theme-on-surface), 0.9);
  font-weight: 600;
}

.plugin-tab--active:hover {
  background: var(--stats-card);
  color: rgba(var(--v-theme-on-surface), 0.95);
}

.server-picker {
  position: relative;
  display: inline-flex;
  align-items: center;
  height: 34px;
  padding: 0 28px 0 11px;
  border-radius: var(--astrbot-radius-control);
  border: 1px solid var(--stats-card-border);
  background: var(--stats-card);
  box-shadow: var(--stats-card-shadow);
  gap: 7px;
  transition: border-color 0.16s ease;
}

.server-picker:focus-within {
  border-color: rgba(var(--v-theme-primary), 0.45);
}

.server-picker__select {
  appearance: none;
  -webkit-appearance: none;
  border: 0;
  background: transparent;
  color: var(--stats-text);
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  cursor: pointer;
  outline: none;
  max-width: 210px;
}

.server-picker__select option {
  background: var(--stats-surface);
  color: var(--stats-text);
}

.server-picker__chevron {
  position: absolute;
  right: 9px;
  width: 14px;
  height: 14px;
  color: var(--stats-subtle);
  pointer-events: none;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
  background: var(--stats-subtle);
}

.status-dot--ok {
  background: rgb(var(--v-theme-success));
}

.status-dot--err {
  background: rgb(var(--v-theme-error));
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border-radius: var(--astrbot-radius-pill);
  border: 1px solid var(--stats-card-border);
  background: var(--stats-card);
  box-shadow: var(--stats-card-shadow);
  color: var(--stats-muted);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
}

.status-pill--primary {
  background: var(--stats-soft);
  border-color: transparent;
  box-shadow: none;
  color: rgb(var(--v-theme-primary));
}

.status-pill--warning {
  background: var(--stats-warning-soft);
  border-color: transparent;
  box-shadow: none;
  color: rgb(var(--v-theme-warning));
  font-weight: 600;
}

.status-pill--muted {
  color: var(--stats-subtle);
}

.action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border: 0;
  border-radius: var(--astrbot-radius-control);
  background: var(--stats-soft);
  color: rgb(var(--v-theme-primary));
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.16s ease, opacity 0.16s ease;
}

.action-btn:hover:not(:disabled) {
  background: var(--stats-soft-strong);
}

.action-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.spin-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* Shared StatsPage card & grid primitives */
.stat-card {
  border: 1px solid var(--stats-card-border);
  border-radius: var(--astrbot-radius-card);
  background: var(--stats-card);
  box-shadow: var(--stats-card-shadow);
}

.overview-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.panel-grid {
  display: grid;
  grid-template-columns: 1.6fr 0.9fr;
  gap: 20px;
  margin-bottom: 20px;
  align-items: stretch;
}

.panel-grid--equal {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.panel-grid > * {
  min-width: 0;
  width: 100%;
}

.overview-card {
  isolation: isolate;
  overflow: hidden;
  padding: 20px 20px 18px;
  position: relative;
}

.card-icon {
  align-items: center;
  bottom: -20px;
  color: rgb(var(--v-theme-primary));
  display: inline-flex;
  height: 96px;
  justify-content: center;
  opacity: 0.09;
  pointer-events: none;
  position: absolute;
  right: -18px;
  width: 96px;
  z-index: -1;
}

.stats-page.is-dark .card-icon {
  opacity: 0.14;
}

.overview-card .card-label,
.overview-card .card-value,
.overview-card .card-note {
  position: relative;
  z-index: 1;
}

.card-label {
  color: var(--stats-muted);
  font-size: 13px;
  font-weight: 500;
}

.card-value {
  margin-top: 8px;
  font-size: clamp(24px, 2vw, 34px);
  line-height: 1.1;
  font-weight: 700;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
}

.card-note {
  margin-top: 8px;
  color: var(--stats-subtle);
  font-size: 12px;
  line-height: 1.5;
}

.panel-card {
  padding: 22px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 18px;
  flex-wrap: wrap;
}

.card-head.compact {
  margin-bottom: 14px;
}

.section-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.section-title {
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.3;
  margin: 0;
  overflow-wrap: anywhere;
}

.section-subtitle {
  margin-top: 4px;
  color: var(--stats-muted);
  font-size: 13px;
}

.section-metric {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.metric-label {
  color: var(--stats-subtle);
  font-size: 12px;
}

.metric-value {
  font-size: 22px;
  font-weight: 650;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}

/* Pill segmented switch from StatsPage */
.range-switch {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border: 1px solid var(--stats-border);
  border-radius: var(--astrbot-radius-pill);
  background: var(--stats-surface);
  flex-wrap: wrap;
}

.stats-page.is-dark .range-switch {
  border-color: var(--stats-border-strong);
}

.range-chip {
  border: 0;
  border-radius: var(--astrbot-radius-pill);
  background: transparent;
  color: var(--stats-muted);
  padding: 6px 13px;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.18s ease, color 0.18s ease;
}

.range-chip:hover:not(.active) {
  color: var(--stats-text);
}

.range-chip.active {
  background: var(--stats-soft);
  color: rgb(var(--v-theme-primary));
}

.stats-page.is-dark .range-chip.active {
  background: var(--stats-soft-strong);
}

/* Shared borderless data table */
.table-wrap {
  width: 100%;
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.data-table th {
  padding: 10px 12px;
  color: var(--stats-subtle);
  font-size: 12px;
  font-weight: 600;
  border-bottom: 1px solid var(--stats-border);
  white-space: nowrap;
  text-align: left;
}

.data-table td {
  padding: 12px;
  border-bottom: 1px solid var(--stats-border);
  color: var(--stats-text);
  vertical-align: middle;
}

.data-table tbody tr:last-child td {
  border-bottom: 0;
}

.data-table tbody tr:hover td {
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.empty-cell {
  padding: 40px 0 !important;
  text-align: center;
  color: var(--stats-muted) !important;
  font-size: 14px;
}

.table-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--stats-border);
}

.footer-caption {
  color: var(--stats-subtle);
  font-size: 12px;
}

/* Semantic pills for statuses & actions */
.status-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: var(--astrbot-radius-pill);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: var(--stats-muted);
}

.status-badge--success {
  background: var(--stats-success-soft);
  color: rgb(var(--v-theme-success));
}

.status-badge--warning {
  background: var(--stats-warning-soft);
  color: rgb(var(--v-theme-warning));
}

.status-badge--error {
  background: var(--stats-error-soft);
  color: rgb(var(--v-theme-error));
}

.status-badge--primary {
  background: var(--stats-soft);
  color: rgb(var(--v-theme-primary));
}

/* Soft Vuetify field borders & AstrBot 4.30 menu styling */
.stats-page .v-field--variant-outlined {
  border-radius: var(--astrbot-radius-control) !important;
  font-size: 13.5px;
}

.stats-page .v-field--variant-outlined .v-field__outline__start {
  border-radius: var(--astrbot-radius-control) 0 0 var(--astrbot-radius-control) !important;
}

.stats-page .v-field--variant-outlined .v-field__outline__end {
  border-radius: 0 var(--astrbot-radius-control) var(--astrbot-radius-control) 0 !important;
}

.stats-page .v-field--variant-outlined .v-field__outline__start,
.stats-page .v-field--variant-outlined .v-field__outline__end,
.stats-page .v-field--variant-outlined .v-field__outline__notch::before,
.stats-page .v-field--variant-outlined .v-field__outline__notch::after {
  border-color: var(--stats-border-strong);
  opacity: 1;
}

.stats-page .v-field--focused .v-field__outline__start,
.stats-page .v-field--focused .v-field__outline__end,
.stats-page .v-field--focused .v-field__outline__notch::before,
.stats-page .v-field--focused .v-field__outline__notch::after {
  border-color: rgb(var(--v-theme-primary)) !important;
}

.v-overlay.v-menu > .v-overlay__content {
  border-radius: var(--astrbot-radius-menu) !important;
  box-shadow: var(--astrbot-menu-shadow) !important;
}

.v-overlay.v-menu > .v-overlay__content > .v-list,
.v-overlay.v-menu > .v-overlay__content > .v-card {
  padding: 6px !important;
  border-radius: var(--astrbot-radius-menu) !important;
  border: 1px solid rgba(15, 23, 42, 0.08) !important;
  background: rgb(var(--v-theme-surface)) !important;
  box-shadow: none !important;
}

.v-overlay.v-menu .v-list-item {
  min-height: 36px !important;
  padding: 6px 12px !important;
  margin: 2px 0;
  border-radius: 10px !important;
  transition:
    background-color 0.14s ease,
    color 0.14s ease;
}

.v-overlay.v-menu .v-list-item:hover {
  background: rgba(var(--v-theme-on-surface), 0.045);
}

.v-overlay.v-menu .v-list-item-title {
  font-size: 13px !important;
  font-weight: 500;
  line-height: 1.4;
}

.v-overlay.v-menu .v-list-item--active {
  background: rgba(var(--v-theme-primary), 0.1) !important;
  color: rgb(var(--v-theme-primary)) !important;
}

.v-overlay.v-menu .v-list-item--active .v-list-item-title {
  font-weight: 600;
}

.v-overlay.v-menu .v-list-item--active > .v-list-item__overlay,
.v-overlay.v-menu .v-list-item:hover > .v-list-item__overlay {
  opacity: 0 !important;
}

.v-theme--PurpleThemeDark.v-overlay.v-menu > .v-overlay__content,
.v-theme--PurpleThemeDark .v-overlay.v-menu > .v-overlay__content {
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42) !important;
}

.v-theme--PurpleThemeDark.v-overlay.v-menu > .v-overlay__content > .v-list,
.v-theme--PurpleThemeDark.v-overlay.v-menu > .v-overlay__content > .v-card {
  border-color: rgba(255, 255, 255, 0.12) !important;
}

.v-theme--PurpleThemeDark.v-overlay.v-menu .v-list-item--active {
  background: rgba(var(--v-theme-primary), 0.18) !important;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}

.subtle {
  color: var(--stats-subtle);
  font-size: 12px;
}

@media (max-width: 1080px) {
  .overview-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .panel-grid,
  .panel-grid--equal {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .stats-shell {
    padding: 12px 10px 24px;
  }

  .overview-grid {
    grid-template-columns: 1fr;
  }

  .panel-card {
    padding: 18px;
    border-radius: 14px;
  }

  .section-metric {
    align-items: flex-start;
  }
}
</style>
