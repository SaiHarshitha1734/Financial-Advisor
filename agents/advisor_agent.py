"""Generate grounded financial recommendations from graph outputs."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


USAGE_LOG_PATH = Path(__file__).resolve().parents[1] / "outputs" / "token_usage.jsonl"


def _estimate_tokens(text: str) -> int:
	try:
		import tiktoken

		return len(tiktoken.get_encoding("cl100k_base").encode(text))
	except Exception:
		return round(len(text) / 4)


def response_content_text(response) -> str:
	content = getattr(response, "content", response)
	if isinstance(content, str):
		return content
	if isinstance(content, list):
		text_parts = []
		for block in content:
			if isinstance(block, str):
				text_parts.append(block)
			elif isinstance(block, dict) and isinstance(block.get("text"), str):
				text_parts.append(block["text"])
		return "\n".join(text_parts)
	return str(content)


def invoke_with_usage(llm, prompt: str, operation: str):
	response = llm.invoke(prompt)
	response_metadata = getattr(response, "response_metadata", {}) or {}
	usage_metadata = getattr(response, "usage_metadata", {}) or {}
	provider_usage = response_metadata.get("token_usage", {}) or {}
	usage = {**provider_usage, **usage_metadata}
	input_tokens = usage.get("prompt_tokens", usage.get("input_tokens"))
	output_tokens = usage.get("completion_tokens", usage.get("output_tokens"))
	total_tokens = usage.get("total_tokens")
	if total_tokens is None and input_tokens is not None and output_tokens is not None:
		total_tokens = input_tokens + output_tokens
	log_entry = {
		"timestamp": datetime.now(timezone.utc).isoformat(),
		"operation": operation,
		"model": os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
		"prompt_characters": len(prompt),
		"estimated_input_tokens": _estimate_tokens(prompt),
		"provider_input_tokens": input_tokens,
		"provider_output_tokens": output_tokens,
		"provider_total_tokens": total_tokens,
	}
	USAGE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
	with USAGE_LOG_PATH.open("a", encoding="utf-8") as usage_log:
		usage_log.write(json.dumps(log_entry) + "\n")
	return response


def build_advisor_prompt(
	profile: dict,
	risks: list[dict],
	goal_plan: dict,
	documents: list[dict],
	category_totals: dict | None = None,
	transactions: list[dict] | None = None,
	question: str | None = None,
) -> str:
	compact_json = lambda value: json.dumps(value, separators=(",", ":"))
	context = "\n\n".join(
		f"Source: {document['source']}\n{document['text']}" for document in documents
	)
	transaction_context = "\n".join(
		f"{item['date']} | {item['description']} | {item['amount']:.2f} | "
		f"{item['type']} | {item.get('category', 'Unknown')}"
		for item in (transactions or [])
	)
	transaction_section = (
		"Uploaded CSV transactions (date | description | amount | type | category):\n"
		f"{transaction_context}\n\n"
		if transactions
		else "Transaction-level rows omitted; use the supplied financial aggregates.\n\n"
	)
	return (
		"You are a cautious personal finance assistant. Use the supplied CSV facts first and "
		"the knowledge context for general principles. Use INR only; never invent facts or "
		"promise returns. State when data is insufficient. Answer directly in 120 words or fewer; "
		"avoid headings and long transaction lists. Give concise practical next steps.\n\n"
		f"Financial profile: {compact_json(profile)}\n"
		f"Risks: {compact_json(risks)}\n"
		f"Goal plan: {compact_json(goal_plan)}\n\n"
		f"Category totals: {compact_json(category_totals or {})}\n"
		f"{transaction_section}"
		f"User question: {question or 'Provide a brief personalized financial summary.'}\n\n"
		f"Knowledge context:\n{context}"
	)


def _deterministic_recommendations(profile: dict, risks: list[dict], goal_plan: dict) -> list[str]:
	recommendations = []
	if goal_plan["gap"] > 0:
		recommendations.append(
			f"Increase monthly goal savings by {goal_plan['gap']:.0f}, or extend the timeline."
		)
	if any(risk["risk"] == "High Shopping Spend" for risk in risks):
		recommendations.append("Set a monthly shopping limit and redirect the reduction toward the goal.")
	if any(risk["risk"] == "Subscription Creep" for risk in risks):
		recommendations.append("Review recurring subscriptions and cancel services you do not use.")
	if profile["savings_rate"] < 20:
		recommendations.append("Build a basic emergency reserve before taking on additional discretionary goals.")
	return recommendations or ["Maintain the current savings contribution and review it monthly."]


def generate_advice(
	profile: dict,
	risks: list[dict],
	goal_plan: dict,
	category_totals: dict,
	documents: list[dict],
	transactions: list[dict] | None = None,
	llm=None,
) -> dict:
	"""Return structured advice, optionally adding an LLM-generated narrative."""
	score = max(0, min(100, round(profile["savings_rate"] - len(risks) * 5 + 50)))
	result = {
		"financial_score": score,
		"recommendations": _deterministic_recommendations(profile, risks, goal_plan),
		"warnings": [risk["explanation"] for risk in risks],
		"sources": [document["source"] for document in documents],
		"narrative": None,
	}
	if llm is not None:
		response = invoke_with_usage(
			llm,
			build_advisor_prompt(
				profile,
				risks,
				goal_plan,
				documents,
				category_totals=category_totals,
				transactions=None,
			)
			,
			"analysis",
		)
		result["narrative"] = response_content_text(response)
	return result


def create_optional_llm():
	"""Create the Gemini chat model when GEMINI_API_KEY is configured."""
	api_key = os.getenv("GEMINI_API_KEY")
	if not api_key:
		return None
	try:
		from langchain_google_genai import ChatGoogleGenerativeAI
	except ModuleNotFoundError:
		return None

	return ChatGoogleGenerativeAI(
		model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
		google_api_key=api_key,
		temperature=0,
		thinking_level=os.getenv("GEMINI_THINKING_LEVEL", "minimal"),
		include_thoughts=False,
	)
