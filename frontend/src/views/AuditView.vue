<template>
  <div>
    <div class="section-toolbar">
      <div>
        <h2 class="section-title">{{ t("audit.title", "审计日志") }}</h2>
        <div class="section-subtitle">
          共 {{ total }} 条 · 第 {{ page }} / {{ totalPages }} 页
        </div>
      </div>

      <div class="toolbar-controls">
        <div class="range-switch" role="group">
          <button
            v-for="option in sourceTabs"
            :key="option.value"
            type="button"
            class="range-chip"
            :class="{ active: filters.source === option.value }"
            @click="selectSource(option.value)"
          >
            {{ option.title }}
          </button>
        </div>

        <button
          type="button"
          class="action-btn"
          :disabled="loading"
          @click="load"
        >
          <v-icon icon="$refresh" size="16" :class="{ 'spin-icon': loading }" />
          <span>{{ t("refresh", "刷新") }}</span>
        </button>
      </div>
    </div>

    <section class="stat-card panel-card">
      <div class="filter-bar">
        <div class="filter-bar__field">
          <v-select
            v-model="filters.action"
            :items="actionOptions"
            label="动作"
            density="compact"
            variant="outlined"
            hide-details
            clearable
            @update:model-value="search"
          />
        </div>

        <div class="filter-bar__field">
          <v-text-field
            v-model="filters.actor"
            label="操作者"
            density="compact"
            variant="outlined"
            hide-details
            clearable
            @keyup.enter="search"
            @click:clear="search"
          />
        </div>

        <div class="filter-bar__since">
          <v-text-field
            v-model="filters.since"
            label="起始时间（unix 秒）"
            density="compact"
            variant="outlined"
            hide-details
            clearable
            @keyup.enter="search"
            @click:clear="search"
          />
        </div>

        <button type="button" class="action-btn filter-submit" @click="search">
          {{ t("search", "搜索") }}
        </button>
      </div>

      <div v-if="loading && !entries.length" class="loading-wrap">
        <v-progress-circular indeterminate color="grey-darken-1" />
      </div>

      <div v-else class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 170px">时间</th>
              <th>动作</th>
              <th>账号</th>
              <th>操作者</th>
              <th>IP</th>
              <th>详情</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!entries.length">
              <td colspan="6" class="empty-cell">
                {{ loading ? "加载中…" : "没有匹配的审计记录" }}
              </td>
            </tr>
            <tr v-for="entry in entries" :key="entry.id">
              <td class="mono time-cell">{{ entry.at_text }}</td>
              <td>
                <span class="status-badge" :class="actionBadgeClass(entry.action)">
                  {{ actionLabel(entry.action) }}
                </span>
              </td>
              <td>
                <span v-if="entry.account" class="account-text">{{ entry.account }}</span>
                <span v-else-if="entry.account_id" class="mono subtle">
                  #{{ entry.account_id }}
                </span>
                <span v-else class="subtle">-</span>
              </td>
              <td>
                <div class="actor-text">{{ entry.actor || "-" }}</div>
                <div v-if="entry.source" class="subtle">{{ sourceLabel(entry.source) }}</div>
              </td>
              <td class="mono ip-cell">{{ entry.ip || "-" }}</td>
              <td class="detail-cell" :title="entry.detail || ''">{{ entry.detail || "-" }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-footer">
        <span class="footer-caption">每页 {{ pageSize }} 条</span>
        <v-pagination
          v-model="page"
          :length="totalPages"
          :total-visible="5"
          density="compact"
          size="small"
          rounded="circle"
          @update:model-value="load"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { apiGet } from "../api";
import { t } from "../i18n";

const props = defineProps({
  server: { type: String, default: "" },
  refreshKey: { type: Number, default: 0 },
});

const emit = defineEmits(["error"]);

const filters = reactive({ action: "", source: "", actor: "", since: "" });
const entries = ref([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);
const loading = ref(false);
let requestId = 0;

const actionOptions = [
  { title: "注册", value: "register" },
  { title: "登录", value: "login" },
  { title: "登录失败", value: "login_failed" },
  { title: "登出", value: "logout" },
  { title: "绑定", value: "bind" },
  { title: "解绑", value: "unbind" },
  { title: "修改密码", value: "change_password" },
  { title: "找回密码", value: "recover" },
  { title: "管理员锁定", value: "admin_lock" },
  { title: "管理员解锁", value: "admin_unlock" },
  { title: "管理员重置密码", value: "admin_reset_password" },
  { title: "管理员删除", value: "admin_delete" },
  { title: "管理员解绑", value: "admin_unbind" },
  { title: "管理员踢下线", value: "admin_kick" },
  { title: "管理员清除会话", value: "admin_clear_session" },
];

const sourceTabs = [
  { title: "全部", value: "" },
  { title: "游戏内命令", value: "command" },
  { title: "Bot 管理", value: "bot" },
  { title: "插件内部", value: "plugin" },
];

const ACTION_LABELS = Object.fromEntries(
  actionOptions.map((item) => [item.value, item.title]),
);

const totalPages = computed(() =>
  Math.max(1, Math.ceil(total.value / pageSize.value)),
);

function actionLabel(action) {
  return ACTION_LABELS[action] || action || "-";
}

function sourceLabel(source) {
  return (
    { command: "游戏内命令", bot: "Bot 管理", plugin: "插件内部" }[source] || source
  );
}

function actionBadgeClass(action) {
  if (action?.startsWith("admin_")) {
    return "status-badge--warning";
  }
  if (action === "login_failed") {
    return "status-badge--error";
  }
  if (action === "login" || action === "register") {
    return "status-badge--success";
  }
  return "";
}

function selectSource(nextSource) {
  if (filters.source === nextSource) {
    return;
  }
  filters.source = nextSource;
  search();
}

async function load() {
  const currentRequest = ++requestId;
  loading.value = true;
  try {
    const result = await apiGet("page/audit", {
      server: props.server,
      action: filters.action || "",
      source: filters.source || "",
      actor: filters.actor || "",
      since: filters.since || 0,
      page: page.value,
      limit: 20,
    });
    if (currentRequest !== requestId) return;
    total.value = result.total || 0;
    pageSize.value = result.page_size > 0 ? result.page_size : 20;
    page.value = result.page || page.value;
    if (page.value > totalPages.value) {
      page.value = totalPages.value;
      await load();
      return;
    }
    entries.value = result.entries || [];
  } catch (error) {
    if (currentRequest === requestId) emit("error", error?.message || "加载审计日志失败");
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
}

function search() {
  page.value = 1;
  load();
}

watch(() => props.refreshKey, load, { immediate: true });
</script>

<style scoped>
.toolbar-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.filter-bar__field {
  flex: 1 1 200px;
  min-width: 170px;
}

.filter-bar__since {
  flex: 0 1 210px;
  min-width: 170px;
}

.filter-submit {
  height: 40px;
  padding: 0 18px;
}

.time-cell {
  color: var(--stats-muted);
  white-space: nowrap;
}

.account-text {
  font-weight: 500;
  color: var(--stats-text);
}

.actor-text {
  font-size: 13.5px;
  color: var(--stats-text);
}

.ip-cell {
  color: var(--stats-muted);
  white-space: nowrap;
}

.detail-cell {
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--stats-muted);
}
</style>
