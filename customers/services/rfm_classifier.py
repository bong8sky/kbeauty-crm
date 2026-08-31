"""RFM 등급 컬럼이 없는 CSV에 대해, AI가 컬럼 구조를 분석해 RFM 대체 변수를 선정하고
그 변수를 근거로 등급을 산정한다.

보안 주의: GPT 응답을 코드로 실행(eval/exec)하지 않는다. 모델에게는 "어떤 컬럼을
Recency/Frequency/Monetary로 쓸지"에 대한 선택만 구조화된 JSON으로 받고, 실제 점수
계산·등급 분류는 우리가 작성한 결정론적 코드로 수행한다 — 모델이 생성한 코드를 그대로
실행하면 임의 코드 실행(RCE) 위험이 생기기 때문에 이 경계를 분리했다.
"""

from __future__ import annotations

import json
import os
import re

import openai
import pandas as pd

_EXCLUDED_COLS = {"name", "email", "phone", "customer_id", "user_id", "id", "rfm_grade"}
MAX_PROFILE_COLS = 25


def _gpt_client():
    return openai.OpenAI(
        api_key=os.getenv("api_key"),
        base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
    )


def _is_numericish(series: pd.Series) -> bool:
    return pd.to_numeric(series, errors="coerce").notna().sum() >= max(3, len(series) * 0.3)


def _is_dateish(series: pd.Series) -> bool:
    return pd.to_datetime(series, errors="coerce").notna().sum() >= max(3, len(series) * 0.3)


def _column_profile(df: pd.DataFrame) -> list[dict]:
    """GPT에게 줄 컬럼 메타 정보(컬럼명·추정 타입·예시값)만 구성 — 실제 행 데이터는 보내지 않음."""
    cols = [
        c for c in df.columns
        if c.lower() not in _EXCLUDED_COLS and not c.lower().endswith("_id")
    ][:MAX_PROFILE_COLS]

    profile = []
    for c in cols:
        series = df[c].dropna()
        if series.empty:
            continue
        if _is_numericish(series):
            kind = "numeric"
        elif _is_dateish(series):
            kind = "date"
        else:
            kind = "categorical"
        samples = series.astype(str).unique()[:5].tolist()
        profile.append({"column": c, "type": kind, "samples": samples})
    return profile


def _parse_mapping(text: str, valid_columns: set[str]) -> dict | None:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        raw = json.loads(match.group(0))
    except Exception:
        return None

    mapping: dict = {}
    for dim in ("recency", "frequency", "monetary"):
        entry = raw.get(dim)
        if not isinstance(entry, dict):
            continue
        col = entry.get("column")
        if not isinstance(col, str) or col not in valid_columns:
            continue
        mapping[dim] = {
            "column": col,
            "lower_is_better": bool(entry.get("lower_is_better", False)),
        }
    return mapping or None


def identify_rfm_columns_with_gpt(df: pd.DataFrame) -> dict | None:
    """컬럼 구조(컬럼명/타입/예시값)만 GPT에 보내 RFM 대체 변수를 식별.

    반환값은 {"recency": {"column": str, "lower_is_better": bool}, "frequency": {...}, "monetary": {...}}
    형태이며, 적절한 컬럼이 없으면 해당 키는 생략된다. 식별 실패 시 None.
    """
    profile = _column_profile(df)
    if not profile:
        return None

    valid_columns = {p["column"] for p in profile}
    profile_text = "\n".join(
        f"- {p['column']} ({p['type']}, 예시: {p['samples']})" for p in profile
    )

    prompt = (
        "당신은 CRM 데이터 분석가입니다. 아래는 한 CSV 파일의 컬럼 목록과 추정 타입, 예시값입니다.\n"
        "RFM(Recency-최근 구매/활동, Frequency-구매·활동 빈도, Monetary-구매 금액) 분석에 "
        "대체 지표로 쓸 수 있는 컬럼을 항목별로 최대 1개씩 골라주세요. "
        "적절한 컬럼이 없으면 해당 항목은 생략하세요.\n\n"
        f"[컬럼 목록]\n{profile_text}\n\n"
        "다른 설명 없이 아래 JSON 형식으로만 응답하세요. "
        "lower_is_better는 값이 작을수록 더 우수한(VIP에 가까운) 고객을 의미하는지 여부입니다.\n"
        '{"recency": {"column": "...", "lower_is_better": true}, '
        '"frequency": {"column": "...", "lower_is_better": false}, '
        '"monetary": {"column": "...", "lower_is_better": false}}'
    )

    try:
        resp = _gpt_client().chat.completions.create(
            model="gpt-5.4",
            max_completion_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        text = resp.choices[0].message.content or ""
    except Exception:
        return None

    return _parse_mapping(text, valid_columns)


def _quantile_score(values: pd.Series, lower_is_better: bool) -> pd.Series:
    """수치형 값을 1~4점으로 변환(결측·구분 불가 시 중간값 2.5점)."""
    valid = values.dropna()
    if valid.nunique() < 2:
        return pd.Series(2.5, index=values.index)
    try:
        ranks = pd.qcut(valid.rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    except ValueError:
        return pd.Series(2.5, index=values.index)
    if lower_is_better:
        ranks = 5 - ranks
    return ranks.reindex(values.index).fillna(2.5)


def _to_recency_days(series: pd.Series) -> pd.Series:
    """날짜 컬럼이면 '오늘로부터 며칠 전'으로, 이미 숫자(일수 등)면 그대로 반환."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().sum() >= max(3, len(series) * 0.3):
        return numeric
    dates = pd.to_datetime(series, errors="coerce")
    return (pd.Timestamp.now() - dates).dt.days


def classify_rfm_with_gpt(df: pd.DataFrame):
    """rfm_grade 컬럼이 없거나 비어 있을 때, AI가 식별한 R/F/M 대체 변수로 등급을 계산.

    GPT는 "어떤 컬럼을 쓸지"만 결정하고(구조화된 JSON), 실제 점수 계산·등급 분류는
    결정론적 코드로 수행한다(컬럼 구조가 달라도 항상 동일하게 동작하는 공통 로직).
    식별 실패·유효 컬럼 없음 시 None을 반환해 등급 미지정 상태를 유지한다
    (기존 동작과 동일하게 CustomerSegment.rfm_grade=None 처리됨).
    """
    if "rfm_grade" in df.columns and df["rfm_grade"].notna().any():
        return None

    mapping = identify_rfm_columns_with_gpt(df)
    if not mapping:
        return None

    dims = []
    if "recency" in mapping:
        recency_vals = _to_recency_days(df[mapping["recency"]["column"]])
        dims.append(_quantile_score(recency_vals, lower_is_better=True))
    if "frequency" in mapping:
        col = mapping["frequency"]["column"]
        freq_vals = pd.to_numeric(df[col], errors="coerce")
        dims.append(_quantile_score(freq_vals, mapping["frequency"]["lower_is_better"]))
    if "monetary" in mapping:
        col = mapping["monetary"]["column"]
        mon_vals = pd.to_numeric(df[col], errors="coerce")
        dims.append(_quantile_score(mon_vals, mapping["monetary"]["lower_is_better"]))

    if not dims:
        return None

    total = sum(dims)
    max_score, min_score = 4 * len(dims), 1 * len(dims)
    normalized = (total - min_score) / (max_score - min_score)

    def _grade(p: float) -> str:
        if p >= 0.8:
            return "vip"
        if p >= 0.6:
            return "loyal"
        if p >= 0.4:
            return "potential"
        if p >= 0.2:
            return "churn_risk"
        return "dormant"

    return normalized.apply(_grade)
