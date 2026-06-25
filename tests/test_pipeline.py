from unittest.mock import MagicMock, patch

import pandas as pd

from app.pipeline.anomaly import detect_anomalies
from app.pipeline.cleaner import clean_csv


def test_clean_csv():
    raw_data = {
        "txn_id": ["TX01", "", "TX01", "", "TX03"],
        "date": ["15-07-2024", "2024/07/16", "15-07-2024", "16-07-2024", "invalid-date"],
        "merchant": [" Swiggy ", "Ola", " Swiggy ", "Uber", "Amazon"],
        "amount": ["$150.00", "200", "$150.00", "300", "invalid-amount"],
        "currency": ["inr", "USD", "inr", "USD", "USD"],
        "status": ["completed", "failed", "completed", "completed", "completed"],
        "category": ["", "Transport", "", "Transport", "Shopping"],
    }
    df = pd.DataFrame(raw_data)
    cleaned_df = clean_csv(df)

    # TX01 duplicate is dropped (keep first); invalid-amount row dropped.
    # The two rows with empty txn_ids must be retained with unique generated IDs.
    assert len(cleaned_df) == 3
    assert cleaned_df.loc[0, "txn_id"] == "TX01"
    assert cleaned_df.loc[0, "date"] == "2024-07-15"
    assert cleaned_df.loc[0, "merchant"] == "Swiggy"
    assert cleaned_df.loc[0, "amount"] == 150.0
    assert cleaned_df.loc[0, "currency"] == "INR"
    assert cleaned_df.loc[0, "status"] == "COMPLETED"
    assert cleaned_df.loc[0, "category"] == "Uncategorised"

    assert cleaned_df.loc[1, "txn_id"] == "GEN-0001"
    assert cleaned_df.loc[1, "date"] == "2024-07-16"
    assert cleaned_df.loc[1, "amount"] == 200.0

    assert cleaned_df.loc[2, "txn_id"] == "GEN-0002"
    assert cleaned_df.loc[2, "date"] == "2024-07-16"
    assert cleaned_df.loc[2, "amount"] == 300.0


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

    # median([10, 12, 100]) = 12; threshold = 3 * 12 = 36; 100 exceeds it
    assert anomaly_df.loc[2, "is_anomaly"]
    assert "amount 100.00 is >3x account median" in anomaly_df.loc[2, "anomaly_reason"]

    # Swiggy is a domestic-only merchant; ACC02 billed in USD
    assert anomaly_df.loc[3, "is_anomaly"]
    assert "USD charge on a domestic-only merchant" in anomaly_df.loc[3, "anomaly_reason"]


def test_classify_batch_parses_response():
    mock_resp = MagicMock()
    mock_resp.text = '{"TXN001": "Food", "TXN002": "Transport"}'

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        mock_get_model.return_value.generate_content.return_value = mock_resp
        from app.pipeline.llm import classify_batch

        result = classify_batch([{"txn_id": "TXN001"}, {"txn_id": "TXN002"}])

    assert result == {"TXN001": "Food", "TXN002": "Transport"}


def test_classify_batch_handles_markdown_fences():
    mock_resp = MagicMock()
    mock_resp.text = '```json\n{"TXN001": "Food"}\n```'

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        mock_get_model.return_value.generate_content.return_value = mock_resp
        from app.pipeline.llm import classify_batch

        result = classify_batch([{"txn_id": "TXN001"}])

    assert result == {"TXN001": "Food"}
