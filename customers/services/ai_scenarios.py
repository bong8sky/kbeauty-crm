"""GPT 추천 시나리오 파싱 + 시나리오별 분석 대시보드 생성.

통계 근거:
- 피어슨 r 유의성: t = r*sqrt(n-2)/sqrt(1-r**2), df=n-2  (PSU STAT501)
- 카이제곱 + Cramér's V: V=sqrt(chi2/(n*min(r-1,c-1)))  (Cohen, 1988)
- ANOVA 효과 크기: eta2=SS_between/SS_total  (Cohen, 1988: eta2>=.14=큰, >=.06=중, >=.01=작음)
- K-means: 연속형 수치 변수만 유효  (Hartigan & Wong, 1979)
- Spearman rho: 비모수 순위 상관, 이상치·비정규 분포에 강건
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from statistics import mean

import openai

from customers.models import CSVDataRow, UploadedCSV


# ── 파싱 ────────────────────────────────────────────────────────────────────

def parse_recommendation_scenarios(text: str, fallback_rules: list[dict] | None = None) -> list[dict]:
    scenarios: list[dict] = []
    if text:
        pattern = re.compile(
            r"(?P<idx>\d+)\.\s*분석명:\s*(?P<title>.+?)\n\s*컬럼:\s*(?P<columns>.+?)\n\s*분석기법:\s*(?P<method>.+?)\n\s*목적:\s*(?P<purpose>.+?)(?=\n\d+\.\s*분석명:|\Z)",
            re.S,
        )
        for i, m in enumerate(pattern.finditer(text), start=1):
            cols = [c.strip() for c in m.group("columns").split(",") if c.strip()]
            scenarios.append(
                {
                    "id": i,
                    "title": m.group("title").strip(),
                    "columns": cols,
                    "method": m.group("method").strip(),
                    "purpose": m.group("purpose").strip(),
                }
            )

    if scenarios:
        return scenarios

    rules = fallback_rules or []
    for i, r in enumerate(rules, start=1):
        raw_cols = r.get("columns") or r.get("required_columns") or []
        if isinstance(raw_cols, str):
            cols = [c.strip() for c in raw_cols.split(",") if c.strip()]
        else:
            cols = [str(c).strip() for c in raw_cols if str(c).strip()]
        scenarios.append(
            {
                "id": i,
                "title": r.get("title", f"추천 시나리오 {i}"),
                "columns": cols,
                "method": r.get("method", "빈도 분석"),
                "purpose": r.get("purpose", "핵심 패턴 확인"),
            }
        )
    return scenarios


# ── GPT 인사이트 변환 ──────────────────────────────────────────────────────

def _gpt_client():
    return openai.OpenAI(
        api_key=os.getenv("api_key"),
        base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
    )


def _local_summary(scenario: dict, insights: list[str]) -> str:
    """GPT 없이 Python으로 보장하는 기본 요약.
    수치가 포함된 인사이트를 우선 선택해 자연스럽게 연결한다.
    """
    if not insights:
        return scenario.get("purpose", "")
    # 수치(숫자)가 포함된 인사이트를 앞으로 정렬
    with_nums = [i for i in insights if any(c.isdigit() for c in i)]
    top = (with_nums + [i for i in insights if i not in with_nums])[:2]
    if len(top) >= 2:
        first = top[0].rstrip(".")
        second = top[1][0].lower() + top[1][1:] if top[1] else ""
        return f"{first}. 또한 {second}"
    return top[0]


def make_ai_summary(scenario: dict, insights: list[str]) -> str:
    """GPT로 핵심 요약 1~2문장 생성. 실패 시 Python 기본 요약으로 폴백."""
    if not insights:
        return ""
    fallback = _local_summary(scenario, insights)
    try:
        insights_text = "\n".join(f"- {ins}" for ins in insights)
        prompt = (
            f"아래는 '{scenario.get('title', '')}' ({scenario.get('method', '')}) 분석 결과입니다.\n\n"
            f"{insights_text}\n\n"
            "위 항목들을 모두 종합해 마케팅 담당자가 즉시 활용할 수 있는 핵심 결론을 "
            "수치를 포함해 1~2문장으로 요약하세요. 각 항목을 단순 나열하지 말고 "
            "전체 패턴에서 가장 중요한 시사점을 한 문단으로 서술하세요. 한국어로만 작성하세요."
        )
        resp = _gpt_client().chat.completions.create(
            model="gpt-5.4",
            max_completion_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        result = resp.choices[0].message.content.strip()
        result = re.sub(r"^(요약|핵심|결론|Summary)[:：]\s*", "", result, flags=re.I).strip()
        return result or fallback
    except Exception:
        return fallback



# ── 메인 분산 ──────────────────────────────────────────────────────────────

QUALITY_THRESHOLD = 85.0  # 정확도/설명력 최소 기준 (%)


def _tag_actual_method(result: dict, actual: str) -> dict:
    """fallback으로 다른 분석 기법이 실제로 사용됐을 때, 가장 안쪽(가장 정확한) 기법명을 보존."""
    result.setdefault("_actual_method", actual)
    return result


def _quality_gate(dashboard: dict, method_type: str, actual_method: str | None = None) -> dict:
    """
    Stage 2: 분석 결과 품질 검토 (Cohen, 1988 기준).

    - prediction (로지스틱 회귀): 단순 정확도 >= 85%
    - regression (선형 회귀):     설명력(R2) >= 85%
    - comparison (ANOVA/t-검정): eta2 >= 0.06  (중간 이상 효과 크기)
    - crosstab  (카이제곱):       Cramer V >= 0.10 (소 이상 효과 크기)
    - frequency (2변수 교차):     Cramer V >= 0.10 (1변수 분포는 기준 미적용)
    - 그 외 기법 (시계열·군집 등): 기준 미적용 -> 항상 통과

    요청한 기법(method_type)과 실제로 수행된 기법(actual_method)이 다르면
    (즉, 데이터 구조 부족으로 다른/더 단순한 기법으로 대체된 경우) — 변수 간 관계를
    분석할 의미가 없는 것으로 보고 즉시 탈락시킨다. 단, prediction → comparison,
    cluster → crosstab 처럼 여전히 통계적으로 유효한 대체 기법인 경우는
    그 기법의 기준으로 이어서 검증한다.
    """
    LEGITIMATE_SUBSTITUTES = ("comparison", "crosstab")
    actual = actual_method or method_type
    if actual != method_type and actual not in LEGITIMATE_SUBSTITUTES:
        return {
            "passed": False,
            "metric_name": "데이터 구조 적합성",
            "metric_value": None,
            "threshold": None,
        }
    method_type = actual

    cards = {c["label"]: c["value"] for c in dashboard.get("summary_cards", [])}

    if method_type == "prediction":
        raw = cards.get("단순 정확도 (P≥0.5)", "")
        try:
            val = float(str(raw).replace("%", "").strip())
            return {
                "passed": val >= QUALITY_THRESHOLD,
                "metric_name": "단순 정확도",
                "metric_value": round(val, 1),
                "threshold": QUALITY_THRESHOLD,
            }
        except (ValueError, TypeError):
            pass

    elif method_type == "regression":
        raw = cards.get("설명력", "")
        try:
            val = float(str(raw).replace("%", "").strip())
            return {
                "passed": val >= QUALITY_THRESHOLD,
                "metric_name": "설명력 (R²)",
                "metric_value": round(val, 1),
                "threshold": QUALITY_THRESHOLD,
            }
        except (ValueError, TypeError):
            pass

    elif method_type == "comparison":
        # eta2 >= 0.06 = 중간 이상 효과 크기 (Cohen, 1988)
        raw = cards.get("η² (효과 크기)", "")
        try:
            val = float(str(raw).split()[0].strip())
            threshold = 0.06
            return {
                "passed": val >= threshold,
                "metric_name": "η² (효과 크기)",
                "metric_value": round(val, 3),
                "threshold": threshold,
            }
        except (ValueError, TypeError):
            pass

    elif method_type == "crosstab":
        # Cramer V >= 0.10 = 소 이상 효과 크기 (Cohen, 1988)
        raw = cards.get("Cramér's V", "")
        try:
            val = float(str(raw).split()[0].strip())
            threshold = 0.10
            return {
                "passed": val >= threshold,
                "metric_name": "Cramér's V",
                "metric_value": round(val, 3),
                "threshold": threshold,
            }
        except (ValueError, TypeError):
            pass

    elif method_type == "frequency":
        # 2변수 교차(빈도) 분포일 때만 Cramér's V로 연관성 검증. 1변수 분포는 기준 미적용.
        raw = cards.get("Cramér's V", "")
        if raw:
            try:
                val = float(str(raw).split()[0].strip())
                threshold = 0.10
                return {
                    "passed": val >= threshold,
                    "metric_name": "Cramér's V",
                    "metric_value": round(val, 3),
                    "threshold": threshold,
                }
            except (ValueError, TypeError):
                pass

    # timeseries / cluster / 단일변수 frequency -> 기준 미적용, 항상 통과
    return {"passed": True, "metric_name": None, "metric_value": None, "threshold": None}

def filter_passing_scenarios(
    upload: UploadedCSV,
    initial_scenarios: list[dict],
    meta: dict,
    max_retries: int = 5,
) -> list[dict]:
    """
    Stage 2 품질 검증 파이프라인.
    - 후보 중 정확도/설명력 ≥ 85% 시나리오만 선별
    - 3개 미달 시 GPT 재추천으로 보완 (max_retries 회, 기본 5회)
    - 반복 실패 시 정확도 기준이 없는 기법(시계열·교차·비교·군집)을 명시적으로 요청
    - 절대로 기준 미달 시나리오를 반환하지 않음
    """
    from customers.services.recommender import recommend_with_gpt

    CACHE_VERSION = "v12"
    passed: list[dict] = []
    failed_info: list[dict] = []
    pre_cached: dict[str, dict] = {}
    # 연속 실패 횟수 추적 — 2회 이상 실패 시 "정확도 없는 기법만" 요청
    consecutive_fail_rounds = 0

    def _run(scenario: dict) -> bool:
        try:
            dashboard = build_scenario_dashboard(upload, scenario, generate_ai_summary=False)
            gate = dashboard.get("quality_gate", {"passed": True})
            if gate["passed"]:
                passed.append(scenario)
                dashboard["_v"] = CACHE_VERSION
                pre_cached[str(len(passed))] = dashboard
                return True
            failed_info.append({
                "title": scenario.get("title", ""),
                "method": scenario.get("method", ""),
                "columns": scenario.get("columns", []),
                "metric_name": gate.get("metric_name", ""),
                "metric_value": gate.get("metric_value"),
                "threshold": gate.get("threshold"),
            })
            return False
        except Exception:
            return False

    for s in initial_scenarios:
        _run(s)

    retries = 0
    while len(passed) < 3 and retries < max_retries:
        retries += 1
        prev_count = len(passed)
        try:
            # 2라운드 이상 실패 지속 → 정확도 기준 없는 기법만 요청
            force_no_regression = consecutive_fail_rounds >= 2
            retry_text = recommend_with_gpt(meta, retry_context={
                "failed": failed_info,
                "passed_titles": [s["title"] for s in passed],
                "needed": 3 - len(passed),
                "force_no_regression": force_no_regression,
                "retry_round": retries,
            })
            new_candidates = parse_recommendation_scenarios(retry_text)
            for s in new_candidates:
                if len(passed) >= 3:
                    break
                _run(s)
        except Exception:
            pass

        if len(passed) == prev_count:
            consecutive_fail_rounds += 1
        else:
            consecutive_fail_rounds = 0

    # 최종 순번 재배정 (1, 2, 3...)
    for i, s in enumerate(passed, start=1):
        s["id"] = i

    # 캐시 저장 (최종 ID 기준)
    new_cache: dict[str, dict] = {}
    for i in range(1, len(passed) + 1):
        if str(i) in pre_cached:
            new_cache[str(i)] = pre_cached[str(i)]

    upload.scenario_dashboard_cache = new_cache
    upload.save(update_fields=["scenario_dashboard_cache"])

    # 기준 미달 시나리오는 절대 반환하지 않음 — passed가 비어도 그대로 반환
    return passed


def build_scenario_dashboard(upload: UploadedCSV | None, scenario: dict, generate_ai_summary: bool = True) -> dict:
    if not upload:
        return {"summary_cards": [], "charts": [], "insights": ["활성화된 업로드 데이터가 없습니다."], "ai_summary": ""}

    rows = list(CSVDataRow.objects.filter(upload=upload).values_list("data", flat=True)[:1500])
    if not rows:
        return {"summary_cards": [], "charts": [], "insights": ["분석할 데이터 행이 없습니다."], "ai_summary": ""}

    method = (scenario.get("method") or "").lower().strip()
    title = (scenario.get("title") or "").lower().strip()
    purpose = (scenario.get("purpose") or "").lower().strip()
    columns = scenario.get("columns") or []
    method_type = _classify_method(method, title, purpose)

    if method_type == "regression":
        result = _build_regression_dashboard(rows, columns, scenario)
    elif method_type == "timeseries":
        result = _build_timeseries_dashboard(rows, columns, scenario)
    elif method_type == "cluster":
        result = _build_cluster_dashboard(rows, columns, scenario)
    elif method_type == "crosstab":
        result = _build_crosstab_dashboard(rows, columns, scenario)
    elif method_type == "comparison":
        result = _build_comparison_dashboard(rows, columns, scenario)
    elif method_type == "prediction":
        result = _build_prediction_dashboard(rows, columns, scenario)
    else:
        result = _build_frequency_dashboard(rows, columns, scenario)

    # Stage 2: 정확도 품질 검토 (요청 기법과 실제 수행 기법이 다르면 — fallback 여부 반영)
    result["quality_gate"] = _quality_gate(result, method_type, result.get("_actual_method"))
    # 품질 필터링 중에는 GPT 호출 생략 — 사용자가 시나리오를 열 때 생성됨
    result["ai_summary"] = make_ai_summary(scenario, result.get("insights", [])) if generate_ai_summary else ""
    return result


def _classify_method(method: str, title: str = "", purpose: str = "") -> str:
    def _norm(s: str) -> str:
        return s.replace(" ", "").replace("·", "").replace("/", "").replace("-", "").lower()

    combined = _norm(method) + _norm(title) + _norm(purpose)

    # ※ 로지스틱을 선형 회귀보다 먼저 검사 — "로지스틱 회귀"에 "회귀"가 포함되므로 순서가 중요
    if any(k in combined for k in ("로지스틱", "logistic", "이탈예측", "이탈방지")):
        return "prediction"

    if any(k in combined for k in (
        "회귀", "regression", "상관", "correlation",
        "피어슨", "pearson", "스피어만", "spearman",
        "선형회귀", "r²", "r2", "결정계수",
    )):
        return "regression"

    # 군집 키워드는 시계열보다 먼저 검사: "월별 구매 군집화" 같은 경우 오분류 방지
    if any(k in combined for k in (
        "군집", "클러스터", "cluster", "kmeans", "k평균",
        "kmedoids", "dbscan", "계층적군집",
    )):
        return "cluster"

    if any(k in combined for k in (
        "시계열", "timeseries", "추세", "trend",
        "월별", "이동평균", "movingaverage", "계절성",
    )):
        return "timeseries"

    if any(k in combined for k in (
        "교차", "crosstab", "카이제곱", "chisquare", "chi2",
        "피셔", "fisher", "연관규칙", "apriori", "장바구니",
        "독립성검정", "cramér", "cramer",
    )):
        return "crosstab"

    if any(k in combined for k in (
        "t검정", "ttest", "anova",
        "분산분석",
        "mannwhitney", "kruskal", "wilcoxon",
        "집단비교", "그룹비교", "독립표본", "평균비교",
        "히스토그램", "기술통계", "분포분석",
    )):
        return "comparison"

    return "frequency"


# ── 공통 유틸 ─────────────────────────────────────────────────────────────

def _as_float(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _pick_identity_cols(sample_keys: set[str], max_cols: int = 2) -> list[str]:
    """군집 멤버 표시용 식별 컬럼(이름/이메일/ID 등) 후보를 우선순위로 선택."""
    priority_patterns = [
        ("이름", "성명", "고객명", "닉네임", "name"),
        ("이메일", "메일", "email"),
        ("고객id", "회원번호", "고객번호", "customer_id", "user_id", "id"),
        ("연락처", "전화", "휴대폰", "phone"),
    ]
    picked = []
    for patterns in priority_patterns:
        for key in sample_keys:
            if key in picked:
                continue
            low = key.lower()
            if any(p in low for p in patterns):
                picked.append(key)
                break
        if len(picked) >= max_cols:
            break
    return picked


def _is_id_like(name: str) -> bool:
    """ID·코드성 컬럼은 수치 분석에서 제외."""
    n = name.lower()
    return (
        n in ("id", "customer_id", "user_id", "member_id", "order_id", "product_id", "idx", "index")
        or n.endswith("_id")
        or n.endswith("_no")
        or n.endswith("_num")
        or n.endswith("_code")
    )


def _pick_numeric_cols(rows: list[dict], preferred: list[str]) -> list[str]:
    sample_keys = list(rows[0].keys()) if rows else []
    ordered = preferred + [k for k in sample_keys if k not in preferred]
    out = []
    for key in ordered:
        if _is_id_like(key):   # ID·코드성 컬럼 제외
            continue
        vals = [_as_float(r.get(key)) for r in rows[:300]]
        ok = [v for v in vals if v is not None]
        if len(ok) >= 20:
            out.append(key)
        if len(out) == 2:
            break
    return out


def _pick_date_col(rows: list[dict], preferred: list[str]) -> str | None:
    candidates = preferred + [k for k in rows[0].keys() if k not in preferred]
    for key in candidates:
        parsed = 0
        for r in rows[:200]:
            if _to_date(r.get(key)):
                parsed += 1
        if parsed >= 20:
            return key
    return None




def _to_date(v):
    if not v:
        return None
    if isinstance(v, datetime):
        return v
    s = str(v).strip()
    fmts = ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y")
    for fmt in fmts:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


# ── 통계 헬퍼 함수들 ──────────────────────────────────────────────────────
# 참고: PSU STAT501, Cohen (1988), Cramér (1946), Hartigan & Wong (1979)

def _rank_avg(vals: list) -> list:
    """평균 순위 부여 (동률 처리 포함). 1-indexed."""
    n = len(vals)
    sorted_idx = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and vals[sorted_idx[j]] == vals[sorted_idx[i]]:
            j += 1
        avg = (i + j - 1) / 2.0 + 1  # 1-indexed 평균 순위
        for k in range(i, j):
            ranks[sorted_idx[k]] = avg
        i = j
    return ranks


def _spearman_r(xs: list, ys: list) -> float:
    """스피어만 순위 상관계수 (비모수, 이상치·비정규 분포에 강건)."""
    n = len(xs)
    if n < 3:
        return 0.0
    rx, ry = _rank_avg(xs), _rank_avg(ys)
    mean_rx = sum(rx) / n
    mean_ry = sum(ry) / n
    num = sum((rx[i] - mean_rx) * (ry[i] - mean_ry) for i in range(n))
    den = math.sqrt(
        sum((r - mean_rx) ** 2 for r in rx) * sum((r - mean_ry) ** 2 for r in ry)
    )
    return num / den if den > 1e-9 else 0.0


def _pearson_t_pvalue(r: float, n: int) -> tuple:
    """피어슨 r 유의성 검정.

    t = r*sqrt(n-2)/sqrt(1-r**2) ~ t(n-2)  (PSU STAT501, Lesson 1.9)
    p값: 정규 근사 (n > 30에서 양호, n <= 30에서는 추정값으로 표시)
    """
    if n <= 2 or abs(r) >= 1.0 - 1e-9:
        return 0.0, "N/A"
    t_stat = r * math.sqrt(n - 2) / math.sqrt(max(1.0 - r ** 2, 1e-9))
    df = n - 2
    # 정규 근사: erfc(|t|/sqrt(2)) = 2*(1-Phi(|t|)) = 양측 p값
    p = math.erfc(abs(t_stat) / math.sqrt(2))
    if df < 30:
        p_str = f"t({df}) = {t_stat:.3f} (소표본, p 추정 {p:.3f} — 통계 소프트웨어 확인 권장)"
    elif p < 0.001:
        p_str = f"t({df}) = {t_stat:.3f}, p < .001 ***"
    elif p < 0.01:
        p_str = f"t({df}) = {t_stat:.3f}, p < .01 **"
    elif p < 0.05:
        p_str = f"t({df}) = {t_stat:.3f}, p = {p:.3f} *"
    else:
        p_str = f"t({df}) = {t_stat:.3f}, p = {p:.3f} (n.s.)"
    return t_stat, p_str


def _chi_square_stats(matrix: dict, row_labels: list, col_labels: list) -> tuple:
    """카이제곱 통계량 및 Cramér's V 계산.

    chi2 = sum((O-E)**2/E),  V = sqrt(chi2 / (n * min(r-1, c-1)))
    참고: Cohen (1988), Cramér (1946)
    효과 크기: V >= 0.5=큰, >= 0.3=중간, >= 0.1=작은, < 0.1=미미
    """
    table = [
        [matrix.get(rl, Counter()).get(cl, 0) for cl in col_labels]
        for rl in row_labels
    ]
    nr, nc = len(table), len(table[0]) if table else 0
    if nr < 2 or nc < 2:
        return 0.0, 0, 0.0, 100.0

    row_totals = [sum(row) for row in table]
    col_totals = [sum(table[i][j] for i in range(nr)) for j in range(nc)]
    n = sum(row_totals)
    if n == 0:
        return 0.0, 0, 0.0, 100.0

    chi2, low_cells = 0.0, 0
    for i in range(nr):
        for j in range(nc):
            exp = row_totals[i] * col_totals[j] / n
            if exp < 5:
                low_cells += 1
            if exp > 0:
                chi2 += (table[i][j] - exp) ** 2 / exp

    df = (nr - 1) * (nc - 1)
    df_min = min(nr - 1, nc - 1)
    cramers_v = math.sqrt(chi2 / (n * df_min)) if n > 0 and df_min > 0 else 0.0
    pct_low = low_cells / (nr * nc) * 100

    return chi2, df, cramers_v, pct_low


def _anova_stats(groups: dict) -> tuple:
    """일원분산분석 (One-way ANOVA): F-통계량 및 eta-squared 효과 크기.

    F = MS_between / MS_within
    eta2 = SS_between / SS_total
    참고: Cohen (1988): eta2 >= 0.14=큰, >= 0.06=중간, >= 0.01=작음
    """
    all_vals = [v for vals in groups.values() for v in vals]
    k = len(groups)
    n = len(all_vals)
    if k < 2 or n <= k:
        return 0.0, k - 1, max(n - k, 1), 0.0

    grand_mean = sum(all_vals) / n

    ss_b = 0.0
    for vals in groups.values():
        if not vals:
            continue
        gm = sum(vals) / len(vals)
        ss_b += len(vals) * (gm - grand_mean) ** 2

    ss_w = 0.0
    for vals in groups.values():
        if len(vals) < 2:
            continue
        gm = sum(vals) / len(vals)
        ss_w += sum((v - gm) ** 2 for v in vals)

    df_b, df_w = k - 1, n - k
    if df_w <= 0 or ss_w < 1e-12:
        return 0.0, df_b, max(df_w, 1), 0.0

    f = (ss_b / df_b) / (ss_w / df_w)
    ss_total = ss_b + ss_w
    eta2 = ss_b / ss_total if ss_total > 0 else 0.0

    return f, df_b, df_w, eta2


def _logistic_sigmoid(z: float) -> float:
    """수치 안정적 시그모이드."""
    z = max(-500.0, min(500.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _logistic_regression(xs: list, ys: list, max_iter: int = 400, lr: float = 0.1) -> tuple:
    """경사하강법으로 로지스틱 회귀 계수 추정 (X Z-score 정규화 포함)."""
    n = len(xs)
    x_mean = mean(xs)
    x_std = math.sqrt(sum((x - x_mean) ** 2 for x in xs) / max(n - 1, 1)) or 1.0
    xs_n = [(x - x_mean) / x_std for x in xs]

    b0, b1 = 0.0, 0.0
    for _ in range(max_iter):
        db0, db1 = 0.0, 0.0
        for xn, y in zip(xs_n, ys):
            p = _logistic_sigmoid(b0 + b1 * xn)
            e = p - y
            db0 += e
            db1 += e * xn
        b0 -= lr * db0 / n
        b1 -= lr * db1 / n
    return b0, b1, x_mean, x_std


# ── 회귀·상관 대시보드 ────────────────────────────────────────────────────

def _build_regression_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """피어슨 상관분석 + OLS 선형 회귀.

    유의성: t = r*sqrt(n-2)/sqrt(1-r**2) ~ t(n-2)
    스피어만 rho: 비선형·이상치 강건성 확인용 (Cohen 효과 크기: r>=0.5=큰, >=0.3=중간, >=0.1=작음)
    """
    chosen = _pick_numeric_cols(rows, cols)
    if len(chosen) < 2:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")
    xk, yk = chosen[0], chosen[1]
    points = []
    for r in rows:
        x = _as_float(r.get(xk))
        y = _as_float(r.get(yk))
        if x is not None and y is not None:
            points.append((x, y))
    if len(points) < 10:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")

    xs, ys = [p[0] for p in points], [p[1] for p in points]
    n = len(points)
    x_mean, y_mean = mean(xs), mean(ys)

    # OLS 회귀
    denom = sum((x - x_mean) ** 2 for x in xs) or 1e-9
    slope = sum((x - x_mean) * (y - y_mean) for x, y in points) / denom
    intercept = y_mean - slope * x_mean

    # 피어슨 r
    corr_num = sum((x - x_mean) * (y - y_mean) for x, y in points)
    corr_den = math.sqrt(
        sum((x - x_mean) ** 2 for x in xs) * sum((y - y_mean) ** 2 for y in ys)
    ) or 1e-9
    pearson_r = corr_num / corr_den
    r_squared = pearson_r ** 2

    abs_r = abs(pearson_r)
    effect_size = "강한" if abs_r >= 0.5 else ("중간 수준의" if abs_r >= 0.3 else ("약한" if abs_r >= 0.1 else "거의 없는"))
    change_dir = "높아집니다" if pearson_r >= 0 else "낮아집니다"

    residuals = [y - (intercept + slope * x) for x, y in points]
    res_std = math.sqrt(sum(r ** 2 for r in residuals) / max(n - 2, 1))
    outlier_cnt = sum(1 for r in residuals if abs(r) > 2 * res_std)

    x_std = math.sqrt(sum((x - x_mean) ** 2 for x in xs) / max(n - 1, 1)) or 1.0
    y_std = math.sqrt(sum((y - y_mean) ** 2 for y in ys) / max(n - 1, 1)) or 1.0
    viz_pts = [
        (x, y) for x, y in points
        if abs(x - x_mean) <= 3 * x_std and abs(y - y_mean) <= 3 * y_std
    ]
    sample_points = [{"x": round(x, 2), "y": round(y, 2)} for x, y in viz_pts[:300]]

    vx = [p["x"] for p in sample_points]
    viz_x_min = min(vx) if vx else min(xs)
    viz_x_max = max(vx) if vx else max(xs)
    line = [
        {"x": round(viz_x_min, 2), "y": round(intercept + slope * viz_x_min, 2)},
        {"x": round(viz_x_max, 2), "y": round(intercept + slope * viz_x_max, 2)},
    ]

    insights = [
        f"{xk}이 높을수록 {yk}도 {change_dir} ({effect_size} 관계)",
        f"{xk}의 변화가 {yk} 변화의 약 {r_squared * 100:.1f}%를 설명합니다.",
        f"{xk}이 1 증가하면 {yk}이 평균 {abs(slope):.2f} {'증가' if slope >= 0 else '감소'}합니다.",
    ]
    if abs_r >= 0.5:
        insights.append(f"{xk}를 활용해 {yk}를 예측하는 모델 구축이 유효합니다.")
    elif abs_r < 0.1:
        insights.append("두 변수 간 관계가 거의 없습니다. 다른 변수 탐색을 권장합니다.")
    else:
        insights.append("추가 변수를 함께 분석하면 더 정확한 결론을 얻을 수 있습니다.")
    if outlier_cnt:
        insights.append(f"비정상 데이터 {outlier_cnt}건이 감지됐습니다. 제거 후 재분석을 권장합니다.")

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "상관·선형 회귀"},
            {"label": "표본 수", "value": str(n)},
            {"label": "상관 강도", "value": effect_size},
            {"label": "설명력", "value": f"{r_squared * 100:.1f}%"},
        ],
        "charts": [
            {
                "type": "scatter",
                "title": f"{xk} vs {yk}",
                "x_label": xk,
                "y_label": yk,
                "points": sample_points,
                "trend_line": line,
            }
        ],
        "insights": insights,
    }


# ── 시계열 대시보드 ───────────────────────────────────────────────────────

def _build_timeseries_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    dk = _pick_date_col(rows, cols)
    if not dk:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")
    buckets: dict[str, int] = defaultdict(int)
    for r in rows:
        d = _to_date(r.get(dk))
        if d:
            buckets[f"{d.year}-{d.month:02d}"] += 1
    series = [{"x": k, "y": v} for k, v in sorted(buckets.items())]
    if not series:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")
    peak = max(series, key=lambda x: x["y"])

    ys_vals = [s["y"] for s in series]
    half = len(ys_vals) // 2
    first_avg = mean(ys_vals[:half]) if half else ys_vals[0]
    second_avg = mean(ys_vals[half:]) if half else ys_vals[-1]
    trend_dir = "증가" if second_avg > first_avg else "감소"
    change_pct = abs(second_avg - first_avg) / (first_avg or 1) * 100
    low_point = min(series, key=lambda s: s["y"])

    insights = [
        f"전체 기간 동안 데이터가 {trend_dir} 추세입니다. ({change_pct:.1f}% {trend_dir})",
        f"{peak['x']}에 최고 {peak['y']}건을 기록했습니다. 이 시기 마케팅 활동을 참고하세요.",
        f"{low_point['x']}에 최저 {low_point['y']}건을 기록했습니다. 원인 파악이 필요합니다.",
    ]
    if len(series) >= 3:
        recent = series[-3:]
        recent_trend = "증가" if recent[-1]["y"] >= recent[0]["y"] else "감소"
        insights.append(
            f"최근 3개월({recent[0]['x']} ~ {recent[-1]['x']}) 흐름은 {recent_trend} 중입니다."
        )

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "시계열 추이"},
            {"label": "기간 수", "value": str(len(series))},
            {"label": "최고 구간", "value": f"{peak['x']} ({peak['y']})"},
            {"label": "총 이벤트", "value": str(sum(s['y'] for s in series))},
        ],
        "charts": [{"type": "line", "title": f"{dk} 월별 추이", "series": series}],
        "insights": insights,
    }


# ── 군집 대시보드 (연속형 K-means) ──────────────────────────────────────

def _build_cluster_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """K-means 군집 분석.

    주의: K-means는 연속형 수치 변수만 유효 (Hartigan & Wong, 1979).
    범주형 변수만 존재할 경우 → 카이제곱 기반 교차분석으로 자동 전환.
    """
    sample_keys = set(rows[0].keys()) if rows else set()
    valid_cols = [c for c in cols if c in sample_keys]

    numeric_cols = []
    for col in valid_cols:
        vals = [_as_float(r.get(col)) for r in rows[:300]]
        ok = [v for v in vals if v is not None]
        if len(ok) >= 20:
            numeric_cols.append(col)

    if len(numeric_cols) >= 2:
        xk, yk = numeric_cols[0], numeric_cols[1]
        identity_cols = _pick_identity_cols(sample_keys)
        raw_points = []
        kept_rows = []
        for r in rows:
            x = _as_float(r.get(xk))
            y = _as_float(r.get(yk))
            if x is not None and y is not None:
                raw_points.append((x, y))
                kept_rows.append(r)
        if len(raw_points) >= 15:
            points, x_mean, x_std, y_mean, y_std = _zscore_points(raw_points)
            optimal_k = _optimal_k(points)
            labels, centroids = _kmeans(points, k=optimal_k, max_iter=50)
            _CLUSTER_NAMES = ["군집 A", "군집 B", "군집 C", "군집 D", "군집 E", "군집 F"]
            name_map = {i: _CLUSTER_NAMES[i] if i < len(_CLUSTER_NAMES) else f"군집 {i+1}" for i in range(optimal_k)}
            clustered = []
            cluster_count: Counter = Counter()
            cluster_members: dict[str, list[dict]] = {}
            for i, ((x, y), lb) in enumerate(zip(raw_points[: len(labels)], labels)):
                cname = name_map.get(lb, f"군집 {lb+1}")
                cluster_count[cname] += 1
                clustered.append({"x": round(x, 2), "y": round(y, 2), "cluster": cname})

                members = cluster_members.setdefault(cname, [])
                r = kept_rows[i]
                member = {c: r.get(c) for c in identity_cols} if identity_cols else {"행": f"#{i + 1}"}
                member[xk] = round(x, 2)
                member[yk] = round(y, 2)
                members.append(member)
            centroid_points = []
            for i, (cx, cy) in enumerate(centroids):
                ox = cx * x_std + x_mean
                oy = cy * y_std + y_mean
                centroid_points.append({"x": round(ox, 2), "y": round(oy, 2), "cluster": name_map.get(i, f"군집 {i+1}")})
            total_pts = len(raw_points)
            biggest_name, biggest_cnt = cluster_count.most_common(1)[0]

            wcss = _wcss(points[: len(labels)], labels, centroids)

            cluster_insights = [
                f"고객 {total_pts}명이 {xk}·{yk} 기준으로 {optimal_k}개 그룹으로 나뉩니다.",
            ]
            for cp in centroid_points:
                cnt = cluster_count[cp["cluster"]]
                pct = cnt / total_pts * 100
                cluster_insights.append(
                    f"{cp['cluster']}: {cnt}명 ({pct:.1f}%) — {xk} 평균 {cp['x']:.1f}, {yk} 평균 {cp['y']:.1f}"
                )
            cluster_insights.append(
                f"가장 규모가 큰 {biggest_name}({biggest_cnt}명)을 우선 마케팅 대상으로 설정하세요."
            )

            return {
                "summary_cards": [
                    {"label": "분석 방식", "value": f"K-means (k={optimal_k}, 엘보우 자동 결정)"},
                    {"label": "표본 수 (n)", "value": str(total_pts)},
                    {"label": "최대 군집", "value": cluster_count.most_common(1)[0][0]},
                    {"label": "WCSS", "value": f"{wcss:.2f}"},
                ],
                "charts": [{"type": "cluster_scatter", "title": f"{xk}/{yk} 군집 분포", "x_label": xk, "y_label": yk, "points": clustered, "centroids": centroid_points}],
                "insights": cluster_insights,
                "cluster_members": cluster_members,
            }

    # 연속형 변수 부족: K-means 적용 불가 (Hartigan & Wong, 1979)
    # 범주형 변수 → 카이제곱 기반 교차분석으로 자동 전환
    cat_cols = []
    for col in valid_cols:
        str_vals = [str(r.get(col, "") or "").strip() for r in rows[:500] if r.get(col) not in (None, "")]
        unique_cnt = len(set(str_vals))
        if 2 <= unique_cnt <= 50:
            cat_cols.append(col)
        if len(cat_cols) == 2:
            break

    if len(cat_cols) >= 2:
        # 범주형 변수는 교차분석(카이제곱)으로 대체 — K-means의 라벨 인코딩 방식은 통계적으로 무효
        redirected = dict(scenario)
        redirected["method"] = "카이제곱 검정 (군집분석 대체)"
        return _tag_actual_method(_build_crosstab_dashboard(rows, cat_cols[:2], redirected), "crosstab")

    return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")


def _zscore_points(points: list[tuple[float, float]]):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_mean = mean(xs)
    y_mean = mean(ys)
    x_std = math.sqrt(sum((x - x_mean) ** 2 for x in xs) / max(len(xs) - 1, 1)) or 1.0
    y_std = math.sqrt(sum((y - y_mean) ** 2 for y in ys) / max(len(ys) - 1, 1)) or 1.0
    scaled = [((x - x_mean) / x_std, (y - y_mean) / y_std) for x, y in points]
    return scaled, x_mean, x_std, y_mean, y_std


def _kmeans(points: list[tuple[float, float]], k: int = 3, max_iter: int = 50):
    if len(points) < k:
        labels = [0 for _ in points]
        centroids = [points[0] if points else (0.0, 0.0)] * k
        return labels, centroids
    step = max(len(points) // k, 1)
    centroids = [points[i * step] for i in range(k)]
    labels = [0] * len(points)

    for _ in range(max_iter):
        changed = False
        for i, (x, y) in enumerate(points):
            dists = [((x - cx) ** 2 + (y - cy) ** 2) for cx, cy in centroids]
            new_label = dists.index(min(dists))
            if labels[i] != new_label:
                labels[i] = new_label
                changed = True
        for ci in range(k):
            members = [points[i] for i, lb in enumerate(labels) if lb == ci]
            if not members:
                continue
            mx = sum(m[0] for m in members) / len(members)
            my = sum(m[1] for m in members) / len(members)
            centroids[ci] = (mx, my)
        if not changed:
            break
    return labels, centroids


def _wcss(points: list[tuple[float, float]], labels: list[int], centroids: list[tuple[float, float]]) -> float:
    return sum(
        (px - centroids[lb][0]) ** 2 + (py - centroids[lb][1]) ** 2
        for (px, py), lb in zip(points, labels)
    )


def _optimal_k(points: list[tuple[float, float]]) -> int:
    """엘보우 메서드로 최적 군집 수 자동 결정.

    k=2 ~ min(6, n//10) 범위를 탐색하고,
    Kneedle 알고리즘(정규화된 WCSS 곡선과 직선의 최대 거리 지점)으로 최적 k를 선택.
    """
    n = len(points)
    max_k = min(6, n // 10)  # 군집당 최소 10개 보장
    if max_k < 2:
        return 2

    wcss_list: list[tuple[int, float]] = []
    for k in range(2, max_k + 1):
        labels, centroids = _kmeans(points, k=k, max_iter=50)
        wcss_list.append((k, _wcss(points, labels, centroids)))

    if len(wcss_list) == 1:
        return wcss_list[0][0]

    # Kneedle: 첫점(k_min, wcss_max)~끝점(k_max, wcss_min) 직선과의 수직 거리 최대 지점
    ks = [v[0] for v in wcss_list]
    ws = [v[1] for v in wcss_list]
    k_range = ks[-1] - ks[0]
    w_range = (ws[0] - ws[-1]) or 1e-9
    k_norm = [(k - ks[0]) / k_range for k in ks]
    w_norm = [(w - ws[-1]) / w_range for w in ws]

    # 직선: k_n + w_n = 1 → 거리 = |k_n + w_n - 1| / sqrt(2)
    best_k, max_dist = ks[0], -1.0
    for i, (kn, wn) in enumerate(zip(k_norm, w_norm)):
        dist = abs(kn + wn - 1) / math.sqrt(2)
        if dist > max_dist:
            max_dist = dist
            best_k = ks[i]
    return best_k


# ── 히트맵 매트릭스 변환 (chartjs-chart-matrix용) ──────────────────────────

def _heat_rows_to_matrix(heat_rows: list, col_labels: list, value_label: str) -> dict:
    """crosstab heat_rows({row, cells:[{col,count,ratio}]}) → matrix_heatmap 페이로드."""
    row_labels = [r["row"] for r in heat_rows]
    data = []
    max_v = 0
    for row in heat_rows:
        cell_map = {c["col"]: c for c in row["cells"]}
        for cl in col_labels:
            cell = cell_map.get(cl, {"count": 0, "ratio": 0})
            data.append({"x": cl, "y": row["row"], "v": cell["count"], "ratio": cell.get("ratio", 0)})
            max_v = max(max_v, cell["count"])
    return {
        "x_labels": col_labels,
        "y_labels": row_labels,
        "data": data,
        "min": 0,
        "max": max_v or 1,
        "value_label": value_label,
    }


# ── 빈도 대시보드 ─────────────────────────────────────────────────────────

def _build_frequency_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """
    컬럼이 2개 이상이면 두 변수 간 관계를 히트맵으로 시각화.
    컬럼이 1개이면 단일 변수 도넛 분포.
    """
    # ── 범주형 컬럼 2개 이상 → 히트맵(교차표) ─────────────────────────
    cat_cols = []
    for k in cols:
        vals = [str(r.get(k)).strip() for r in rows[:500] if r.get(k) not in (None, "")]
        uniq = len(set(vals))
        if 2 <= uniq <= 50:
            cat_cols.append(k)
        if len(cat_cols) == 2:
            break

    if len(cat_cols) >= 2:
        c1, c2 = cat_cols[0], cat_cols[1]
        matrix: dict = defaultdict(Counter)
        for r in rows:
            v1, v2 = r.get(c1), r.get(c2)
            if v1 in (None, "") or v2 in (None, ""):
                continue
            matrix[str(v1)][str(v2)] += 1

        row_labels = list(matrix.keys())[:8]
        col_counter: Counter = Counter()
        for rv in matrix.values():
            col_counter.update(rv)
        col_labels = [k for k, _ in col_counter.most_common(8)]

        heat_rows = []
        max_count = 1
        for rl in row_labels:
            total = sum(matrix[rl].values()) or 1
            cells = []
            for cl in col_labels:
                cnt = matrix[rl][cl]
                if cnt > max_count:
                    max_count = cnt
                cells.append({"col": cl, "count": cnt, "ratio": round(cnt / total * 100, 1)})
            heat_rows.append({"row": rl, "cells": cells})

        # 히트맵 색 강도를 위해 max_count 전달
        for hr in heat_rows:
            for cell in hr["cells"]:
                cell["intensity"] = round(cell["count"] / max_count, 3)

        # 두 변수 간 연관성 검증 (Cramér's V) — 의미 없는 우연한 교차분포 필터링용
        chi2, df, cramers_v, pct_low = _chi_square_stats(matrix, row_labels, col_labels)
        v_label = "큰" if cramers_v >= 0.5 else ("중간" if cramers_v >= 0.3 else ("약한" if cramers_v >= 0.1 else "거의 없는"))

        insights = [
            f"'{c1}'와 '{c2}' 사이에 {v_label} 연관성이 있습니다. (Cramér's V {cramers_v:.3f})",
            f"가장 많은 조합: '{row_labels[0] if row_labels else '-'}' × '{col_labels[0] if col_labels else '-'}'",
        ]

        return {
            "summary_cards": [
                {"label": "분석 방식", "value": "교차 빈도 히트맵"},
                {"label": "행 변수", "value": c1},
                {"label": "열 변수", "value": c2},
                {"label": "Cramér's V", "value": f"{cramers_v:.3f} ({v_label})"},
                {"label": "샘플 행", "value": str(len(rows))},
            ],
            "charts": [{
                "type": "matrix_heatmap",
                "title": f"{c1} × {c2} 빈도 히트맵",
                **_heat_rows_to_matrix(heat_rows, col_labels, "건수"),
            }],
            "insights": insights,
        }

    # ── 컬럼 1개 → 단일 변수 도넛 ──────────────────────────────────────
    target = None
    for k in cols:
        vals = [str(r.get(k)).strip() for r in rows[:500] if r.get(k) not in (None, "")]
        uniq = len(set(vals))
        if 2 <= uniq <= 100:
            target = k
            break
    if not target:
        target = cols[0] if cols else None

    counter: Counter = Counter()
    for r in rows:
        v = r.get(target) if target else None
        if v not in (None, ""):
            counter[str(v)] += 1
    top = [{"label": k, "value": v} for k, v in counter.most_common(8)]
    total_count = sum(counter.values()) or 1
    top1 = top[0] if top else None
    top3_share = sum(item["value"] for item in top[:3]) / total_count * 100

    _DONUT_COLORS = ['#3DDBC9', '#4A9EFF', '#9F7CFF', '#FF9D2E', '#FF5267', '#F5C518', '#FF7A89', '#7A8499']

    freq_insights = []
    if top1:
        freq_insights.append(
            f"'{top1['label']}'이 가장 많습니다. ({top1['value']}건, 전체의 {top1['value'] / total_count * 100:.1f}%)"
        )
    freq_insights.append(f"상위 3개 항목이 전체의 {top3_share:.1f}%를 차지합니다.")
    freq_insights.append(
        f"전체 {len(counter)}개 고유 항목 중 분포가 {'특정 항목에 집중' if top3_share >= 70 else '비교적 고르게 분산'}되어 있습니다."
    )

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "범주 빈도 분석"},
            {"label": "컬럼", "value": str(target)},
            {"label": "고유 항목", "value": str(len(counter))},
            {"label": "샘플 행", "value": str(len(rows))},
        ],
        "charts": [{
            "type": "donut",
            "title": f"{target} 분포",
            "labels": [item["label"] for item in top],
            "data": [item["value"] for item in top],
            "colors": _DONUT_COLORS[:len(top)],
            "total": total_count,
            "items": top,
        }],
        "insights": freq_insights,
    }

# ── 교차분석 대시보드 (카이제곱 + Cramér's V) ─────────────────────────

def _build_crosstab_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """카이제곱 검정 + Cramér's V 효과 크기.

    chi2 = sum((O-E)**2/E),  V = sqrt(chi2/(n*min(r-1,c-1)))
    Cochran 조건: 기대빈도 < 5인 셀이 20% 초과 시 Fisher 정확 검정 권장.
    효과 크기 해석 (Cohen, 1988): V >= 0.5=큰, >= 0.3=중간, >= 0.1=작음
    """
    cat_cols = []
    for k in cols:
        vals = [str(r.get(k)).strip() for r in rows[:700] if r.get(k) not in (None, "")]
        uniq = len(set(vals))
        if 2 <= uniq <= 50:
            cat_cols.append(k)
        if len(cat_cols) == 2:
            break
    if len(cat_cols) < 2:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")
    c1, c2 = cat_cols
    matrix: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        v1, v2 = r.get(c1), r.get(c2)
        if v1 in (None, "") or v2 in (None, ""):
            continue
        matrix[str(v1)][str(v2)] += 1
    row_labels = list(matrix.keys())[:8]
    col_counter = Counter()
    for rv in matrix.values():
        col_counter.update(rv)
    col_labels = [k for k, _ in col_counter.most_common(8)]
    heat_rows = []
    for rl in row_labels:
        data = []
        total = sum(matrix[rl].values()) or 1
        for cl in col_labels:
            cnt = matrix[rl][cl]
            data.append({"col": cl, "count": cnt, "ratio": round(cnt / total * 100, 1)})
        heat_rows.append({"row": rl, "cells": data})

    # 카이제곱 + Cramér's V
    chi2, df, cramers_v, pct_low = _chi_square_stats(matrix, row_labels, col_labels)
    v_label = "큰" if cramers_v >= 0.5 else ("중간" if cramers_v >= 0.3 else ("약한" if cramers_v >= 0.1 else "거의 없는"))

    base_insights = _crosstab_insights(heat_rows)
    validity_simple = (
        f"일부 데이터 수가 적어 결과 해석 시 주의가 필요합니다."
        if pct_low > 20
        else f"데이터 분포가 고르게 분포되어 분석 결과가 신뢰할 만합니다."
    )
    all_insights = [
        f"'{c1}'와 '{c2}' 사이에 {v_label} 연관성이 있습니다.",
        validity_simple,
    ] + base_insights

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "교차분석 (카이제곱)"},
            {"label": f"χ²(df={df})", "value": f"{chi2:.3f}"},
            {"label": "Cramér's V", "value": f"{cramers_v:.3f} ({v_label})"},
            {"label": "행×열", "value": f"{len(row_labels)}×{len(col_labels)}"},
        ],
        "charts": [
            {
                "type": "matrix_heatmap",
                "title": f"{c1} × {c2} 교차 분포",
                **_heat_rows_to_matrix(heat_rows, col_labels, "건수"),
            }
        ],
        "insights": all_insights,
    }


# ── 집단 비교 대시보드 (t-검정 / ANOVA) ─────────────────────────────────

def _build_comparison_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """독립표본 t-검정 / 일원분산분석 (ANOVA).

    F = MS_between / MS_within,  eta2 = SS_between / SS_total
    Cohen's d (2집단): d = (M1-M2) / pooled_SD
    참고: Cohen (1988)
      eta2: >= 0.14=큰, >= 0.06=중간, >= 0.01=작음
      d:    >= 0.8=큰,  >= 0.5=중간,  >= 0.2=작음
    """
    group_col, numeric_col = None, None
    all_keys = list(rows[0].keys()) if rows else []

    # 추천 컬럼 우선, 이후 전체 컬럼에서 탐색
    for col in cols + [k for k in all_keys if k not in cols]:
        vals = [_as_float(r.get(col)) for r in rows[:300]]
        ok = [v for v in vals if v is not None]
        if len(ok) >= 20 and numeric_col is None:
            numeric_col = col
            continue
        str_vals = [str(r.get(col, "") or "").strip() for r in rows[:500] if r.get(col) not in (None, "")]
        uniq = len(set(str_vals))
        if 2 <= uniq <= 15 and group_col is None:
            group_col = col
        if group_col and numeric_col:
            break

    if not group_col or not numeric_col:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")

    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        g = r.get(group_col)
        v = _as_float(r.get(numeric_col))
        if g not in (None, "") and v is not None:
            groups[str(g)].append(v)

    # 집단당 n >= 5인 집단만 사용
    groups = {g: v for g, v in groups.items() if len(v) >= 5}
    if len(groups) < 2:
        return _tag_actual_method(_build_frequency_dashboard(rows, cols, scenario), "frequency")

    # 상위 8개 집단 (크기 순)
    top_groups = dict(sorted(groups.items(), key=lambda x: len(x[1]), reverse=True)[:8])

    f_stat, df_b, df_w, eta2 = _anova_stats(top_groups)
    k = len(top_groups)
    n_total = sum(len(v) for v in top_groups.values())

    # 효과 크기 해석 (Cohen, 1988)
    effect_label = "큰" if eta2 >= 0.14 else ("중간" if eta2 >= 0.06 else ("작은" if eta2 >= 0.01 else "미미한"))

    # 집단별 기술통계
    group_stats = []
    for gname, vals in sorted(top_groups.items()):
        n = len(vals)
        gm = sum(vals) / n
        gstd = math.sqrt(sum((v - gm) ** 2 for v in vals) / max(n - 1, 1))
        gmed = sorted(vals)[n // 2]
        group_stats.append({"group": gname, "n": n, "mean": round(gm, 3), "std": round(gstd, 3), "median": round(gmed, 3)})

    sorted_stats = sorted(group_stats, key=lambda x: x["mean"], reverse=True)
    bar_items = [{"label": gs["group"], "value": gs["mean"]} for gs in sorted_stats]
    diff_size = "명확한" if effect_label in ("큰", "중간") else "미미한"

    insights = [
        f"'{group_col}'에 따라 '{numeric_col}' 평균에 {diff_size} 차이가 있습니다. (전체 {n_total}명)",
        f"'{sorted_stats[0]['group']}'이 평균 {sorted_stats[0]['mean']}으로 가장 높습니다.",
    ]
    if len(sorted_stats) > 1:
        insights.append(
            f"'{sorted_stats[-1]['group']}'이 평균 {sorted_stats[-1]['mean']}으로 가장 낮습니다."
        )
    if f_stat > 4.0:
        insights.append("집단 간 차이가 뚜렷합니다. 각 그룹별 맞춤 전략을 수립하세요.")
    else:
        insights.append("집단 간 차이가 크지 않습니다. 다른 구분 기준 탐색을 권장합니다.")

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "ANOVA" if k >= 3 else "독립표본 t-검정"},
            {"label": "집단 수 / n", "value": f"{k} / {n_total}"},
            {"label": f"F({df_b}, {df_w})", "value": f"{f_stat:.3f}"},
            {"label": "η² (효과 크기)", "value": f"{eta2:.3f} ({effect_label})"},
        ],
        "charts": [
            {
                "type": "bar",
                "title": f"{group_col}별 {numeric_col} 평균",
                "items": bar_items,
            }
        ],
        "insights": insights,
    }


# ── 로지스틱 회귀 대시보드 ────────────────────────────────────────────────

def _build_prediction_dashboard(rows: list[dict], cols: list[str], scenario: dict) -> dict:
    """로지스틱 회귀: 연속형 예측자(X) → 이진 결과(Y) S-곡선 시각화.

    - 이진 컬럼(Y): 고유값 2개 (0/1, True/False, 이탈/유지 등)
    - 연속형 컬럼(X): numeric, 고유값 > 10
    - 경사하강법으로 β₀, β₁ 추정 → 시그모이드 곡선 생성
    """
    sample_keys = set(rows[0].keys()) if rows else set()
    # 시나리오 컬럼 우선, 나머지 컬럼 보조
    candidates = [c for c in cols if c in sample_keys] + [
        k for k in rows[0].keys() if k not in cols
    ]

    binary_col: str | None = None
    predictor_col: str | None = None

    for col in candidates:
        raw_vals = [r.get(col) for r in rows[:500] if r.get(col) not in (None, "")]
        unique_strs = set(str(v).strip().lower() for v in raw_vals)

        # 이진 컬럼: 고유값 정확히 2개
        if len(unique_strs) == 2 and binary_col is None:
            binary_col = col
            continue

        # 연속형 예측자: numeric, 고유값 > 10, ID 아님
        if predictor_col is None and not _is_id_like(col):
            float_vals = [_as_float(v) for v in raw_vals]
            ok = [v for v in float_vals if v is not None]
            if len(ok) >= 20 and len(set(ok)) > 10:
                predictor_col = col

        if binary_col and predictor_col:
            break

    if not binary_col or not predictor_col:
        return _tag_actual_method(_build_comparison_dashboard(rows, cols, scenario), "comparison")

    # 이진 값을 0/1로 변환
    POS_LABELS = {"1", "true", "yes", "이탈", "y", "1.0"}
    pairs: list[tuple[float, float]] = []
    for r in rows:
        x_val = _as_float(r.get(predictor_col))
        y_raw = r.get(binary_col)
        if x_val is None or y_raw is None:
            continue
        y_str = str(y_raw).strip().lower()
        if y_str in POS_LABELS:
            y_val = 1.0
        else:
            y_val = 0.0
        pairs.append((x_val, y_val))

    if len(pairs) < 20:
        return _tag_actual_method(_build_comparison_dashboard(rows, cols, scenario), "comparison")

    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    n = len(pairs)

    # 로지스틱 회귀 계수 추정
    b0, b1, x_mean, x_std_val = _logistic_regression(xs, ys)

    # 시그모이드 S-곡선 (60포인트)
    x_min_v, x_max_v = min(xs), max(xs)
    curve = []
    for i in range(60):
        x = x_min_v + (x_max_v - x_min_v) * i / 59
        x_n = (x - x_mean) / x_std_val
        p = _logistic_sigmoid(b0 + b1 * x_n)
        curve.append({"x": round(x, 2), "y": round(p, 4)})

    # 시각화용 scatter (3σ 이상치 제거)
    x_std_calc = math.sqrt(sum((x - x_mean) ** 2 for x in xs) / max(n - 1, 1)) or 1.0
    viz_pairs = [(x, y) for x, y in pairs if abs(x - x_mean) <= 3 * x_std_calc]
    scatter_pts = [{"x": round(x, 2), "y": y} for x, y in viz_pairs[:300]]

    pos_n = sum(1 for y in ys if y == 1.0)
    pos_rate = pos_n / n * 100
    correct = sum(
        1 for x, y in pairs
        if (1.0 if _logistic_sigmoid(b0 + b1 * (x - x_mean) / x_std_val) >= 0.5 else 0.0) == y
    )
    accuracy = correct / n * 100
    risk_side = "높은" if b1 > 0 else "낮은"

    insights = [
        f"{predictor_col}이 {'높을수록' if b1 > 0 else '낮을수록'} {binary_col} 가능성이 높아집니다.",
        f"전체 {n}명 중 {pos_n}명({pos_rate:.1f}%)이 해당 결과에 속합니다.",
        f"이 모델의 단순 예측 정확도는 {accuracy:.1f}%입니다.",
        f"{predictor_col}이 {risk_side} 고객을 우선 리텐션 캠페인 대상으로 설정하세요.",
    ]

    return {
        "summary_cards": [
            {"label": "분석 방식", "value": "로지스틱 회귀 (이진 예측)"},
            {"label": "표본 수 (n)", "value": str(n)},
            {"label": f"{binary_col}=1 비율", "value": f"{pos_rate:.1f}%"},
            {"label": "단순 정확도 (P≥0.5)", "value": f"{accuracy:.1f}%"},
        ],
        "charts": [{
            "type": "logistic_scatter",
            "title": f"{predictor_col} → {binary_col} 로지스틱 회귀",
            "x_label": predictor_col,
            "y_label": f"P({binary_col}=1)",
            "points": scatter_pts,
            "curve": curve,
            "binary_col": binary_col,
            "predictor_col": predictor_col,
        }],
        "insights": insights,
    }


def _crosstab_insights(heat_rows: list) -> list[str]:
    best_row_name, best_col_name, best_ratio = None, None, 0.0
    for row in heat_rows:
        for cell in row["cells"]:
            if cell["ratio"] > best_ratio:
                best_ratio = cell["ratio"]
                best_row_name = row["row"]
                best_col_name = cell["col"]
    insights = []
    if best_row_name:
        insights.append(f"'{best_row_name}'일 때 '{best_col_name}'가 {best_ratio}%로 가장 높게 나타납니다.")
    for row in heat_rows:
        max_cell = max(row["cells"], key=lambda c: c["ratio"], default=None)
        if max_cell and max_cell["ratio"] >= 60:
            insights.append(f"'{row['row']}' 그룹의 {max_cell['ratio']}%가 '{max_cell['col']}'에 몰려 있습니다.")
            break
    insights.append("이 패턴을 기반으로 고객 세그먼트를 나누고 맞춤 캠페인을 설계하세요.")
    return insights
