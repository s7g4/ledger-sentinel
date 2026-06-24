from datetime import datetime

import pandas as pd

_DATE_FORMATS = ("%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d")


def _parse_date(val: str) -> str | None:
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(str(val).strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def clean_csv(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["date"] = df["date"].apply(_parse_date)

    df["amount"] = (
        df["amount"].astype(str).str.lstrip("$").str.strip()
    )
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df = df.dropna(subset=["amount"])

    df["status"] = df["status"].str.upper().str.strip()
    df["currency"] = df["currency"].str.upper().str.strip()
    df["merchant"] = df["merchant"].str.strip()

    df["category"] = (
        df["category"].fillna("").str.strip()
        .replace("", "Uncategorised")
    )

    df["notes"] = df.get("notes", pd.Series("", index=df.index)).fillna("")

    df = df.drop_duplicates()

    # stable counter via closure — avoids the mutable-list hack
    _n = {"i": 0}
    def _fill_txn_id(x):
        if not str(x).strip() or str(x).strip().lower() == "nan":
            _n["i"] += 1
            return f"GEN-{_n['i']:04d}"
        return x

    df["txn_id"] = df["txn_id"].apply(_fill_txn_id)

    return df.reset_index(drop=True)
