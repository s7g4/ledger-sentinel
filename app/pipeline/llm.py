import logging
import os

import google.generativeai as genai
import json
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

genai.configure(api_key=os.environ["GEMINI_API_KEY"])
_model = genai.GenerativeModel("gemini-1.5-flash")

VALID_CATEGORIES = [
    "Food", "Shopping", "Travel", "Transport",
    "Utilities", "Cash Withdrawal", "Entertainment", "Other",
]

_CLASSIFY_PROMPT = """\
You are a financial transaction classifier.
Classify each transaction into exactly one of: {categories}.
Return ONLY a valid JSON object mapping txn_id to category, e.g. {{"TXN001": "Food"}}.
No explanation, no markdown fences.

Transactions:
{transactions}"""

_NARRATIVE_PROMPT = """\
Analyze these transaction statistics and return ONLY a valid JSON object with keys:
total_spend_inr, total_spend_usd, top_merchants (list[str], top 3),
anomaly_count, narrative (2-3 sentences), risk_level (low|medium|high).
No markdown fences.

Data:
{data}"""


def _parse_llm_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(
            l for l in lines if not l.strip().startswith("```")
        ).strip()
    return json.loads(text)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def classify_batch(transactions: list[dict]) -> dict:
    prompt = _CLASSIFY_PROMPT.format(
        categories=", ".join(VALID_CATEGORIES),
        transactions=json.dumps(transactions, indent=2),
    )
    resp = _model.generate_content(prompt)
    return _parse_llm_json(resp.text)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def generate_narrative(summary_data: dict) -> dict:
    prompt = _NARRATIVE_PROMPT.format(data=json.dumps(summary_data, indent=2))
    resp = _model.generate_content(prompt)
    return _parse_llm_json(resp.text)
