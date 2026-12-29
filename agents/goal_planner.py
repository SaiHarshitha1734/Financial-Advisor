"""Evaluate whether current monthly savings support a financial goal."""

import math


def plan_goal(target_amount: float, timeline_months: int, monthly_savings: float) -> dict:
	if target_amount <= 0 or timeline_months <= 0:
		raise ValueError("target_amount and timeline_months must be positive")
	required_savings = math.ceil(target_amount / timeline_months)
	gap = max(0, required_savings - monthly_savings)
	return {
		"target_amount": round(float(target_amount), 2),
		"timeline_months": int(timeline_months),
		"current_savings": round(float(monthly_savings), 2),
		"required_savings": required_savings,
		"gap": round(gap, 2),
		"status": "On Track" if gap == 0 else "At Risk",
	}
