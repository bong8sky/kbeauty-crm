<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { Chart, registerables } from 'chart.js'

Chart.register(...registerables)

const props = defineProps({
  chart: { type: Object, required: true },
})

const canvas = ref(null)
let instance = null

function pct(v) {
  return props.chart.total ? Math.round((v / props.chart.total) * 100) : 0
}

function build() {
  if (!canvas.value || !props.chart?.data?.length) return
  const existing = Chart.getChart(canvas.value)
  if (existing) existing.destroy()
  instance = new Chart(canvas.value, {
    type: 'doughnut',
    data: {
      labels: props.chart.labels || [],
      datasets: [{
        data: props.chart.data,
        backgroundColor: props.chart.colors || props.chart.data.map((_, i) =>
          ['#3DDBC9','#4A9EFF','#9F7CFF','#FF9D2E','#FF5267','#F5C518','#FF7A89','#7A8499'][i % 8]
        ),
        borderWidth: 2,
        borderColor: '#141A24',
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '60%',
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.label}: ${ctx.parsed}건 (${pct(ctx.parsed)}%)`,
          },
        },
      },
    },
  })
}

onMounted(build)
watch(() => props.chart, build, { deep: true })
onUnmounted(() => instance?.destroy())
</script>

<template>
  <div class="donut-wrap">
    <div class="donut-canvas-area">
      <canvas
        ref="canvas"
        role="img"
        :aria-label="`${chart.title} 도넛 차트`"
      ></canvas>
    </div>
    <div class="donut-legend">
      <div
        v-for="(lbl, i) in chart.labels || []"
        :key="i"
        class="donut-legend-item"
      >
        <span class="dot" :style="{ background: (chart.colors || [])[i] || '#7A8499' }"></span>
        <span class="lbl">{{ lbl }}</span>
        <span class="cnt">{{ (chart.data || [])[i] }}건</span>
        <span class="pct">{{ pct((chart.data || [])[i]) }}%</span>
      </div>
    </div>
    <table class="data-table" v-if="chart.items?.length">
      <thead><tr><th>항목</th><th>건수</th><th>비율</th></tr></thead>
      <tbody>
        <tr v-for="item in chart.items" :key="item.label">
          <td>{{ item.label }}</td>
          <td>{{ item.value }}</td>
          <td>{{ pct(item.value) }}%</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.donut-wrap {
  padding: 4px 16px 16px;
}
.donut-canvas-area {
  height: 280px;
  position: relative;
  margin-bottom: 14px;
}
.donut-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-bottom: 14px;
}
.donut-legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-2);
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}
.lbl {
  min-width: 60px;
}
.cnt {
  color: var(--text-3);
}
.pct {
  font-weight: 600;
  color: var(--text);
  min-width: 36px;
  text-align: right;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.data-table th,
.data-table td {
  border-bottom: 1px solid var(--border);
  padding: 7px 8px;
  text-align: left;
}
.data-table th {
  color: var(--text-3);
  font-weight: 600;
}
</style>
