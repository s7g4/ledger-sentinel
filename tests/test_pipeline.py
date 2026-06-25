import pandas as pd

from app.pipeline.anomaly import detect_anomalies
from app.pipeline.cleaner import clean_csv
from app.pipeline.llm import _parse_llm_json


def test_clean_csv():
    raw_data = {
        "txn_id": ["TX01", "", "TX01", "TX03"],
        "date": ["15-07-2024", "2024/07/16", "15-07-2024", "invalid-date"],
        "merchant": [" Swiggy ", "Ola", " Swiggy ", "Amazon"],
        "amount": ["$150.00", "200", "$150.00", "invalid-amount"],
        "currency": ["inr", "USD", "inr", "USD"],
        "status": ["completed", "failed", "completed", "completed"],
        "category": ["", "Transport", "", "Shopping"],
    }
    df = pd.DataFrame(raw_data)
    cleaned_df = clean_csv(df)

    # Output should drop invalid-amount, drop duplicate TX01 row, format status/currency to uppercase,
    # fill blank category, convert date formats, strip merchant whitespace.
    assert len(cleaned_df) == 2  # one dropped as invalid amount, one duplicate dropped
    assert cleaned_df.loc[0, "txn_id"] == "TX01"
    assert cleaned_df.loc[0, "date"] == "2024-07-15"
    assert cleaned_df.loc[0, "merchant"] == "Swiggy"
    assert cleaned_df.loc[0, "amount"] == 150.0
    assert cleaned_df.loc[0, "currency"] == "INR"
    assert cleaned_df.loc[0, "status"] == "COMPLETED"
    assert cleaned_df.loc[0, "category"] == "Uncategorised"

    assert cleaned_df.loc[1, "txn_id"] == "GEN-0001"  # Generated ID for empty string
    assert cleaned_df.loc[1, "date"] == "2024-07-16"
    assert cleaned_df.loc[1, "amount"] == 200.0


def test_detect_anomalies():
    data = {
        "account_id": ["ACC01", "ACC01", "ACC01", "ACC02"],
        "amount": [10.0, 12.0, 100.0, 50.0],
        "currency": ["INR", "INR", "INR", "USD"],
        "merchant": ["Swiggy", "Swiggy", "Swiggy", "Swiggy"],
    }
    df = pd.DataFrame(data)
    anomaly_df = detect_anomalies(df)

    assert not anomaly_df.loc[0, "is_anomaly"]
    assert not anomaly_df.loc[1, "is_anomaly"]

    # Median for ACC01 is 12.0 (or similar depending on odd/even). Let's check:
    # 10.0, 12.0, 100.0. Median is 12.0. 100.0 is > 3 * 12.0 = 36.0, so it's an anomaly.
    assert anomaly_df.loc[2, "is_anomaly"]
    assert "amount 100.00 is >3x account median" in anomaly_df.loc[2, "anomaly_reason"]

    # ACC02 has USD charge onSwiggy (domestic merchant)
    assert anomaly_df.loc[3, "is_anomaly"]
    assert "USD charge on a domestic-only merchant" in anomaly_df.loc[3, "anomaly_reason"]


def test_parse_llm_json():
    # Test text parsing with markdown code block
    text_with_markdown = '```json\n{"TXN001": "Food"}\n```'
    parsed = _parse_llm_json(text_with_markdown)
    assert parsed == {"TXN001": "Food"}

    # Test text parsing without markdown code block
    text_plain = '{"TXN001": "Food"}'
    parsed = _parse_llm_json(text_plain)
    assert parsed == {"TXN001": "Food"}
