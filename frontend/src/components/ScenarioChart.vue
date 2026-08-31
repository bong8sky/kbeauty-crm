<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { Chart, registerables } from 'chart.js'
import { MatrixController, MatrixElement } from 'chartjs-chart-matrix'

Chart.register(...registerables, MatrixController, MatrixElement)

const props = defineProps({
  chart: { type: Object, required: true },
})

const canvas = ref(null)
let instance = null

const G = '#222B3B'
const T = '#7A8499'
const COLORS = ['#4A9EFF', '#9F7CFF', '#3DDBC9', '#FF9D2E', '#FF5267', '#F5C518', '#FF7A89', '#7A8499']

// 단일 지표 비교용 보라 계열 그라데이션 (1위 → 진하게, 5위+ → 연하게)
const RANK_FILL = ['#534AB7', '#7F77DD', '#AFA9EC', '#CECBF6', '#EEEDFE']
const RANK_BORDER = ['#3C3489', '#534AB7', '#7F77DD', '#AFA9EC', '#CECBF6']

// ── 막대 wrapper 높이 (가로 막대: 항목 수 × 44 + 60) ───────────────────────
const barWrapStyle = computed(() => {
  if (props.chart.type !== 'bar') return {}
  const n = (props.chart.items || []).length || 1
  return { height: `${n * 44 + 60}px` }
})

// ── 히트맵 wrapper 높이 (y_labels 수 기준) ─────────────────────────────────
const heatmapWrapStyle = computed(() => {
  const n = (props.chart.y_labels || []).length || 1
  return { height: `${Math.max(n * 36 + 60, 220)}px` }
})

// ── 통계 헬퍼 ────────────────────────────────────────────────────────────
function numStat(vals, type) {
  const nums = vals.map(Number).filter(v => !isNaN(v))
  if (!nums.length) return '-'
  const sorted = [...nums].sort((a, b) => a - b)
  const s = nums.reduce((a, b) => a + b, 0)
  const m = s / nums.length
  switch (type) {
    case 'mean':   return m.toFixed(1)
    case 'min':    return sorted[0].toFixed(1)
    case 'max':    return sorted[sorted.length - 1].toFixed(1)
    case 'median': {
      const mid = Math.floor(sorted.length / 2)
      return (sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2).toFixed(1)
    }
    case 'std': return Math.sqrt(nums.reduce((acc, v) => acc + (v - m) ** 2, 0) / nums.length).toFixed(1)
  }
  return '-'
}

function momChange(i) {
  const s = props.chart.series || []
  if (i === 0) return '-'
  const curr = Number(s[i].y), prev = Number(s[i - 1].y)
  if (!prev) return '-'
  const p = (((curr - prev) / prev) * 100).toFixed(1)
  return Number(p) > 0 ? `+${p}%` : `${p}%`
}

function clusterNames() {
  return [...new Set((props.chart.points || []).map(p => p.cluster))]
}

function clusterSize(name) {
  return (props.chart.points || []).filter(p => p.cluster === name).length
}

function pctOfTotal(v) {
  return props.chart.total ? Math.round((v / props.chart.total) * 100) : 0
}

// ── 차트 빌더 ────────────────────────────────────────────────────────────
function build() {
  if (!canvas.value) return
  const existing = Chart.getChart(canvas.value)
  if (existing) existing.destroy()
  instance = null

  const c = props.chart
  const fn = {
    donut:            buildDonut,
    bar:              buildBar,
    line:             buildLine,
    scatter:          buildScatter,
    cluster_scatter:  buildCluster,
    logistic_scatter: buildLogistic,
    matrix_heatmap:   buildMatrixHeatmap,
  }[c.type]
  fn?.(c)
}

// ── 단위별 툴팁/축 포맷 ──────────────────────────────────────────────────
function formatAxisValue(v) {
  if (v >= 10000) return (v / 10000) + '만'
  if (v >= 1000) return (v / 1000) + 'K'
  return parseFloat(v.toPrecision(4))
}

function buildDonut(c) {
  instance = new Chart(canvas.value, {
    type: 'doughnut',
    data: {
      labels: c.labels || [],
      datasets: [{
        data: c.data || [],
        backgroundColor: c.colors || (c.data || []).map((_, i) => COLORS[i % COLORS.length]),
        borderWidth: 2,
        borderColor: '#141A24',
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false, cutout: '60%',
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          label: ctx => ` ${ctx.label}: ${ctx.parsed}건 (${Math.round(ctx.parsed / (c.total || 1) * 100)}%)`
        }},
      },
    },
  })
}

