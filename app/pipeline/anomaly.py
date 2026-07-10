import pandas as pd

# INR-only merchants — a USD charge from any of these is a likely fraud signal.
# Amazon is intentionally excluded: it operates internationally so USD charges are valid.
DOMESTIC_MERCHANTS = frozenset(
    {
        "swiggy",
        "ola",
        "irctc",
        "zomato",
        "bigbasket",
        "blinkit",
        "jio recharge",
        "hdfc atm",
        "bookmyshow",
        "flipkart",
    }
)


def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["is_anomaly"] = False
    df["anomaly_reason"] = ""

    if df.empty:
        return df

    # Rule 1: flag amounts that exceed 3x the account-level median spend.
    # Compute per-account medians once, then broadcast via map — avoids iterrows.
    # Formatting runs over the *full* column (never an empty selection) so the
    # result always comes back as strings — Series.map() on an empty slice
    # skips calling the formatter and silently keeps the numeric dtype, which
    # breaks the string concatenation below whenever zero rows are flagged.
    acct_medians = df.groupby("account_id")["amount"].transform("median")
    high_spend_mask = (acct_medians > 0) & (df["amount"] > 3 * acct_medians)
    high_spend_reason = (
        "amount "
        + df["amount"].map("{:.2f}".format)
        + " is >3x account median ("
        + acct_medians.map("{:.2f}".format)
        + ")"
    )
    df.loc[high_spend_mask, "anomaly_reason"] = high_spend_reason[high_spend_mask]

    # Rule 2: domestic-only merchant billed in USD.
    usd_domestic_mask = (df["currency"] == "USD") & (
        df["merchant"].str.lower().str.strip().isin(DOMESTIC_MERCHANTS)
    )
    existing = df["anomaly_reason"]
    combined_reason = (
        existing.where(existing == "", existing + "; ") + "USD charge on a domestic-only merchant"
    )
    df.loc[usd_domestic_mask, "anomaly_reason"] = combined_reason[usd_domestic_mask]

    df["is_anomaly"] = high_spend_mask | usd_domestic_mask
    # Store None for clean rows so the DB column stays nullable
    df["anomaly_reason"] = df["anomaly_reason"].replace("", None)

    return df
