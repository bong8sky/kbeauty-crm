import pandas as pd


def _json_safe(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def extract_csv_meta(file) -> dict:
    df = pd.read_csv(file)
    sample = []
    for row in df.head(3).to_dict(orient="records"):
        sample.append({k: _json_safe(v) for k, v in row.items()})

    meta = {
        "columns": list(df.columns),
        "shape": [int(df.shape[0]), int(df.shape[1])],
        "dtypes": {k: str(v) for k, v in df.dtypes.astype(str).to_dict().items()},
        "sample": sample,
        "null_counts": {k: int(v) for k, v in df.isnull().sum().to_dict().items()},
    }
    return meta, df