function buildBar(c) {
  const items = [...(c.items || [])].sort((a, b) => b.value - a.value)
  const n = items.length
  const thickness = n <= 4 ? 32 : n <= 8 ? 24 : 16
  const values = items.map(i => Number(i.value))
  const dataMin = values.length ? Math.min(...values) : 0
  const dataMax = values.length ? Math.max(...values) : 0

  // 0이 의미 없는 단일 지표 비교 → 데이터 최소값의 80%부터 축 시작
  let axisMin, axisMax
  if (dataMin > 0) {
    const range = dataMax - dataMin || dataMax || 1
    const step = Math.pow(10, Math.floor(Math.log10(range)))
    axisMin = Math.floor((dataMin * 0.8) / step) * step
    axisMax = Math.ceil((dataMax * 1.05) / step) * step
  }

  instance = new Chart(canvas.value, {
    type: 'bar',
    data: {
      labels: items.map(i => i.label),
      datasets: [{
        data: values,
        backgroundColor: items.map((_, i) => RANK_FILL[Math.min(i, RANK_FILL.length - 1)]),
        borderColor: items.map((_, i) => RANK_BORDER[Math.min(i, RANK_BORDER.length - 1)]),
        borderWidth: 1,
        borderRadius: 4,
        barThickness: thickness,
      }],
    },
    options: {
      indexAxis: 'y',
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          label: ctx => `  ${ctx.label}: ${Number(ctx.parsed.x).toLocaleString()}`,
        }},
      },
      scales: {
        x: {
          min: axisMin,
          max: axisMax,
          beginAtZero: axisMin === undefined,
          grid: { color: G },
          ticks: { color: T, callback: formatAxisValue },
        },
        y: { grid: { color: G }, ticks: { color: T } },
      },
    },
  })
}

function buildLine(c) {
  const series = c.series || []
  instance = new Chart(canvas.value, {
    type: 'line',
    data: {
      labels: series.map(p => p.x),
      datasets: [{
        label: c.title,
        data: series.map(p => Number(p.y)),
        borderColor: '#9F7CFF',
        backgroundColor: 'rgba(159,124,255,0.10)',
        fill: true, tension: 0.3, pointRadius: 3,
        pointBackgroundColor: '#9F7CFF',
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: G }, ticks: { color: T, maxTicksLimit: 12 } },
        y: { grid: { color: G }, ticks: { color: T }, beginAtZero: true },
      },
    },
  })
}

function buildScatter(c) {
  const pts = (c.points || []).map(p => ({ x: Number(p.x), y: Number(p.y) }))
  const datasets = [{
    label: '데이터',
    data: pts,
    backgroundColor: 'rgba(74,158,255,0.50)',
    pointRadius: 4,
    pointHoverRadius: 6,
  }]
  if (c.trend_line?.length === 2) {
    datasets.push({
      type: 'line',
      label: 'OLS 회귀선',
      data: c.trend_line.map(p => ({ x: Number(p.x), y: Number(p.y) })),
      borderColor: '#FF5267',
      borderWidth: 2,
      pointRadius: 0,
      fill: false,
      tension: 0,
    })
  }
  instance = new Chart(canvas.value, {
    type: 'scatter',
    data: { datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => `(${ctx.parsed.x}, ${ctx.parsed.y})`,
          },
        },
      },
      scales: {
        x: {
          title: { display: true, text: c.x_label || 'X', color: T, font: { size: 12 } },
          grid: { color: G },
          ticks: { color: T, maxTicksLimit: 8 },
        },
        y: {
          title: { display: true, text: c.y_label || 'Y', color: T, font: { size: 12 } },
          grid: { color: G },
          ticks: { color: T, maxTicksLimit: 8 },
        },
      },
    },
  })
}

