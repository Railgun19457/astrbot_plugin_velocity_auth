<template>
  <div>
    <div class="section-toolbar">
      <div>
        <h2 class="section-title">{{ t("overview.statsTitle", "服务器概览") }}</h2>
        <div class="section-subtitle">{{ rangeCaption }}</div>
      </div>
      <div class="range-switch" role="group">
        <button
          v-for="option in dayOptions"
          :key="option.value"
          type="button"
          class="range-chip"
          :class="{ active: days === option.value }"
          :disabled="loading"
          @click="selectDays(option.value)"
        >
          {{ option.title }}
        </button>
      </div>
    </div>

    <div class="overview-grid">
      <StatCard
        :label="t('overview.accountsTotal', '账号总数')"
        :value="data?.accounts_total ?? '--'"
        :meta="accountMeta"
        icon="$accounts"
      />
      <StatCard
        :label="t('overview.online', '当前在线')"
        :value="data?.online ?? '--'"
        :meta="botMeta"
        icon="$sessions"
      />
      <StatCard
        :label="t('overview.dau', '日活（24h）')"
        :value="activity.dau ?? '--'"
        :meta="`周活 ${activity.wau ?? '-'} · 月活 ${activity.mau ?? '-'}`"
        icon="$dashboard"
      />
      <StatCard
        :label="t('overview.logins24h', '近 24h 登录')"
        :value="loginCount('24h')"
        :meta="`注册 ${registeredCount('24h')}`"
        icon="$success"
      />
    </div>

    <section class="stat-card panel-card trend-panel">
      <div class="card-head">
        <div>
          <div class="section-title">{{ t("overview.dailyTrend", "每日活跃趋势") }}</div>
          <div class="section-subtitle">{{ trendCaption }}</div>
        </div>
        <div v-if="trendPoints.length" class="section-metric">
          <span class="metric-label">区间峰值</span>
          <span class="metric-value">{{ peakActive }}</span>
        </div>
      </div>

      <div v-if="loading && !trendPoints.length" class="loading-wrap">
        <v-progress-circular indeterminate color="grey-darken-1" />
      </div>
      <TrendLineChart
        v-else
        :points="trendPoints"
        :height="248"
        :empty-text="t('overview.noData', '暂无统计数据')"
      />
    </section>

    <div class="panel-grid panel-grid--equal">
      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.statusChart", "账号状态") }}</div>
        </div>
        <DonutChart
          :items="statusItems"
          :total-label="t('overview.accountsTotal', '账号总数')"
          :empty-text="t('overview.noData', '暂无统计数据')"
        />
      </section>

      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.bindingChart", "渠道绑定") }}</div>
        </div>
        <BarList
          :items="bindingItems"
          :empty-text="t('overview.noData', '暂无统计数据')"
        />
      </section>

      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.loginChart", "成功登录") }}</div>
        </div>
        <BarList
          :items="loginItems"
          :empty-text="t('overview.noData', '暂无统计数据')"
        />
      </section>

      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.registerChart", "注册数") }}</div>
        </div>
        <BarList
          :items="registeredItems"
          :empty-text="t('overview.noData', '暂无统计数据')"
        />
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { apiGet } from "../api";
import { t } from "../i18n";
import StatCard from "../components/StatCard.vue";
import TrendLineChart from "../components/TrendLineChart.vue";
import DonutChart from "../components/DonutChart.vue";
import BarList from "../components/BarList.vue";

const props = defineProps({
  server: { type: String, default: "" },
  refreshKey: { type: Number, default: 0 },
});

const emit = defineEmits(["error"]);

const days = ref(30);
const data = ref(null);
const loading = ref(false);

const dayOptions = [
  { title: "近 7 天", value: 7 },
  { title: "近 30 天", value: 30 },
  { title: "近 90 天", value: 90 },
];

const activity = computed(() => data.value?.activity || {});
const statusItems = computed(() => data.value?.status_distribution || []);
const bindingItems = computed(() => data.value?.bindings || []);
const loginItems = computed(() => data.value?.logins || []);
const registeredItems = computed(() => data.value?.registered || []);

const trendPoints = computed(() =>
  (activity.value.trend || []).map((point) => ({
    date: point.date,
    value: point.accounts,
    logins: point.logins,
  })),
);

const peakActive = computed(() =>
  trendPoints.value.reduce((max, pt) => Math.max(max, Number(pt.value) || 0), 0),
);

const rangeCaption = computed(
  () => `数据窗口：${dayOptions.find((item) => item.value === days.value)?.title || "-"}`,
);

const trendCaption = computed(() => {
  const points = trendPoints.value;
  if (!points.length) {
    return "无数据";
  }
  return `${points[0].date} ~ ${points[points.length - 1].date}`;
});

const accountMeta = computed(() => {
  const items = statusItems.value;
  if (!items.length) {
    return "";
  }
  return items.map((item) => `${item.name} ${item.count}`).join(" · ");
});

const botMeta = computed(() => `Bot 连接 ${data.value?.bot_connected ?? "-"}`);

function loginCount(window) {
  const hit = loginItems.value.find((item) => item.name === window);
  return hit ? hit.count : 0;
}

function registeredCount(window) {
  const hit = registeredItems.value.find((item) => item.name === window);
  return hit ? hit.count : 0;
}

function selectDays(nextDays) {
  if (days.value === nextDays) {
    return;
  }
  days.value = nextDays;
  load();
}

async function load() {
  loading.value = true;
  try {
    data.value = await apiGet("page/stats", {
      server: props.server,
      days: days.value,
    });
  } catch (error) {
    emit("error", error?.message || "加载概览失败");
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.server, props.refreshKey],
  () => load(),
  { immediate: true },
);
</script>

<style scoped>
.trend-panel {
  margin-bottom: 20px;
}
</style>
