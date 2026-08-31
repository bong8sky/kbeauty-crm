"""컬럼 타입·결측치 기반 분석 방법 추천 (GPT 없이도 동작)."""

from __future__ import annotations


def _is_numeric(dtype: str) -> bool:
    return any(x in dtype.lower() for x in ("int", "float", "number"))


def _is_datetime_col(name: str, dtype: str) -> bool:
    n = name.lower()
    if any(k in n for k in ("date", "time", "at", "일", "날짜")):
        return True
    return "datetime" in dtype.lower()


def _is_id_col(name: str) -> bool:
    n = name.lower()
    return n in ("id", "customer_id", "user_id") or n.endswith("_id")


def recommend_analyses(meta: dict) -> list[dict]:
    """컬럼 메타데이터로 유효한 분석 방법 목록 생성."""
    columns = meta.get("columns", [])
    dtypes = meta.get("dtypes", {})
    null_counts = meta.get("null_counts", {})
    shape = meta.get("shape", (0, 0))
    row_count = shape[0] if shape else 0

    recs: list[dict] = []
    numeric_cols = [c for c in columns if _is_numeric(str(dtypes.get(c, "")))]
    date_cols = [c for c in columns if _is_datetime_col(c, str(dtypes.get(c, "")))]
    categorical_cols = [
        c
        for c in columns
        if c not in numeric_cols
        and c not in date_cols
        and not _is_id_col(c)
    ]

    if row_count > 0 and categorical_cols:
        target = next(
            (c for c in categorical_cols if any(k in c.lower() for k in ("rfm", "grade", "segment", "등급", "세그"))),
            categorical_cols[0],
        )
        recs.append(
            {
                "title": "세그먼트 분포 분석",
                "columns": [target],
                "method": "빈도 분석 / 파이·도넛 차트",
                "purpose": f"'{target}' 기준 고객군 비율을 파악해 마케팅 타깃을 정합니다.",
            }
        )

    if any("churn" in c.lower() or "이탈" in c for c in columns):
        churn_col = next(c for c in columns if "churn" in c.lower() or "이탈" in c)
        recs.append(
            {
                "title": "이탈 위험 분석",
                "columns": [churn_col],
                "method": "이진 분류 요약 / 교차표",
                "purpose": "이탈 위험 고객 비율과 특성을 파악해 리텐션 캠페인을 설계합니다.",
            }
        )

    if numeric_cols:
        cols = numeric_cols[:3]
        recs.append(
            {
                "title": "수치형 변수 요약 분석",
                "columns": cols,
                "method": "기술통계(평균·중앙값·표준편차) / 히스토그램",
                "purpose": "구매액·주기 등 수치 분포를 이해하고 이상치를 확인합니다.",
            }
        )

    if date_cols and numeric_cols:
        recs.append(
            {
                "title": "시계열 추세 분석",
                "columns": [date_cols[0], numeric_cols[0]],
                "method": "시계열 집계 / 라인 차트",
                "purpose": "기간별 지표 변화를 추적해 계절성·트렌드를 파악합니다.",
            }
        )

    if len(categorical_cols) >= 2:
        recs.append(
            {
                "title": "다변량 교차 분석",
                "columns": categorical_cols[:2],
                "method": "교차표(크로스탭) / 스택 바 차트",
                "purpose": "두 범주 변수 간 관계(예: 피부타입×관심사)를 탐색합니다.",
            }
        )

    high_null = [c for c, n in null_counts.items() if n and n > 0]
    if high_null:
        recs.append(
            {
                "title": "결측치 품질 점검",
                "columns": high_null[:5],
                "method": "결측 비율 리포트 / 대체·삭제 전략 검토",
                "purpose": "분석 전 데이터 품질을 확보합니다.",
            }
        )

    if not recs:
        recs.append(
            {
                "title": "탐색적 데이터 분석(EDA)",
                "columns": columns[:5],
                "method": "요약 통계 + 샘플 시각화",
                "purpose": "업로드된 컬럼 구조를 파악하고 후속 분석 방향을 정합니다.",
            }
        )

    return recs[:6]
