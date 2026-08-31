"""업로드·DB 데이터 기반 CRM 대시보드 API 페이로드."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from customers.models import CSVDataRow, Customer, CustomerSegment, UploadedCSV
from customers.services.ai_scenarios import (
    build_scenario_dashboard,
    make_ai_summary,
    parse_recommendation_scenarios,
)

RFM_LABELS = {
    "vip": "VIP",
    "loyal": "충성",
    "potential": "잠재",
    "churn_risk": "이탈위험",
    "dormant": "휴면",
}

SEGMENT_COLORS = {
    "vip": "#FF9D2E",
    "loyal": "#F5C518",
    "potential": "#4A9EFF",
    "churn_risk": "#FF5267",
    "dormant": "#7A8499",
    "new": "#3DDBC9",
    "active": "#3DDBC9",
}


def _active_upload(user) -> UploadedCSV | None:
    if user is None or not user.is_authenticated:
        return None
    return (
        UploadedCSV.objects.filter(is_active=True, user=user)
        .order_by("-uploaded_at")
        .first()
    )


def _customers(user):
    if user is None or not user.is_authenticated:
        return Customer.objects.none()
    return Customer.objects.filter(user=user)


def _segments(user):
    if user is None or not user.is_authenticated:
        return CustomerSegment.objects.none()
    return CustomerSegment.objects.filter(customer__user=user)


def build_dashboard_payload(user=None) -> dict:
    customers = _customers(user)
    segments = _segments(user)

    total = customers.count()
    active = customers.filter(is_active=True).count()
    churn_risk = segments.filter(churn_risk=True).count()
    churn_rate = round(churn_risk / total * 100, 1) if total else 0

    thirty_days_ago = timezone.now().date() - timedelta(days=30)
    new_count = customers.filter(joined_date__gte=thirty_days_ago).count()

    upload = _active_upload(user)
    brand = upload.original_name.rsplit(".", 1)[0] if upload else "K뷰티 CRM"

    segments_qs = (
        segments.exclude(rfm_grade__isnull=True)
        .values("rfm_grade")
        .annotate(n=Count("id"))
    )
    seg_list = []
    for row in segments_qs:
        key = row["rfm_grade"] or "potential"
        seg_list.append(
            {
                "k": key,
                "lab": RFM_LABELS.get(key, key),
                "col": SEGMENT_COLORS.get(key, "#4A9EFF"),
                "n": row["n"],
            }
        )
    if not seg_list and total:
        seg_list = [
            {"k": "active", "lab": "활성", "col": "#3DDBC9", "n": active},
            {"k": "risk", "lab": "이탈위험", "col": "#FF5267", "n": churn_risk},
        ]

    seg_total = sum(s["n"] for s in seg_list) or 1

    kpis = [
        {"k": "전체 고객", "v": f"{total:,}", "unit": "명", "d": f"활성 {active:,}명", "cls": "pos"},
        {"k": "활성 고객", "v": f"{active:,}", "unit": "명", "d": f"비율 {round(active/total*100,1) if total else 0}%", "cls": "pos"},
        {"k": "신규(30일)", "v": f"{new_count:,}", "unit": "명", "d": "최근 가입", "cls": "pos"},
        {"k": "이탈 위험", "v": f"{churn_risk:,}", "unit": "명", "d": f"이탈률 {churn_rate}%", "cls": "neg" if churn_rate > 5 else "pos"},
        {"k": "데이터 소스", "v": upload.original_name[:12] if upload else "-", "unit": "", "d": "최신 업로드", "cls": ""},
        {"k": "적재 행 수", "v": f"{upload.imported_rows if upload else 0:,}", "unit": "행", "d": f"고객 {upload.imported_customers if upload else 0:,}명", "cls": ""},
        {"k": "세그먼트 수", "v": str(len(seg_list)), "unit": "종", "d": brand[:20], "cls": ""},
    ]

    channels = _channels_from_csv(upload)
    interests = _interests_from_csv(upload)

    return {
        "brand": brand,
        "uploaded_at": upload.uploaded_at.isoformat() if upload else None,
        "kpis": kpis,
        "segments": seg_list,
        "seg_total": seg_total,
        "channels": channels,
        "interests": interests,
        "has_data": total > 0,
    }


def _channels_from_csv(upload: UploadedCSV | None) -> list:
    if not upload:
        return []
    rows = CSVDataRow.objects.filter(upload=upload).values_list("data", flat=True)[:500]
    counter: Counter = Counter()
    for data in rows:
        ch = data.get("preferred_price_band") or data.get("channel")
        if ch:
            counter[str(ch)] += 1
    if not counter:
        return []
    total = sum(counter.values())
    colors = ["#4A9EFF", "#9F7CFF", "#3DDBC9", "#FFB78A", "#FF6F00"]
    result = []
    for i, (nm, cnt) in enumerate(counter.most_common(5)):
        result.append(
            {
                "nm": nm,
                "rev": round(cnt / total * 100),
                "cnt": cnt,
                "color": colors[i % len(colors)],
                "d": 0,
            }
        )
    return result


def _interests_from_csv(upload: UploadedCSV | None) -> list:
    if not upload:
        return []
    rows = CSVDataRow.objects.filter(upload=upload).values_list("data", flat=True)[:500]
    counter: Counter = Counter()
    for data in rows:
        interest = data.get("beauty_interest")
        if interest:
            counter[str(interest)] += 1
    return [{"nm": k, "cnt": v} for k, v in counter.most_common(8)]


def build_segment_payload(user=None) -> dict:
    segments = _segments(user)
    customers = _customers(user)

    qs = (
        segments.exclude(rfm_grade__isnull=True)
        .values("rfm_grade")
        .annotate(n=Count("id"))
    )
    seg_list = [
        {
            "k": r["rfm_grade"],
            "lab": RFM_LABELS.get(r["rfm_grade"], r["rfm_grade"]),
            "n": r["n"],
            "col": SEGMENT_COLORS.get(r["rfm_grade"], "#4A9EFF"),
        }
        for r in qs
    ]
    skin_qs = (
        segments.exclude(skin_type__isnull=True)
        .values("skin_type")
        .annotate(n=Count("id"))
    )
    skin_dist = [
        {"k": r["skin_type"], "lab": dict(CustomerSegment.SKIN_TYPE_CHOICES).get(r["skin_type"], r["skin_type"]), "n": r["n"]}
        for r in skin_qs
    ]
    return {"segments": seg_list, "skin_dist": skin_dist, "total": customers.count()}


def build_customer_detail(customer_id: int | None = None, user=None) -> dict | None:
    if user is None or not user.is_authenticated:
        return None
    qs = Customer.objects.filter(user=user).select_related("segment").prefetch_related("purchases", "reviews")
    if customer_id:
        customer = qs.filter(pk=customer_id).first()
    else:
        customer = qs.order_by("-id").first()
    if not customer:
        return None

    seg = getattr(customer, "segment", None)
    purchases = list(customer.purchases.order_by("-purchased_at")[:10].values("product_name", "amount", "channel", "purchased_at"))
    reviews = list(customer.reviews.order_by("-reviewed_at")[:5].values("content", "sentiment", "source", "reviewed_at"))

    row = None
    active_upload = _active_upload(user)
    if active_upload:
        for r in CSVDataRow.objects.filter(upload=active_upload)[:500]:
            if r.data.get("email") == customer.email:
                row = r
                break
    extra = row.data if row else {}

    return {
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "is_active": customer.is_active,
        "joined_date": str(customer.joined_date),
        "segment": {
            "skin_type": seg.skin_type if seg else None,
            "skin_label": dict(CustomerSegment.SKIN_TYPE_CHOICES).get(seg.skin_type, "-") if seg and seg.skin_type else "-",
            "rfm_grade": seg.rfm_grade if seg else None,
            "rfm_label": dict(CustomerSegment.RFM_CHOICES).get(seg.rfm_grade, "-") if seg and seg.rfm_grade else "-",
            "churn_risk": seg.churn_risk if seg else False,
            "last_purchase_date": str(seg.last_purchase_date) if seg and seg.last_purchase_date else None,
        },
        "extra": {k: v for k, v in extra.items() if k not in ("name", "email", "phone")},
        "purchases": [
            {**p, "purchased_at": str(p["purchased_at"])} for p in purchases
        ],
        "reviews": [{**r, "reviewed_at": str(r["reviewed_at"])} for r in reviews],
    }


def build_opinion_payload(user=None) -> dict:
    upload = _active_upload(user)
    keywords: Counter = Counter()
    topics: Counter = Counter()
    if upload:
        for data in CSVDataRow.objects.filter(upload=upload).values_list("data", flat=True)[:300]:
            concern = data.get("skin_concern")
            interest = data.get("beauty_interest")
            if concern:
                keywords[str(concern)] += 1
            if interest:
                topics[str(interest)] += 1

    from customers.models import ReviewSentiment

    # 해당 유저 고객의 리뷰 + 특정 고객에 연결되지 않은 일반 리뷰만 필터링
    if user is not None and user.is_authenticated:
        customer_filter = Q(customer__user=user) | Q(customer__isnull=True)
    else:
        customer_filter = Q(customer__isnull=True)
    reviews_qs = ReviewSentiment.objects.filter(customer_filter).order_by("-reviewed_at")

    mentions = list(
        reviews_qs[:10].values("content", "sentiment", "source", "reviewed_at")
    )
    for m in mentions:
        m["reviewed_at"] = str(m["reviewed_at"])

    return {
        "keywords": [{"word": k, "cnt": v} for k, v in keywords.most_common(10)],
        "topics": [{"topic": k, "cnt": v} for k, v in topics.most_common(8)],
        "mentions": mentions,
        "source": upload.original_name if upload else "DB",
    }


def build_ai_recommend_payload(user=None) -> dict:
    upload = _active_upload(user)
    text = upload.recommendation if upload else ""
    meta = (upload.column_meta or {}) if upload else {}
    rule_based = meta.get("rule_recommendations", [])
    # 품질 검증을 마친 시나리오 목록이 있으면 우선 사용
    valid = meta.get("valid_scenarios")
    scenarios = valid if valid else parse_recommendation_scenarios(text, rule_based)
    return {
        "recommendation": text,
        "rule_recommendations": rule_based,
        "scenarios": scenarios,
        "upload_name": upload.original_name if upload else None,
        "uploaded_at": upload.uploaded_at.isoformat() if upload else None,
    }


def build_bi_dashboard_payload(user=None) -> dict:
    customers = _customers(user)
    segments = _segments(user)
    upload = _active_upload(user)
    today = timezone.now().date()

    has_customer_data = customers.exists()
    csv_row_count = upload.imported_rows if upload else 0

    # ── 세그먼트 분포 ──
    try:
        SEG_ORDER = ['vip', 'loyal', 'potential', 'churn_risk', 'dormant']
        SEG_LABEL = {'vip': 'VIP', 'loyal': '충성', 'potential': '잠재', 'churn_risk': '이탈위험', 'dormant': '휴면'}
        SEG_COLOR = {'vip': '#3DDBC9', 'loyal': '#4A9EFF', 'potential': '#7A8499', 'churn_risk': '#FF9D2E', 'dormant': '#FF5267'}

        seg_counts: Counter = Counter()
        for r in segments.exclude(rfm_grade__isnull=True).values('rfm_grade').annotate(n=Count('id')):
            seg_counts[r['rfm_grade']] = r['n']

        segment_dist = {
            'labels': [SEG_LABEL.get(k, k) for k in SEG_ORDER if seg_counts.get(k, 0) > 0],
            'data': [seg_counts[k] for k in SEG_ORDER if seg_counts.get(k, 0) > 0],
            'colors': [SEG_COLOR.get(k, '#ccc') for k in SEG_ORDER if seg_counts.get(k, 0) > 0],
            'total': sum(seg_counts.values()),
        }
    except Exception:
        segment_dist = {'labels': [], 'data': [], 'colors': [], 'total': 0}

    # ── 이탈위험 ──
    try:
        churn_by_seg: dict = defaultdict(lambda: {'total': 0, 'churn': 0})
        for r in (segments.exclude(rfm_grade__isnull=True)
                  .values('rfm_grade', 'churn_risk').annotate(n=Count('id'))):
            k = r['rfm_grade']
            churn_by_seg[k]['total'] += r['n']
            if r['churn_risk']:
                churn_by_seg[k]['churn'] += r['n']

        churn_labels, retained_pcts, churn_pcts = [], [], []
        for k in SEG_ORDER:
            if k not in churn_by_seg:
                continue
            t = churn_by_seg[k]['total'] or 1
            cp = round(churn_by_seg[k]['churn'] / t * 100, 1)
            churn_labels.append(SEG_LABEL.get(k, k))
            retained_pcts.append(round(100 - cp, 1))
            churn_pcts.append(cp)

        churn_data = {'labels': churn_labels, 'retained': retained_pcts, 'churn': churn_pcts}
    except Exception:
        churn_data = {'labels': [], 'retained': [], 'churn': []}

    # ── 구매 경과일 ──
    try:
        recency_vals = []
        for r in segments.filter(last_purchase_date__isnull=False).values('last_purchase_date'):
            days = (today - r['last_purchase_date']).days
            if 0 <= days <= 730:
                recency_vals.append(days)
        numeric_summary = _compute_numeric_summary(recency_vals)
    except Exception:
        numeric_summary = {'count': 0, 'mean': 0, 'median': 0, 'std': 0,
                           'hist_labels': [], 'hist_data': [], 'is_right_skewed': False}

    # ── 월별 신규 가입 ──
    try:
        monthly: Counter = Counter()
        for r in customers.exclude(joined_date__isnull=True).values('joined_date'):
            d = r['joined_date']
            key = d.strftime('%Y-%m') if hasattr(d, 'strftime') else str(d)[:7]
            monthly[key] += 1
        sorted_months = sorted(monthly.keys())
        monthly_signups = {'labels': sorted_months, 'data': [monthly[m] for m in sorted_months]}
    except Exception:
        monthly_signups = {'labels': [], 'data': []}

    # ── 피부타입 × 관심사 교차분석 ──
    try:
        INTEREST_LABEL = {'moisture': '수분/보습', 'whitening': '미백/톤업', 'trouble': '트러블/진정'}
        SKIN_LABEL = {'dry': '건성', 'oily': '지성', 'sensitive': '민감성', 'combination': '복합성', 'normal': '중성'}
        INTEREST_COLORS = {'moisture': '#4A9EFF', 'whitening': '#9F7CFF', 'trouble': '#3DDBC9'}
        skin_order = ['dry', 'oily', 'combination', 'sensitive', 'normal']
        interest_order = ['moisture', 'whitening', 'trouble']

        has_interest = (segments.exclude(interest_category__isnull=True)
                        .exclude(interest_category='').exists())
        cross_counts: Counter = Counter()
        if has_interest:
            for r in (segments.exclude(skin_type__isnull=True)
                      .exclude(interest_category__isnull=True).exclude(interest_category='')
                      .values('skin_type', 'interest_category').annotate(n=Count('id'))):
                cross_counts[(r['skin_type'], r['interest_category'])] = r['n']

        skin_in_data = [k for k in skin_order
                        if any(cross_counts.get((k, ic), 0) for ic in interest_order)] if has_interest else []
        crosstab_datasets = []
        for ic in interest_order:
            if not skin_in_data:
                break
            col_data = []
            for sk in skin_in_data:
                t = sum(cross_counts.get((sk, ic2), 0) for ic2 in interest_order) or 1
                col_data.append(round(cross_counts.get((sk, ic), 0) / t * 100, 1))
            crosstab_datasets.append({
                'label': INTEREST_LABEL.get(ic, ic),
                'data': col_data,
                'color': INTEREST_COLORS.get(ic, '#ccc'),
            })

        crosstab = {
            'available': has_interest and bool(skin_in_data),
            'labels': [SKIN_LABEL.get(k, k) for k in skin_in_data],
            'datasets': crosstab_datasets,
        }
    except Exception:
        crosstab = {'available': False, 'labels': [], 'datasets': []}

    # ── CSV 개요 (항상 표시) ──
    meta = (upload.column_meta or {}) if upload else {}
    csv_overview = {
        'file_name': upload.original_name if upload else '',
        'row_count': csv_row_count,
        'col_count': len(meta.get('columns', [])),
        'columns': meta.get('columns', []),
        'customer_count': customers.count() if has_customer_data else 0,
    }

    missing_rates = _compute_missing_rates(upload)

    return {
        'has_data': has_customer_data or csv_row_count > 0,
        'has_customer_data': has_customer_data,
        'csv_overview': csv_overview,
        'segment_dist': segment_dist,
        'churn_data': churn_data,
        'numeric_summary': numeric_summary,
        'monthly_signups': monthly_signups,
        'crosstab': crosstab,
        'missing_rates': missing_rates,
    }


def _compute_numeric_summary(values: list) -> dict:
    if not values:
        return {'count': 0, 'mean': 0, 'median': 0, 'std': 0,
                'hist_labels': [], 'hist_data': [], 'is_right_skewed': False}
    n = len(values)
    mean_val = sum(values) / n
    sv = sorted(values)
    mid = n // 2
    median_val = sv[mid] if n % 2 else (sv[mid - 1] + sv[mid]) / 2
    std_val = (sum((v - mean_val) ** 2 for v in values) / n) ** 0.5
    bins = [(0, 15), (15, 30), (30, 45), (45, 60), (60, 90), (90, float('inf'))]
    labels = ['0~15일', '15~30일', '30~45일', '45~60일', '60~90일', '90일+']
    return {
        'count': n,
        'mean': round(mean_val, 1),
        'median': round(median_val, 1),
        'std': round(std_val, 1),
        'hist_labels': labels,
        'hist_data': [sum(1 for v in values if lo <= v < hi) for lo, hi in bins],
        'is_right_skewed': mean_val > median_val,
    }


def _compute_missing_rates(upload) -> dict:
    if not upload:
        return {'labels': [], 'data': [], 'threshold': 10, 'top_column': None,
                'advice': '업로드 데이터가 없습니다.'}
    meta = upload.column_meta or {}
    null_counts = meta.get('null_counts', {})
    total = (meta.get('shape') or [0])[0] or 1
    rates = sorted(
        [{'label': col, 'rate': round(cnt / total * 100, 1)}
         for col, cnt in null_counts.items() if cnt > 0],
        key=lambda x: x['rate'], reverse=True,
    )
    top = rates[0] if rates else None
    if not top:
        advice = '모든 컬럼 결측 없음 — 데이터 품질 양호'
    elif top['rate'] > 30:
        advice = f"{top['label']} 결측률 {top['rate']}% → 분석 제외 또는 별도 범주화 권장"
    elif top['rate'] > 10:
        advice = f"{top['label']} 결측률 {top['rate']}% → 평균/중앙값 대체 권장"
    else:
        advice = '모든 주요 컬럼 결측률 10% 이하 — 데이터 품질 양호'
    return {
        'labels': [r['label'] for r in rates[:15]],
        'data': [r['rate'] for r in rates[:15]],
        'threshold': 10,
        'top_column': top,
        'advice': advice,
    }


def build_ai_scenario_dashboard_payload(scenario_id: int, user=None) -> dict:
    upload = _active_upload(user)
    text = upload.recommendation if upload else ""
    meta = (upload.column_meta or {}) if upload else {}
    # 품질 검증된 시나리오 우선 사용
    valid = meta.get("valid_scenarios")
    scenarios = valid if valid else parse_recommendation_scenarios(text, meta.get("rule_recommendations", []))

    target = next((s for s in scenarios if s["id"] == scenario_id), None)
    if not target:
        return {"detail": "선택한 시나리오를 찾을 수 없습니다."}

    # 캐시 버전 — 이 값을 올리면 모든 기존 캐시가 자동 무효화됨
    CACHE_VERSION = "v14"

    cache = upload.scenario_dashboard_cache or {}
    cache_key = str(scenario_id)
    cached = cache.get(cache_key)

    # 버전 불일치·insights 없음 → 전체 재분석
    needs_rebuild = (
        not cached
        or cached.get("_v") != CACHE_VERSION
        or not cached.get("insights")
    )
    if needs_rebuild:
        dashboard = build_scenario_dashboard(upload, target)
        dashboard["_v"] = CACHE_VERSION
        cache[cache_key] = dashboard
        upload.scenario_dashboard_cache = cache
        upload.save(update_fields=["scenario_dashboard_cache"])
    else:
        dashboard = cached
        # ai_summary만 없으면 재생성
        if not dashboard.get("ai_summary"):
            dashboard["ai_summary"] = make_ai_summary(target, dashboard.get("insights", []))
            cache[cache_key] = dashboard
            upload.scenario_dashboard_cache = cache
            upload.save(update_fields=["scenario_dashboard_cache"])

    return {
        "scenario": target,
        "dashboard": dashboard,
        "upload_name": upload.original_name if upload else None,
    }
