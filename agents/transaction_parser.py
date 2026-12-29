"""Load and normalize transaction CSV data."""

import csv
from pathlib import Path
from typing import Dict, List, Union


Transaction = Dict[str, Union[str, float]]


def parse_transactions(source: Union[str, Path]) -> List[Transaction]:
	"""Return normalized transactions from a CSV path."""
	path = Path(source)
	with path.open("r", newline="", encoding="utf-8-sig") as handle:
		reader = csv.DictReader(handle)
		required = {"Date", "Description", "Amount", "Type"}
		if not reader.fieldnames or not required.issubset(reader.fieldnames):
			raise ValueError("CSV must contain Date, Description, Amount, and Type columns")

		transactions = []
		for row_number, row in enumerate(reader, start=2):
			try:
				amount = float(row["Amount"])
			except (TypeError, ValueError) as exc:
				raise ValueError(f"Invalid Amount on CSV row {row_number}") from exc
			description = (row["Description"] or "").strip()
			transaction_type = (row["Type"] or "").strip().title()
			if not description or transaction_type not in {"Credit", "Debit"}:
				raise ValueError(f"Invalid transaction on CSV row {row_number}")
			transactions.append(
				{
					"date": (row["Date"] or "").strip(),
					"description": description,
					"amount": amount,
					"type": transaction_type,
				}
			)
	return transactions