function buildLogistic(c) {
  // Y=0(음성)과 Y=1(양성)을 다른 색으로 분리
  const pts0 = (c.points || []).filter(p => Number(p.y) === 0)
  const pts1 = (c.points || []).filter(p => Number(p.y) === 1)
  const datasets = [
    {
      label: `${c.binary_col || 'Y'}=0`,
      type: 'scatter',
      data: pts0.map(p => ({ x: Number(p.x), y: 0 })),
      backgroundColor: 'rgba(74,158,255,0.55)',
      pointRadius: 5,
      pointHoverRadius: 7,
    },
    {
      label: `${c.binary_col || 'Y'}=1`,
      type: 'scatter',
      data: pts1.map(p => ({ x: Number(p.x), y: 1 })),
      backgroundColor: 'rgba(255,82,103,0.55)',
      pointRadius: 5,
      pointHoverRadius: 7,
    },
  ]
  // 시그모이드 S-곡선 오버레이
  if (c.curve?.length) {
    datasets.push({
      label: 'S-곡선',
      type: 'line',
      data: c.curve.map(p => ({ x: Number(p.x), y: Number(p.y) })),
      borderColor: '#3DDBC9',
      borderWidth: 2.5,
      pointRadius: 0,
      fill: false,
      tension: 0.4,
    })
  }
  instance = new Chart(canvas.value, {
    type: 'scatter',
    data: { datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: ctx => `${c.x_label || 'X'}: ${ctx.parsed.x}` } },
      },
      scales: {
        x: {
          title: { display: true, text: c.x_label || 'X', color: T, font: { size: 12 } },
          grid: { color: G }, ticks: { color: T, maxTicksLimit: 8 },
        },
        y: {
          title: { display: true, text: c.y_label || 'P(Y=1)', color: T, font: { size: 12 } },
          grid: { color: G }, ticks: { color: T },
          min: -0.15, max: 1.15,
        },
      },
    },
  })
}

function buildCluster(c) {
  const names = clusterNames()
  const datasets = names.map((name, i) => ({
    label: name,
    data: (c.points || []).filter(p => p.cluster === name).slice(0, 300).map(p => ({ x: Number(p.x), y: Number(p.y) })),
    backgroundColor: COLORS[i % COLORS.length] + 'BB',
    pointRadius: 4,
    pointHoverRadius: 6,
  }))
  // 중심점: 이미지처럼 ×(crossRot) 마커로 표시
  if (c.centroids?.length) {
    datasets.push({
      label: '중심점',
      data: c.centroids.map(cp => ({ x: Number(cp.x), y: Number(cp.y) })),
      backgroundColor: '#ffffff',
      borderColor: '#ffffff',
      pointStyle: 'crossRot',
      pointRadius: 10,
      pointBorderWidth: 3,
      showLine: false,
    })
  }
  instance = new Chart(canvas.value, {
    type: 'scatter',
    data: { datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { title: { display: true, text: c.x_label || 'X', color: T }, grid: { color: G }, ticks: { color: T } },
        y: { title: { display: true, text: c.y_label || 'Y', color: T }, grid: { color: G }, ticks: { color: T } },
      },
    },
  })
}

// 매트릭스 히트맵 (chartjs-chart-matrix): 보라 계열 강도, 음수 포함 시 청록/적색 분리
function buildMatrixHeatmap(c) {
  const xLabels = c.x_labels || []
  const yLabels = c.y_labels || []
  const maxV = c.max ?? 1
  const minV = c.min ?? 0
  const hasNegative = minV < 0

  // 배경색·셀 라벨 글자색을 동일한 강도(alpha) 기준으로 계산
  function cellColor(v) {
    if (hasNegative) {
      if (v > 0) return { rgb: '74,158,255', alpha: Math.min(Math.abs(v / maxV), 1) }
      if (v < 0) return { rgb: '255,82,103', alpha: Math.min(Math.abs(v / minV), 1) }
      return { rgb: '255,255,255', alpha: 0.08 }
    }
    return { rgb: '83,74,183', alpha: 0.10 + Math.min(v / (maxV || 1), 1) * 0.80 }
  }

  function formatCellValue(v) {
    const unit = hasNegative ? '' : (c.value_label === '잔존율' ? '%' : '')
    return `${Number.isInteger(v) ? v : v.toFixed(1)}${unit}`
  }

  // 각 셀 중앙에 수치를 직접 그려주는 커스텀 플러그인 (chartjs-chart-matrix는 기본 라벨 미지원)
  const cellLabelPlugin = {
    id: 'matrixCellLabel',
    afterDatasetsDraw(chartInst) {
      const meta = chartInst.getDatasetMeta(0)
      const dataset = chartInst.data.datasets[0]
      if (!meta?.data?.length || !dataset) return
      const ctx2 = chartInst.ctx
      ctx2.save()
      ctx2.textAlign = 'center'
      ctx2.textBaseline = 'middle'
      meta.data.forEach((el, i) => {
        const cell = dataset.data[i]
        if (!cell) return
        const v = Number(cell.v ?? 0)
        const { alpha } = cellColor(v)
        const fontSize = Math.max(9, Math.min(12, Math.floor((el.width || 28) / 4)))
        ctx2.font = `600 ${fontSize}px sans-serif`
        ctx2.fillStyle = alpha > 0.55 ? '#fff' : '#cfd3dc'
        const center = el.getCenterPoint()
        ctx2.fillText(formatCellValue(v), center.x, center.y)
      })
      ctx2.restore()
    },
  }

  instance = new Chart(canvas.value, {
    type: 'matrix',
    data: {
      datasets: [{
        label: c.value_label || '값',
        data: c.data || [],
        backgroundColor(ctx) {
          const d = ctx.dataset.data[ctx.dataIndex]
          if (!d) return 'rgba(83,74,183,0.08)'
          const { rgb, alpha } = cellColor(d.v ?? 0)
          return `rgba(${rgb},${alpha.toFixed(2)})`
        },
        borderColor: '#141A24',
        borderWidth: 2,
        width: ({ chart: ch }) => (ch.chartArea?.width || 0) / Math.max(xLabels.length, 1) - 2,
        height: ({ chart: ch }) => (ch.chartArea?.height || 0) / Math.max(yLabels.length, 1) - 2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: () => '',
            label(ctx) {
              const dd = ctx.dataset.data[ctx.dataIndex]
              const unit = hasNegative ? '' : (c.value_label || '')
              return `${dd.y} × ${dd.x}: ${dd.v}${unit}`
            },
          },
        },
      },
      scales: {
        x: { type: 'category', labels: xLabels, offset: true, grid: { display: false }, ticks: { color: T } },
        y: { type: 'category', labels: yLabels, offset: true, grid: { display: false }, ticks: { color: T } },
      },
    },
    plugins: [cellLabelPlugin],
  })
}

