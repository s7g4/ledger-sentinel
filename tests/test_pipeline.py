from unittest.mock import MagicMock, patch

import pandas as pd

from app.core.config import settings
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


def test_detect_anomalies_with_zero_anomalies_does_not_crash():
    # Regression test: Series.map() on an empty boolean selection skips
    # calling the formatter and keeps the numeric dtype, which used to blow
    # up the "amount " + <series> string concatenation whenever nothing in
    # the batch triggered the high-spend rule (i.e. most normal datasets).
    data = {
        "account_id": ["ACC01", "ACC01", "ACC02"],
        "amount": [10.0, 10.0, 20.0],
        "currency": ["INR", "INR", "INR"],
        "merchant": ["Costco", "Costco", "Target"],
    }
    df = pd.DataFrame(data)
    anomaly_df = detect_anomalies(df)

    assert not anomaly_df["is_anomaly"].any()
    assert anomaly_df["anomaly_reason"].isna().all()


def test_detect_anomalies_with_empty_dataframe():
    df = pd.DataFrame({"account_id": [], "amount": [], "currency": [], "merchant": []})
    anomaly_df = detect_anomalies(df)

    assert len(anomaly_df) == 0
    assert "is_anomaly" in anomaly_df.columns
    assert "anomaly_reason" in anomaly_df.columns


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


def test_generate_narrative_parses_response():
    mock_resp = MagicMock()
    mock_resp.text = (
        '{"total_spend_inr": 100.0, "total_spend_usd": 0.0, "top_merchants": ["Swiggy"], '
        '"anomaly_count": 1, "narrative": "All good.", "risk_level": "low"}'
    )

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        mock_get_model.return_value.generate_content.return_value = mock_resp
        from app.pipeline.llm import generate_narrative

        result = generate_narrative({"total_spend_inr": 100.0, "anomaly_count": 1})

    assert result["narrative"] == "All good."
    assert result["risk_level"] == "low"


def test_generate_narrative_handles_markdown_fences():
    mock_resp = MagicMock()
    mock_resp.text = '```json\n{"narrative": "Fenced.", "risk_level": "medium"}\n```'

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        mock_get_model.return_value.generate_content.return_value = mock_resp
        from app.pipeline.llm import generate_narrative

        result = generate_narrative({})

    assert result["narrative"] == "Fenced."
    assert result["risk_level"] == "medium"


def test_demo_mode_classify_batch_is_deterministic_and_needs_no_model(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        from app.pipeline.llm import classify_batch

        result = classify_batch(
            [
                {"txn_id": "TXN001", "merchant": "Swiggy"},
                {"txn_id": "TXN002", "merchant": "Some Unknown Shop"},
            ]
        )

    mock_get_model.assert_not_called()
    assert result == {"TXN001": "Food", "TXN002": "Other"}


def test_demo_mode_generate_narrative_is_deterministic_and_needs_no_model(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    with patch("app.pipeline.llm._get_model") as mock_get_model:
        from app.pipeline.llm import generate_narrative

        result = generate_narrative(
            {
                "total_spend_inr": 150.0,
                "total_spend_usd": 0.0,
                "top_merchants": ["Swiggy"],
                "anomaly_count": 0,
            }
        )

    mock_get_model.assert_not_called()
    assert result["risk_level"] == "low"
    assert "[Demo mode]" in result["narrative"]
    assert "Swiggy" in result["narrative"]


def test_demo_mode_risk_level_escalates_with_anomaly_count(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    from app.pipeline.llm import generate_narrative

    assert generate_narrative({"anomaly_count": 0})["risk_level"] == "low"
    assert generate_narrative({"anomaly_count": 2})["risk_level"] == "medium"
    assert generate_narrative({"anomaly_count": 3})["risk_level"] == "high"


def test_settings_demo_mode_reflects_api_key_presence(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    assert settings.demo_mode is True

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "a-real-key")
    assert settings.demo_mode is False
