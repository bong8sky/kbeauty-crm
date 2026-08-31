export const INTEGRATED_SOLUTION_STORAGE_KEY = 'integrated_solution_cache'

export function parseSolutions(solutionsText) {
  if (!solutionsText) return []
  const blocks = solutionsText.split(/\n(?=\d+\.\s)/).filter(Boolean)
  return blocks.map((block, idx) => {
    const get = (key) => {
      const m = block.match(new RegExp(`${key}:\\s*([\\s\\S]+?)(?=\\n\\s*[가-힣a-zA-Z0-9]+:|$)`))
      return m ? m[1].trim() : ''
    }
    return {
      idx,
      num          : idx + 1,
      title        : get('솔루션명'),
      targetSegment: get('대상세그먼트'),
      customerBasis: get('고객근거'),
      opinionBasis : get('여론근거'),
      insight      : get('교차인사이트'),
      action       : get('제안액션'),
      effect       : get('예상효과'),
    }
  })
}

// 세그먼트 라벨(예: 'VIP', '이탈위험')에 해당하는 솔루션을 찾는다.
// "대상세그먼트" 필드가 정확히 일치하면 그것을 우선 사용하고,
// (구버전 캐시처럼) 필드가 없으면 본문 텍스트에서 라벨을 검색해 대체한다.
export function solutionsForSegment(solutions, label) {
  if (!label) return []
  const exact = solutions.filter((s) => s.targetSegment === label)
  if (exact.length) return exact
  return solutions.filter((s) =>
    `${s.title} ${s.customerBasis} ${s.insight} ${s.action}`.includes(label),
  )
}

export function loadIntegratedSolutionCache() {
  try {
    const raw = localStorage.getItem(INTEGRATED_SOLUTION_STORAGE_KEY)
    if (!raw) return null
    const { solutions, customerSummary, generatedAt } = JSON.parse(raw)
    return {
      solutions      : solutions || null,
      customerSummary: customerSummary || null,
      generatedAt    : generatedAt || null,
    }
  } catch (_) {
    return null
  }
}
