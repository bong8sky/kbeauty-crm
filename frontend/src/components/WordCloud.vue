<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'

const props = defineProps({
  words: { type: Array, default: () => [] }, // [{ word, count }]
  palette: { type: Array, default: () => ['#3DDBC9', '#4A9EFF', '#9F7CFF'] },
  height: { type: Number, default: 280 },
  maxWords: { type: Number, default: 60 },
})

const containerRef = ref(null)
const placed = ref([])
let resizeObserver = null

function intersects(a, b) {
  return !(a.x + a.w < b.x || b.x + b.w < a.x || a.y + a.h < b.y || b.y + b.h < a.y)
}

function layout() {
  const el = containerRef.value
  if (!el) return
  const width = el.clientWidth
  const height = props.height
  if (!width || !props.words.length) {
    placed.value = []
    return
  }

  const items = [...props.words]
    .sort((a, b) => b.count - a.count)
    .slice(0, props.maxWords)

  const counts = items.map((w) => w.count)
  const maxCount = Math.max(...counts)
  const minCount = Math.min(...counts)
  const minSize = 13
  const maxSize = Math.min(52, Math.max(26, width / 13))

  function sizeFor(count) {
    if (maxCount === minCount) return (minSize + maxSize) / 2
    return minSize + ((count - minCount) / (maxCount - minCount)) * (maxSize - minSize)
  }

  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')

  const cx = width / 2
  const cy = height / 2
  const boxes = []
  const result = []

  items.forEach((item, i) => {
    const fontSize = sizeFor(item.count)
    ctx.font = `700 ${fontSize}px Pretendard, 'Apple SD Gothic Neo', sans-serif`
    const textW = ctx.measureText(item.word).width + 4
    const textH = fontSize * 1.1
    const w = textW
    const h = textH

    let box = null
    const maxRadius = Math.max(width, height)
    for (let radius = 0; radius <= maxRadius && !box; radius += 5) {
      const angleStep = radius === 0 ? Math.PI * 2 : Math.max(0.12, 8 / radius)
      for (let angle = 0; angle < Math.PI * 2; angle += angleStep) {
        const x = cx + radius * Math.cos(angle) - w / 2
        const y = cy + radius * Math.sin(angle) * 0.72 - h / 2
        if (x < 0 || y < 0 || x + w > width || y + h > height) continue
        const candidate = { x, y, w, h }
        if (!boxes.some((b) => intersects(b, candidate))) {
          box = candidate
          break
        }
      }
    }
    if (!box) return

    boxes.push(box)
    const centerX = box.x + box.w / 2
    const centerY = box.y + box.h / 2
    result.push({
      word: item.word,
      count: item.count,
      style: {
        left: `${centerX - textW / 2}px`,
        top: `${centerY - textH / 2}px`,
        fontSize: `${fontSize}px`,
        color: props.palette[i % props.palette.length],
      },
    })
  })

  placed.value = result
}

onMounted(() => {
  nextTick(layout)
  resizeObserver = new ResizeObserver(() => layout())
  if (containerRef.value) resizeObserver.observe(containerRef.value)
})
onUnmounted(() => resizeObserver?.disconnect())
watch(() => props.words, () => nextTick(layout), { deep: true })
</script>

<template>
  <div ref="containerRef" class="wordcloud" :style="{ height: height + 'px' }">
    <span
      v-for="item in placed"
      :key="item.word"
      class="wc-word"
      :style="item.style"
      :title="`${item.word} · ${item.count}회`"
    >{{ item.word }}</span>
    <p v-if="!placed.length" class="wc-empty">표시할 키워드가 없습니다.</p>
  </div>
</template>

<style scoped>
.wordcloud {
  position: relative;
  width: 100%;
  overflow: hidden;
}
.wc-word {
  position: absolute;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  user-select: none;
  cursor: default;
  transition: opacity 0.15s;
}
.wc-word:hover { opacity: 0.65; }
.wc-empty {
  position: absolute;
  top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  margin: 0;
  font-size: 12.5px;
  color: var(--text-4);
}
</style>
