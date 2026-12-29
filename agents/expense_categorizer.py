"""Categorize transactions using transparent merchant rules."""

from collections import defaultdict
from typing import Dict, Iterable, List


CATEGORY_KEYWORDS = {
	"Income": ("salary", "bonus", "income"),
	"Housing": ("rent", "mortgage"),
	"Groceries": ("bigbasket", "grocery"),
	"Food": ("swiggy", "zomato", "starbucks", "restaurant"),
	"Transport": ("uber", "petrol", "fuel", "ola", "metro"),
	"Subscriptions": ("netflix", "spotify", "subscription"),
	"Shopping": ("amazon", "flipkart", "shopping", "mall"),
	"Entertainment": ("movie", "cinema", "game"),
	"Utilities": ("electricity", "internet", "mobile", "utility"),
	"Debt": ("emi", "loan", "credit card"),
	"Investments": ("mutual fund", "sip", "investment"),
	"Medical": ("medical", "hospital", "pharmacy"),
}


def categorize_transaction(description: str) -> str:
	normalized = description.lower()
	for category, keywords in CATEGORY_KEYWORDS.items():
		if any(keyword in normalized for keyword in keywords):
			return category
	return "Other"


def categorize_transactions(transactions: Iterable[dict]) -> List[dict]:
	return [
		{**transaction, "category": categorize_transaction(transaction["description"])}
		for transaction in transactions
	]


def summarize_categories(transactions: Iterable[dict]) -> Dict[str, float]:
	totals = defaultdict(float)
	for transaction in transactions:
		if transaction["type"] == "Debit":
			totals[transaction["category"]] += abs(float(transaction["amount"]))
	return dict(sorted(totals.items()))
