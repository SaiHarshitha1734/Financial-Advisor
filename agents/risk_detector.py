"""Detect explainable financial risks from normalized transactions."""


def detect_risks(profile: dict, category_totals: dict) -> list[dict]:
	risks = []
	if profile["savings_rate"] < 20:
		risks.append({"risk": "Low Savings Rate", "severity": "High", "explanation": "Less than 20% of income is saved."})
	shopping = category_totals.get("Shopping", 0)
	if profile["income"] and shopping / profile["income"] >= 0.10:
		risks.append({"risk": "High Shopping Spend", "severity": "Medium", "explanation": "Shopping is at least 10% of income."})
	if category_totals.get("Subscriptions", 0) > 1000:
		risks.append({"risk": "Subscription Creep", "severity": "Low", "explanation": "Recurring subscriptions exceed 1,000 in the observed period."})
	if not category_totals.get("Investments"):
		risks.append({"risk": "No Investment Contributions", "severity": "Medium", "explanation": "No investment contribution was found in the observed transactions."})
	return risks
