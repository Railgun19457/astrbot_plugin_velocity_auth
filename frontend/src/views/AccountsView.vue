<template>
  <div>
    <div class="section-toolbar">
      <div>
        <h2 class="section-title">{{ t("accounts.title", "账号管理") }}</h2>
        <div class="section-subtitle">
          共 {{ total }} 个账号 · 第 {{ page }} / {{ totalPages }} 页
        </div>
      </div>

      <div class="toolbar-controls">
        <div class="range-switch" role="group">
          <button
            v-for="option in statusOptions"
            :key="option.value"
            type="button"
            class="range-chip"
            :class="{ active: filters.status === option.value }"
            @click="selectStatus(option.value)"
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
        <div class="filter-bar__search">
          <v-text-field
            v-model="filters.keyword"
            :placeholder="t('accounts.search', '搜索账号名 / UUID / IP / 绑定')"
            prepend-inner-icon="$search"
            density="compact"
            variant="outlined"
            hide-details
            clearable
            @keyup.enter="search"
            @click:clear="search"
          />
        </div>

        <div class="filter-bar__sort">
          <v-select
            v-model="filters.sort"
            :items="sortOptions"
            label="排序"
            density="compact"
            variant="outlined"
            hide-details
            @update:model-value="search"
          />
        </div>

        <button
          type="button"
          class="filter-toggle"
          :class="{ 'filter-toggle--active': filters.online }"
          :aria-pressed="filters.online"
          @click="toggleOnline"
        >
          <span
            class="status-dot"
            :class="filters.online ? 'status-dot--ok' : ''"
          />
          <span>仅在线</span>
        </button>

        <button type="button" class="action-btn filter-submit" @click="search">
          {{ t("search", "搜索") }}
        </button>
      </div>

      <div v-if="loading && !accounts.length" class="loading-wrap">
        <v-progress-circular indeterminate color="grey-darken-1" />
      </div>

      <div v-else class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>账号</th>
              <th>状态</th>
              <th>绑定</th>
              <th>上次登录</th>
              <th class="text-right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!accounts.length">
              <td colspan="5" class="empty-cell">
                {{ loading ? "加载中…" : t("accounts.empty", "没有匹配的账号") }}
              </td>
            </tr>
            <tr
              v-for="account in accounts"
              :key="account.uuid || account.id || account.name"
            >
              <td>
                <div class="account-cell">
                  <span
                    class="account-avatar"
                    :class="{ 'account-avatar--online': account.online }"
                  >
                    <v-icon
                      :icon="account.online ? '$sessions' : '$account'"
                      size="16"
                    />
                  </span>
                  <div class="account-info">
                    <div class="account-name">{{ account.name }}</div>
                    <div class="mono subtle">{{ account.uuid }}</div>
                  </div>
                </div>
              </td>
              <td>
                <span class="status-badge" :class="statusBadgeClass(account.status)">
                  {{ account.status_label }}
                </span>
              </td>
              <td>
                <span v-if="!account.bindings.length" class="subtle">-</span>
                <div v-else class="binding-tags">
                  <span
                    v-for="binding in account.bindings"
                    :key="binding.provider"
                    class="binding-tag"
                  >
                    {{ binding.provider }}: {{ binding.identifier }}
                  </span>
                </div>
              </td>
              <td>
                <div class="login-time">{{ account.last_login_text }}</div>
                <div class="subtle mono">{{ account.last_ip || "-" }}</div>
              </td>
              <td class="text-right">
                <button
                  type="button"
                  class="row-action-btn"
                  @click="openDetail(account)"
                >
                  详情
                </button>
              </td>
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

    <AccountDetailDialog
      v-model="detailOpen"
      :server="server"
      :account-key="detailKey"
      :can-admin="canAdmin"
      @changed="emit('refresh')"
      @toast="(message) => emit('toast', message)"
    />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { apiGet } from "../api";
import { t } from "../i18n";
import AccountDetailDialog from "../components/AccountDetailDialog.vue";

const props = defineProps({
  server: { type: String, default: "" },
  refreshKey: { type: Number, default: 0 },
  canAdmin: { type: Boolean, default: false },
});

const emit = defineEmits(["error", "refresh", "toast"]);

const filters = reactive({ keyword: "", status: "", online: false, sort: "" });
const accounts = ref([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);
const loading = ref(false);
let requestId = 0;

const detailOpen = ref(false);
const detailKey = ref("");

const statusOptions = [
  { title: "全部", value: "" },
  { title: "正常", value: "active" },
  { title: "已锁定", value: "locked" },
  { title: "待绑定", value: "pending_binding" },
];

const sortOptions = [
  { title: "账号名", value: "" },
  { title: "注册时间 ↓", value: "-created_at" },
  { title: "注册时间 ↑", value: "created_at" },
  { title: "登录时间 ↓", value: "-last_login_at" },
  { title: "登录时间 ↑", value: "last_login_at" },
];

const totalPages = computed(() =>
  Math.max(1, Math.ceil(total.value / pageSize.value)),
);

function statusBadgeClass(status) {
  return (
    {
      active: "status-badge--success",
      locked: "status-badge--error",
      pending_binding: "status-badge--warning",
    }[status] || ""
  );
}

function selectStatus(nextStatus) {
  if (filters.status === nextStatus) {
    return;
  }
  filters.status = nextStatus;
  search();
}

function toggleOnline() {
  filters.online = !filters.online;
  search();
}

async function load() {
  const currentRequest = ++requestId;
  loading.value = true;
  try {
    const result = await apiGet("page/accounts", {
      server: props.server,
      keyword: filters.keyword || "",
      status: filters.status || "",
      online: filters.online ? "true" : "",
      sort: filters.sort || "",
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
    accounts.value = result.accounts || [];
  } catch (error) {
    if (currentRequest === requestId) emit("error", error?.message || "加载账号列表失败");
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
}

function search() {
  page.value = 1;
  load();
}

function openDetail(account) {
  detailKey.value = account.uuid ? `uuid:${account.uuid}` : `name:${account.name}`;
  detailOpen.value = true;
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

.filter-bar__search {
  flex: 1 1 260px;
  min-width: 220px;
}

.filter-bar__sort {
  flex: 0 1 180px;
  min-width: 150px;
}

.filter-toggle {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 40px;
  padding: 0 14px;
  border: 1px solid var(--stats-border-strong);
  border-radius: var(--astrbot-radius-control);
  background: transparent;
  color: var(--stats-muted);
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease;
}

.filter-toggle:hover {
  color: var(--stats-text);
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.filter-toggle--active {
  background: var(--stats-success-soft);
  border-color: transparent;
  color: rgb(var(--v-theme-success));
}

.filter-submit {
  height: 40px;
  padding: 0 18px;
}

.account-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.account-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: var(--stats-muted);
  flex: none;
}

.account-avatar--online {
  background: var(--stats-success-soft);
  color: rgb(var(--v-theme-success));
}

.account-info {
  min-width: 0;
}

.account-name {
  font-weight: 600;
  font-size: 14px;
  line-height: 1.3;
  color: var(--stats-text);
}

.login-time {
  font-size: 13px;
  color: var(--stats-text);
}

.binding-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.binding-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: var(--stats-muted);
  font-size: 12px;
  white-space: nowrap;
}

.row-action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: rgb(var(--v-theme-primary));
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.16s ease;
}

.row-action-btn:hover {
  background: var(--stats-soft);
}
</style>
