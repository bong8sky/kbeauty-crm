<script setup>
defineProps({
  label: String,
  value: [String, Number],
  unit:  String,
  sub:   String,
  variant: String, // 'danger' | 'pos' | 'neg' | default
  tier: String,    // 'primary' (28px large) | default (24px)
})
</script>

<template>
  <div class="kpi-card" :class="[variant, tier]">
    <div class="kc-label">{{ label }}</div>
    <div class="kc-value">{{ value }}<small v-if="unit">{{ unit }}</small></div>
    <div v-if="sub" class="kc-sub">{{ sub }}</div>
  </div>
</template>

<style scoped>
.kpi-card {
  background: var(--surface-2);
  border-radius: 10px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.kc-label {
  font-size: 11.5px;
  color: var(--text-3);
  font-weight: 500;
}
.kc-value {
  font-size: 24px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  line-height: 1.2;
}
.kc-value small {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-3);
  margin-left: 2px;
}
.kc-sub {
  font-size: 11.5px;
  color: var(--text-3);
  margin-top: 2px;
}
/* primary tier */
.kpi-card.primary { padding: 20px 20px; }
.kpi-card.primary .kc-value { font-size: 28px; }
.kpi-card.primary .kc-label { font-size: 12px; }
/* meta tier */
.kpi-card.meta { padding: 12px 14px; opacity: 0.85; }
.kpi-card.meta .kc-value { font-size: 18px; }
.kpi-card.meta .kc-label { font-size: 11px; }
/* variants */
.kpi-card.neg .kc-value,
.kpi-card.danger .kc-value { color: #E24B4A; }
.kpi-card.neg .kc-sub,
.kpi-card.danger .kc-sub   { color: #c74040; }
.kpi-card.pos .kc-value    { color: var(--mint); }
.kpi-card.pos .kc-sub      { color: #2eaa97; }
</style>
