content = open('c:/Users/SSAFY/Downloads/받아라_/frontend/src/views/BiDashboardView.vue', encoding='utf-8').read()

# Find the style section to keep
style_start = content.index('<style scoped>')
script_end = content.index('</script>') + len('</script>')
script_part = content[:script_end]
style_part = content[style_start:]

new_template = '''
<template>
  <CrmLayout title="BI 대시보드">
    <div v-if="loading" class="state-msg">로딩 중…</div>
    <div v-else-if="error" class="state-msg">{{ error }}</div>
    <div v-else-if="!d?.has_data" class="state-msg">
      데이터가 없습니다. CSV를 먼저 업로드하세요.
    </div>

    <template v-else>
      <div class="page-container bi-page">

        <!-- 데이터 요약 -->
        <div class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#888780"></div>
            데이터 요약
          </div>
          <div class="overview-bar">
            <div class="ov-item">
              <span class="ov-label">파일명</span>
              <span class="ov-val file-name">{{ d.csv_overview?.file_name || '-' }}</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">전체 행</span>
              <span class="ov-val">{{ (d.csv_overview?.row_count || 0).toLocaleString() }}행</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">컬럼 수</span>
              <span class="ov-val">{{ d.csv_overview?.col_count || 0 }}개</span>
            </div>
            <div class="ov-item">
              <span class="ov-label">인식된 고객</span>
              <span class="ov-val" :class="d.has_customer_data ? 'val-ok' : 'val-warn'">
                {{ d.has_customer_data ? (d.csv_overview?.customer_count || 0).toLocaleString() + '명' : 'name/email 컬럼 없음' }}
              </span>
            </div>
          </div>
          <div v-if="!d.has_customer_data" class="no-crm-banner" style="margin-top:12px">
            <strong>CRM 분석 컬럼을 인식하지 못했습니다.</strong>
            CSV에 <code>name</code>, <code>email</code> 컬럼이 있어야 고객 데이터가 인식됩니다.
            아래 결측치 품질 점검은 원본 CSV 기준으로 표시됩니다.
          </div>
        </div>

        <!-- 세그먼트 분포 -->
        <div
          v-if="d.has_customer_data && (d.segment_dist?.labels?.length || d.churn_data?.labels?.length)"
          class="section-card"
        >
          <div class="section-header">
            <div class="section-accent" style="background:#378ADD"></div>
            세그먼트 분포
          </div>
          <div class="row-2">
            <div v-if="d.segment_dist?.labels?.length" class="inner-panel">
              <div class="inner-panel-h">세그먼트 분포</div>
              <div class="chart-area doughnut-area">
                <canvas ref="c1" role="img" aria-label="세그먼트별 고객 분포 도넛 차트"></canvas>
              </div>
              <div class="legend">
                <div v-for="(lbl, i) in d.segment_dist.labels" :key="i" class="legend-item">
                  <span class="dot" :style="{ background: d.segment_dist.colors?.[i] }"></span>
                  <span>{{ lbl }}</span>
                  <span class="legend-val">
                    {{ d.segment_dist.data?.[i] }}명
                    ({{ pct(d.segment_dist.data?.[i], d.segment_dist.total) }}%)
                  </span>
                </div>
              </div>
            </div>
            <div v-if="d.churn_data?.labels?.length" class="inner-panel">
              <div class="inner-panel-h">세그먼트별 이탈위험 분석</div>
              <div class="legend">
                <div class="legend-item"><span class="dot" style="background:#1D9E75"></span><span>유지 고객</span></div>
                <div class="legend-item"><span class="dot" style="background:#D85A30"></span><span>이탈위험</span></div>
              </div>
              <div class="chart-area">
                <canvas ref="c2" role="img" aria-label="세그먼트별 이탈위험 비율 100% 스택 막대 차트"></canvas>
              </div>
            </div>
          </div>
        </div>

        <!-- 구매 경과일 분포 -->
        <div v-if="d.has_customer_data && d.numeric_summary?.count > 0" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#1D9E75"></div>
            구매 경과일 분포
          </div>
          <div class="kpi-grid kpi-grid-3" style="margin-bottom:16px">
            <div class="metric-card">
              <span class="mc-label">평균</span>
              <span class="mc-val">{{ d.numeric_summary.mean }}<small>일</small></span>
            </div>
            <div class="metric-card">
              <span class="mc-label">중앙값</span>
              <span class="mc-val">{{ d.numeric_summary.median }}<small>일</small></span>
            </div>
            <div class="metric-card">
              <span class="mc-label">표준편차</span>
              <span class="mc-val">{{ d.numeric_summary.std }}<small>일</small></span>
            </div>
          </div>
          <div class="chart-area">
            <canvas ref="c3" role="img" aria-label="구매 경과일 구간별 고객 수 히스토그램"></canvas>
          </div>
          <p v-if="d.numeric_summary.is_right_skewed" class="insight warn">
            ⚠ 평균({{ d.numeric_summary.mean }}일) > 중앙값({{ d.numeric_summary.median }}일): 우측 꼬리가 긴 분포 — 장기 미구매 고객이 평균을 끌어올리고 있습니다.
          </p>
        </div>

        <!-- 월별 신규 가입 -->
        <div v-if="d.has_customer_data && d.monthly_signups?.data?.length" class="section-card">
          <div class="section-header">
            <div class="section-accent" style="background:#378ADD"></div>
            월별 신규 가입 추세
          </div>
          <div class="chart-area tall">
            <canvas ref="c4" role="img" aria-label="월별 신규 고객 가입 수 라인 차트"></canvas>
          </div>
        </div>

        <!-- 데이터 품질 분석 -->
        <div
          v-if="(d.has_customer_data && d.crosstab?.available) || d.missing_rates?.data?.length"
          class="section-card"
        >
          <div class="section-header">
            <div class="section-accent" style="background:#1D9E75"></div>
            데이터 품질 분석
          </div>
          <div class="row-2">
            <div v-if="d.has_customer_data && d.crosstab?.available" class="inner-panel">
              <div class="inner-panel-h">피부타입 × 관심사 교차분석</div>
              <div class="legend">
                <div v-for="ds in d.crosstab.datasets" :key="ds.label" class="legend-item">
                  <span class="dot" :style="{ background: ds.color }"></span>
                  <span>{{ ds.label }}</span>
                </div>
              </div>
              <div class="chart-area">
                <canvas ref="c5" role="img" aria-label="피부타입별 관심사 분포 100% 스택 막대 차트"></canvas>
              </div>
            </div>
            <div v-if="d.missing_rates?.data?.length" class="inner-panel">
              <div class="inner-panel-h">결측치 품질 점검</div>
              <div class="legend">
                <div class="legend-item"><span class="dot" style="background:#D85A30"></span><span>결측 10% 초과</span></div>
                <div class="legend-item"><span class="dot" style="background:#1D9E75"></span><span>정상</span></div>
              </div>
              <div class="chart-area" :style="missingWrapStyle">
                <canvas ref="c6" role="img" aria-label="컬럼별 결측률 가로 막대 차트"></canvas>
              </div>
              <div v-if="d.missing_rates.advice" class="advice-card">{{ d.missing_rates.advice }}</div>
            </div>
          </div>
        </div>

      </div><!-- /page-container -->
    </template>
  </CrmLayout>
</template>
'''