function downloadPng() {
  if (!canvas.value) return
  const a = document.createElement('a')
  a.href = canvas.value.toDataURL('image/png')
  a.download = `${(props.chart.title || 'chart').replace(/\s/g, '_')}.png`
  a.click()
}

onMounted(() => nextTick(build))
watch(() => props.chart, () => nextTick(build), { deep: true })
onUnmounted(() => instance?.destroy())
defineExpose({ downloadPng })
</script>

<template>
  <div class="sc-wrap">

    <!-- ① 도넛 차트 -->
    <template v-if="chart.type === 'donut'">
      <div class="legend-row">
        <div v-for="(lbl, i) in chart.labels || []" :key="i" class="legend-item">
          <span class="dot" :style="{ background: (chart.colors || COLORS)[i] }"></span>
          <span>{{ lbl }}</span>
          <span class="pct">{{ pctOfTotal((chart.data || [])[i]) }}%</span>
        </div>
      </div>
      <div class="canvas-area donut-h">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt">
        <thead><tr><th>항목</th><th>건수</th><th>비율</th></tr></thead>
        <tbody>
          <tr v-for="item in chart.items || []" :key="item.label">
            <td>{{ item.label }}</td><td>{{ item.value }}</td><td>{{ pctOfTotal(item.value) }}%</td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ② 가로 막대 (집단 비교·빈도) -->
    <template v-else-if="chart.type === 'bar'">
      <div class="canvas-area" :style="barWrapStyle">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt">
        <thead><tr><th>항목</th><th>값</th></tr></thead>
        <tbody>
          <tr v-for="item in chart.items || []" :key="item.label">
            <td>{{ item.label }}</td><td>{{ item.value }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ③ 라인 (시계열) -->
    <template v-else-if="chart.type === 'line'">
      <div class="canvas-area tall">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt">
        <thead><tr><th>기간</th><th>건수</th><th>전월 대비</th></tr></thead>
        <tbody>
          <tr v-for="(p, i) in chart.series || []" :key="p.x">
            <td>{{ p.x }}</td>
            <td>{{ p.y }}</td>
            <td :class="{ pos: momChange(i).startsWith('+'), neg: momChange(i).startsWith('-') && momChange(i) !== '-' }">
              {{ momChange(i) }}
            </td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ④ 산점도 (회귀·상관) -->
    <template v-else-if="chart.type === 'scatter'">
      <div class="legend-row">
        <div class="legend-item"><span class="dot" style="background:rgba(74,158,255,0.65)"></span><span>데이터 포인트</span></div>
        <div v-if="chart.trend_line?.length === 2" class="legend-item"><span class="line-seg" style="background:#FF7A89"></span><span>OLS 추세선</span></div>
      </div>
      <div class="canvas-area tall">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt">
        <thead>
          <tr><th>통계</th><th>{{ chart.x_label || 'X' }}</th><th>{{ chart.y_label || 'Y' }}</th></tr>
        </thead>
        <tbody>
          <tr v-for="s in ['mean','median','min','max','std']" :key="s">
            <td>{{ {mean:'평균',median:'중앙값',min:'최솟값',max:'최댓값',std:'표준편차'}[s] }}</td>
            <td>{{ numStat((chart.points||[]).map(p=>p.x), s) }}</td>
            <td>{{ numStat((chart.points||[]).map(p=>p.y), s) }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ⑤ 로지스틱 회귀 S-곡선 -->
    <template v-else-if="chart.type === 'logistic_scatter'">
      <div class="legend-row">
        <div class="legend-item"><span class="dot" style="background:rgba(74,158,255,0.8)"></span><span>{{ chart.binary_col }}=0 (음성)</span></div>
        <div class="legend-item"><span class="dot" style="background:rgba(255,82,103,0.8)"></span><span>{{ chart.binary_col }}=1 (양성)</span></div>
        <div class="legend-item"><span class="line-seg" style="background:#3DDBC9"></span><span>로지스틱 S-곡선</span></div>
      </div>
      <div class="canvas-area tall">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt">
        <thead><tr><th>통계</th><th>{{ chart.x_label || 'X' }} (독립변수)</th></tr></thead>
        <tbody>
          <tr v-for="s in ['mean','median','min','max','std']" :key="s">
            <td>{{ {mean:'평균',median:'중앙값',min:'최솟값',max:'최댓값',std:'표준편차'}[s] }}</td>
            <td>{{ numStat((chart.points||[]).map(p=>p.x), s) }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ⑦ 군집 산점도 -->
    <template v-else-if="chart.type === 'cluster_scatter'">
      <div class="legend-row">
        <div v-for="(name, i) in clusterNames()" :key="name" class="legend-item">
          <span class="dot" :style="{ background: COLORS[i % COLORS.length] }"></span>
          <span>{{ name }}</span>
          <span class="pct">{{ clusterSize(name) }}건</span>
        </div>
      </div>
      <div class="canvas-area tall">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <table class="dt" v-if="chart.centroids?.length">
        <thead><tr><th>군집</th><th>중심 {{ chart.x_label || 'X' }}</th><th>중심 {{ chart.y_label || 'Y' }}</th><th>데이터 수</th></tr></thead>
        <tbody>
          <tr v-for="c in chart.centroids" :key="c.cluster">
            <td>{{ c.cluster }}</td><td>{{ c.x }}</td><td>{{ c.y }}</td><td>{{ clusterSize(c.cluster) }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <!-- ⑥ 매트릭스 히트맵 (교차분석 / 코호트 리텐션, chartjs-chart-matrix) -->
    <template v-else-if="chart.type === 'matrix_heatmap'">
      <div class="canvas-area heatmap-area" :style="heatmapWrapStyle">
        <canvas ref="canvas" role="img" :aria-label="chart.title"></canvas>
      </div>
      <div class="hm-legend">
        <span class="hm-legend-label">낮음</span>
        <div class="hm-legend-bar"></div>
        <span class="hm-legend-label">높음</span>
      </div>
    </template>

  </div>
</template>

<style scoped>
.sc-wrap { padding: 4px 16px 16px; }

.legend-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-bottom: 10px;
}

.legend-item {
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

.line-seg {
  width: 18px;
  height: 2px;
  display: inline-block;
  flex-shrink: 0;
  border-radius: 2px;
}

.pct { color: var(--text-3); font-size: 11px; }

.canvas-area {
  position: relative;
  height: 280px;
  margin-bottom: 12px;
}
.canvas-area.tall { height: 340px; }
.canvas-area.donut-h { height: 260px; }

/* 데이터 테이블 */
.dt {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  margin-top: 4px;
}
.dt th, .dt td {
  border-bottom: 1px solid var(--border);
  padding: 7px 8px;
  text-align: left;
}
.dt th { color: var(--text-3); font-weight: 600; }
.dt td.pos { color: #3DDBC9; }
.dt td.neg { color: #FF5267; }

/* 매트릭스 히트맵 범례 */
.hm-legend {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  justify-content: flex-end;
}
.hm-legend-label { font-size: 11px; color: var(--text-3); }
.hm-legend-bar {
  width: 100px;
  height: 8px;
  border-radius: 4px;
  background: linear-gradient(90deg, rgba(83,74,183,0.10), rgba(83,74,183,0.9));
}
</style>
