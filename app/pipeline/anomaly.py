import pandas as pd

# Brands that only operate domestically — a USD charge from these is suspicious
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
        "amazon",
    }
)


def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["is_anomaly"] = False
    df["anomaly_reason"] = None

    medians = df.groupby("account_id")["amount"].median()

    for idx, row in df.iterrows():
        reasons = []

        acct_median = medians.get(row["account_id"], 0)
        if acct_median and row["amount"] > 3 * acct_median:
            reasons.append(f"amount {row['amount']:.2f} is >3x account median ({acct_median:.2f})")

        if row["currency"] == "USD" and row["merchant"].lower().strip() in DOMESTIC_MERCHANTS:
            reasons.append("USD charge on a domestic-only merchant")

        if reasons:
            df.at[idx, "is_anomaly"] = True
            df.at[idx, "anomaly_reason"] = "; ".join(reasons)

    return df