new_style = '''<style scoped>
.bi-page { padding-top: 20px; }

.row-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
@media (max-width: 768px) { .row-2 { grid-template-columns: 1fr; } }

.inner-panel {
  background: var(--surface-2);
  border-radius: 10px;
  padding: 16px;
}
.inner-panel-h {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
  margin-bottom: 12px;
}

/* CSV 개요 */
.overview-bar {
  display: flex;
  gap: 0;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
}
.ov-item {
  flex: 1;
  padding: 14px 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  border-right: 1px solid var(--border);
}
.ov-item:last-child { border-right: none; }
.ov-label { font-size: 11px; color: var(--text-3); font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }
.ov-val { font-size: 16px; font-weight: 700; color: var(--text); }
.ov-val.file-name { font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.val-ok { color: #3DDBC9; }
.val-warn { color: #FF9D2E; font-size: 12px; font-weight: 600; }

.no-crm-banner {
  background: rgba(255,157,46,0.08);
  border: 1px solid rgba(255,157,46,0.35);
  border-radius: 10px;
  padding: 12px 16px;
  font-size: 13px;
  color: var(--text-2);
  line-height: 1.6;
}
.no-crm-banner strong { color: #FF9D2E; }
.no-crm-banner code {
  background: rgba(255,157,46,0.15);
  border-radius: 4px;
  padding: 1px 5px;
  font-size: 12px;
  color: #FFB78A;
}

.chart-area {
  height: 260px;
  position: relative;
}
.chart-area.tall { height: 300px; }
.doughnut-area { height: 220px; }

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding-bottom: 10px;
}
.legend-item { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-2); }
.dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.legend-val { color: var(--text-3); margin-left: 2px; }

.metric-card {
  background: var(--surface-2);
  border: 1px solid var(--border-2);
  border-radius: 8px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.mc-label { font-size: 13px; color: var(--text-3); }
.mc-val { font-size: 24px; font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums; }
.mc-val small { font-size: 13px; font-weight: 400; color: var(--text-3); margin-left: 2px; }

.insight {
  font-size: 12px;
  line-height: 1.5;
  background: var(--surface-2);
  border-radius: 6px;
  padding: 8px 12px;
  color: var(--text-2);
  margin-top: 12px;
}
.insight.warn { color: #FFB78A; border-left: 3px solid #FF9D2E; }

.advice-card {
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-2);
  background: var(--surface-2);
  border-radius: 6px;
  padding: 8px 12px;
  border-left: 3px solid #FF9D2E;
}
.state-msg { padding: 60px; text-align: center; color: var(--text-3); font-size: 14px; }
</style>
'''

result = script_part + '\n' + new_template + '\n' + new_style
open('c:/Users/SSAFY/Downloads/받아라_/frontend/src/views/BiDashboardView.vue', 'w', encoding='utf-8').write(result)
print('done')
