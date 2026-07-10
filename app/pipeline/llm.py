import json
import logging

import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings

logger = structlog.get_logger()

# Lazy-initialised to avoid import-time side effects and to allow tests to
# patch settings before the client is constructed.
_model = None


def _get_model():
    global _model
    if _model is None:
        import google.generativeai as genai

        genai.configure(api_key=settings.GEMINI_API_KEY)
        _model = genai.GenerativeModel("gemini-1.5-flash")
        logging.getLogger("google.generativeai").setLevel(logging.WARNING)
    return _model


VALID_CATEGORIES = [
    "Food",
    "Shopping",
    "Travel",
    "Transport",
    "Utilities",
    "Cash Withdrawal",
    "Entertainment",
    "Other",
]

# Merchant keyword -> category, used by the demo-mode classifier below.
# Plain keyword matching, not an LLM stand-in: it just needs to be
# deterministic so the pipeline works without an API key.
_DEMO_MERCHANT_CATEGORIES: dict[str, str] = {
    "swiggy": "Food",
    "zomato": "Food",
    "bigbasket": "Food",
    "blinkit": "Food",
    "starbucks": "Food",
    "flipkart": "Shopping",
    "amazon": "Shopping",
    "myntra": "Shopping",
    "ola": "Transport",
    "uber": "Transport",
    "irctc": "Travel",
    "makemytrip": "Travel",
    "jio recharge": "Utilities",
    "electricity board": "Utilities",
    "hdfc atm": "Cash Withdrawal",
    "atm withdrawal": "Cash Withdrawal",
    "bookmyshow": "Entertainment",
    "netflix": "Entertainment",
}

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
        text = "\n".join(line for line in lines if not line.strip().startswith("```")).strip()
    res = json.loads(text)
    if not isinstance(res, dict):
        raise ValueError("LLM response did not parse as a JSON object")
    return res


def _demo_classify_batch(transactions: list[dict]) -> dict:
    result = {}
    for txn in transactions:
        merchant = str(txn.get("merchant", "")).strip().lower()
        result[txn["txn_id"]] = _DEMO_MERCHANT_CATEGORIES.get(merchant, "Other")
    return result


def _demo_generate_narrative(summary_data: dict) -> dict:
    anomaly_count = summary_data.get("anomaly_count", 0)
    top_merchants = summary_data.get("top_merchants", [])
    risk_level = "low" if anomaly_count == 0 else "medium" if anomaly_count <= 2 else "high"

    merchants_str = ", ".join(top_merchants) if top_merchants else "no significant merchants"
    narrative = (
        f"[Demo mode] Spend of {summary_data.get('total_spend_inr', 0):.2f} INR and "
        f"{summary_data.get('total_spend_usd', 0):.2f} USD was processed. "
        f"Top merchants by spend: {merchants_str}. "
        f"{anomaly_count} anomal{'y was' if anomaly_count == 1 else 'ies were'} flagged."
    )
    return {
        "total_spend_inr": summary_data.get("total_spend_inr"),
        "total_spend_usd": summary_data.get("total_spend_usd"),
        "top_merchants": top_merchants,
        "anomaly_count": anomaly_count,
        "narrative": narrative,
        "risk_level": risk_level,
    }


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def _classify_batch_llm(transactions: list[dict]) -> dict:
    prompt = _CLASSIFY_PROMPT.format(
        categories=", ".join(VALID_CATEGORIES),
        transactions=json.dumps(transactions, indent=2),
    )
    resp = _get_model().generate_content(prompt)
    return _parse_llm_json(resp.text)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def _generate_narrative_llm(summary_data: dict) -> dict:
    prompt = _NARRATIVE_PROMPT.format(data=json.dumps(summary_data, indent=2))
    resp = _get_model().generate_content(prompt)
    return _parse_llm_json(resp.text)


def classify_batch(transactions: list[dict]) -> dict:
    if settings.demo_mode:
        return _demo_classify_batch(transactions)
    return _classify_batch_llm(transactions)


def generate_narrative(summary_data: dict) -> dict:
    if settings.demo_mode:
        return _demo_generate_narrative(summary_data)
    return _generate_narrative_llm(summary_data)
