"""LangGraph workflow for the deterministic finance analysis pipeline."""

from typing import TypedDict
from agents.advisor_agent import create_optional_llm, generate_advice

from langgraph.graph import END, START, StateGraph

from agents.expense_categorizer import categorize_transactions, summarize_categories
from agents.financial_profile import build_financial_profile
from agents.goal_planner import plan_goal
from agents.retriever_agent import retrieve
from agents.risk_detector import detect_risks
from agents.transaction_parser import parse_transactions


class FinanceState(TypedDict, total=False):
	csv_path: str
	vector_db_path: str
	goal_name: str
	target_amount: float
	timeline_months: int
	query: str
	transactions: list[dict]
	category_totals: dict[str, float]
	profile: dict
	risks: list[dict]
	goal_plan: dict
	retrieved_documents: list[dict]
	advisor: dict
	report: dict


def parse_node(state: FinanceState) -> dict:
	return {"transactions": parse_transactions(state["csv_path"])}


def categorize_node(state: FinanceState) -> dict:
	transactions = categorize_transactions(state["transactions"])
	return {
		"transactions": transactions,
		"category_totals": summarize_categories(transactions),
	}


def profile_node(state: FinanceState) -> dict:
	return {"profile": build_financial_profile(state["transactions"])}


def risk_node(state: FinanceState) -> dict:
	return {"risks": detect_risks(state["profile"], state["category_totals"])}


def goal_node(state: FinanceState) -> dict:
	months = state["timeline_months"]
	monthly_savings = state["profile"]["savings"] / max(1, len({item["date"][:7] for item in state["transactions"]}))
	return {
		"goal_plan": plan_goal(state["target_amount"], months, monthly_savings)
	}


def retrieval_node(state: FinanceState) -> dict:
	query = state.get("query") or f"How should I plan savings for {state['goal_name']}?"
	return {
		"retrieved_documents": retrieve(query, state["vector_db_path"], top_k=3)
	}


def report_node(state: FinanceState) -> dict:
	advisor = generate_advice(
		state["profile"],
		state["risks"],
		state["goal_plan"],
		state["category_totals"],
		state["retrieved_documents"],
		transactions=state["transactions"],
		llm=create_optional_llm(),
	)
	return {
		"advisor": advisor,
		"report": {
			**advisor,
			"profile": state["profile"],
			"category_totals": state["category_totals"],
			"risks": state["risks"],
			"goal_plan": state["goal_plan"],
		}
	}


def build_finance_graph():
	workflow = StateGraph(FinanceState)
	workflow.add_node("parse", parse_node)
	workflow.add_node("categorize", categorize_node)
	workflow.add_node("profile", profile_node)
	workflow.add_node("risk", risk_node)
	workflow.add_node("goal", goal_node)
	workflow.add_node("retrieve", retrieval_node)
	workflow.add_node("report", report_node)
	workflow.add_edge(START, "parse")
	workflow.add_edge("parse", "categorize")
	workflow.add_edge("categorize", "profile")
	workflow.add_edge("profile", "risk")
	workflow.add_edge("risk", "goal")
	workflow.add_edge("goal", "retrieve")
	workflow.add_edge("retrieve", "report")
	workflow.add_edge("report", END)
	return workflow.compile()


finance_graph = build_finance_graph()
