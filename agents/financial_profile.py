"""Calculate core cash-flow metrics."""


def build_financial_profile(transactions: list[dict]) -> dict:
	income = sum(float(item["amount"]) for item in transactions if item["type"] == "Credit")
	expenses = sum(abs(float(item["amount"])) for item in transactions if item["type"] == "Debit")
	savings = income - expenses
	savings_rate = (savings / income * 100) if income else 0.0
	expense_ratio = (expenses / income * 100) if income else 0.0
	return {
		"income": round(income, 2),
		"expenses": round(expenses, 2),
		"savings": round(savings, 2),
		"savings_rate": round(savings_rate, 2),
		"expense_ratio": round(expense_ratio, 2),
	}
