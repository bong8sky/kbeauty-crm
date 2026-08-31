"""CSV → DB(Customer, CustomerSegment, CSVDataRow) 적재."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from django.db import transaction
from django.utils import timezone

from customers.models import CSVDataRow, Customer, CustomerSegment, UploadedCSV
from customers.services.rfm_classifier import classify_rfm_with_gpt

SKIN_MAP = {
    "건성": "dry",
    "dry": "dry",
    "지성": "oily",
    "oily": "oily",
    "민감성": "sensitive",
    "sensitive": "sensitive",
    "복합성": "combination",
    "combination": "combination",
    "중성": "normal",
    "normal": "normal",
}

RFM_MAP = {
    "vip": "vip",
    "VIP": "vip",
    "우수": "loyal",
    "충성": "loyal",
    "loyal": "loyal",
    "일반": "potential",
    "potential": "potential",
    "잠재": "potential",
    "이탈위험": "churn_risk",
    "churn_risk": "churn_risk",
    "휴면": "dormant",
    "dormant": "dormant",
}

INTEREST_MAP = {
    "수분": "moisture",
    "보습": "moisture",
    "수분/보습": "moisture",
    "moisture": "moisture",
    "미백": "whitening",
    "톤업": "whitening",
    "미백/톤업": "whitening",
    "whitening": "whitening",
    "트러블": "trouble",
    "진정": "trouble",
    "트러블/진정": "trouble",
    "trouble": "trouble",
}


def _parse_bool(val) -> bool:
    if pd.isna(val):
        return True
    s = str(val).strip().lower()
    if s in ("false", "0", "no", "n"):
        return False
    return s in ("true", "1", "yes", "y", "t")


def _parse_churn(val) -> bool:
    if pd.isna(val):
        return False
    s = str(val).strip().lower()
    return s in ("높음", "high", "true", "1", "yes", "y")


def _parse_date(val):
    if pd.isna(val):
        return None
    try:
        return pd.to_datetime(val).date()
    except Exception:
        return None


def import_csv_to_db(upload: UploadedCSV, df: pd.DataFrame) -> dict:
    """업로드 CSV를 DB에 반영. 해당 사용자의 기존 활성 업로드는 완전히 삭제(파일+원본 행 포함)."""
    stats = {"customers": 0, "rows": 0, "errors": []}

    # 동일 사용자의 기존 활성 업로드 1건을 삭제 (CSVDataRow는 CASCADE, 실제 파일은 post_delete 시그널로 제거)
    UploadedCSV.objects.filter(is_active=True, user=upload.user).exclude(pk=upload.pk).delete()
    upload.is_active = True
    upload.save(update_fields=["is_active"])

    CSVDataRow.objects.filter(upload=upload).delete()

    user = upload.user

    # 이전 CSV로 생성된 Customer(+CASCADE: CustomerSegment/PurchaseHistory/ReviewSentiment) 전체 삭제
    # → RFM 대시보드가 현재 활성 업로드 데이터만 반영하도록 전체 교체 방식 적용
    Customer.objects.filter(user=user).delete()

    # rfm_grade 컬럼이 없으면 다른 컬럼 데이터를 근거로 GPT가 등급을 추론
    gpt_rfm_grades = classify_rfm_with_gpt(df)

    with transaction.atomic():
        for idx, row in df.iterrows():
            row_dict = {k: (None if pd.isna(v) else v) for k, v in row.items()}
            for k, v in row_dict.items():
                if hasattr(v, "isoformat"):
                    row_dict[k] = v.isoformat() if hasattr(v, "isoformat") else str(v)

            CSVDataRow.objects.create(upload=upload, data=row_dict)
            stats["rows"] += 1

            name = row_dict.get("name")
            email = row_dict.get("email")
            if not name or not email:
                continue

            try:
                phone = str(row_dict.get("phone") or f"auto-{email}")
                is_active = _parse_bool(row_dict.get("is_active", True))
                joined = _parse_date(row_dict.get("joined_date")) or timezone.now().date()

                customer, _ = Customer.objects.update_or_create(
                    email=str(email).strip(),
                    user=user,
                    defaults={
                        "name": str(name).strip(),
                        "phone": phone[:20],
                        "is_active": is_active,
                        "joined_date": joined,
                    },
                )

                skin_raw = row_dict.get("skin_type")
                rfm_raw = row_dict.get("rfm_grade")
                churn_raw = row_dict.get("churn_risk")
                last_purchase = _parse_date(row_dict.get("last_purchase_date"))
                interest_raw = row_dict.get("interest_category")

                skin = SKIN_MAP.get(str(skin_raw).strip(), None) if skin_raw else None
                rfm = RFM_MAP.get(str(rfm_raw).strip(), None) if rfm_raw else None
                if rfm is None and gpt_rfm_grades is not None:
                    rfm = gpt_rfm_grades.get(idx)
                churn = _parse_churn(churn_raw) if churn_raw is not None else False
                interest = INTEREST_MAP.get(str(interest_raw).strip(), None) if interest_raw else None

                CustomerSegment.objects.update_or_create(
                    customer=customer,
                    defaults={
                        "skin_type": skin,
                        "rfm_grade": rfm,
                        "churn_risk": churn,
                        "last_purchase_date": last_purchase,
                        "interest_category": interest,
                    },
                )
                stats["customers"] += 1
            except Exception as exc:
                stats["errors"].append(str(exc))

    upload.imported_rows = stats["rows"]
    upload.imported_customers = stats["customers"]
    upload.save(update_fields=["imported_rows", "imported_customers"])
    return stats
