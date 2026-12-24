# Ledgerwise Personal Finance Advisor

Ledgerwise is a local-first personal finance decision-support application. It reads a transaction CSV, categorizes spending with transparent merchant rules, calculates cash-flow metrics, detects explainable risk signals, evaluates a savings goal, retrieves relevant financial education, and displays the result in a Streamlit dashboard.

The application supports financial decisions but does not provide regulated financial advice. Its deterministic analysis works without an API key. When configured, an OpenAI-compatible Capgemini Generative Engine One endpoint can add a grounded narrative and answer questions in the chat panel.

## What The Project Does

Given a transaction export and a goal such as `Buy a car`, Ledgerwise:

1. Validates and normalizes each CSV row.
2. Assigns a spending category using keyword rules.
3. Separates credits from debit expenses.
4. Calculates income, expenses, savings, savings rate, and expense ratio.
5. Checks for low savings, high shopping spend, subscription creep, and missing investment contributions.
6. Calculates the monthly contribution required to reach the selected goal.
7. Retrieves relevant passages from the local personal-finance knowledge base.
8. Produces structured recommendations and an optional LLM-generated narrative.
9. Presents the result through dashboard, risk, goal, verdict, charts, and chat views.

## Architecture

```mermaid
flowchart TD
	A[Transaction CSV] --> B[Transaction parser]
	B --> C[Rule-based categorizer]
	C --> D[Financial profile]
	C --> E[Category totals]
	D --> F[Risk detector]
	D --> G[Goal planner]
	H[Markdown knowledge base] --> I[Chroma vector store]
	I --> J[Retriever]
	F --> K[Advisor]
	G --> K
	D --> K
	E --> K
	J --> K
	K --> L[Structured report]
	L --> M[Streamlit dashboard]
	M --> N[Grounded chat]
	N --> J
	N --> O[Optional LLM answer]
```

The LangGraph workflow in `graphs/finance_graph.py` is:

```text
START -> parse -> categorize -> profile -> risk -> goal -> retrieve -> report -> END
```

Each node returns a small state update. The final report combines advisor output with the profile, category totals, risks, and goal plan.

## Repository Structure

```text
.
|-- agents/
|   |-- advisor_agent.py       Structured recommendations and optional LLM narrative
|   |-- expense_categorizer.py Merchant keyword categorization and totals
|   |-- financial_profile.py   Income, expenses, savings, and ratios
|   |-- goal_planner.py        Required monthly savings and goal status
|   |-- retriever_agent.py     Markdown ingestion, embeddings, and Chroma queries
|   |-- risk_detector.py       Explainable threshold-based risk signals
|   |-- transaction_parser.py  CSV validation and normalization
|-- app/
|   |-- streamlit_app.py       Streamlit UI, upload workflow, dashboard, and chat
|-- data/                      Markdown personal-finance knowledge base
|-- graphs/
|   |-- finance_graph.py       LangGraph orchestration
|-- prompts/                   Prompt reference files
|-- tests/                     unittest coverage
|-- transactions.csv           Sample input dataset
|-- vectordb/                  Persistent local Chroma database
|-- build_vectorstore.py       Knowledge-base indexing command
|-- main.py                    Reserved entrypoint; currently empty
|-- requirements.txt           Python dependencies
```

## Data Flow In Detail

### CSV Parsing

`agents/transaction_parser.py` requires these exact column names:

```text
Date, Description, Amount, Type
```

The parser accepts UTF-8 and UTF-8-with-BOM files. It converts `Amount` to `float`, trims descriptions, normalizes `Type` to title case, and accepts only `Credit` or `Debit`. Invalid headers, amounts, descriptions, or transaction types raise `ValueError`, including the CSV row number when applicable.

Dates are preserved as strings. The dashboard expects `DD-MM-YYYY` dates for monthly charts, but the parser does not currently validate that format.

### Categorization

`agents/expense_categorizer.py` uses the first matching case-insensitive keyword group:

| Category | Matching terms |
| --- | --- |
| Income | salary, bonus, income |
| Housing | rent, mortgage |
| Groceries | bigbasket, grocery |
| Food | swiggy, zomato, starbucks, restaurant |
| Transport | uber, petrol, fuel, ola, metro |
| Subscriptions | netflix, spotify, subscription |
| Shopping | amazon, flipkart, shopping, mall |
| Entertainment | movie, cinema, game |
| Utilities | electricity, internet, mobile, utility |
| Debt | emi, loan, credit card |
| Investments | mutual fund, sip, investment |
| Medical | medical, hospital, pharmacy |
| Other | No configured keyword matches |

Debit amounts are converted to absolute values for category totals. Credits are excluded from spending totals even if their descriptions match a category.

### Financial Profile

`agents/financial_profile.py` calculates:

```text
income        = sum(Credit amounts)
expenses      = sum(abs(Debit amounts))
savings       = income - expenses
savings_rate  = savings / income * 100       when income is non-zero
expense_ratio = expenses / income * 100      when income is non-zero
```

Values are rounded to two decimal places. If income is zero, both ratios are returned as `0.0`.

### Risk Detection

`agents/risk_detector.py` emits explainable dictionaries:

| Risk | Severity | Trigger |
| --- | --- | --- |
| Low Savings Rate | High | Savings rate is below 20% |
| High Shopping Spend | Medium | Shopping is at least 10% of income |
| Subscription Creep | Low | Subscriptions exceed 1,000 in the observed period |
| No Investment Contributions | Medium | No investment category total exists |

These are threshold signals from the observed dataset. They are not diagnoses, credit decisions, fraud findings, or suitability assessments.

### Goal Planning

`agents/goal_planner.py` calculates:

```text
required_savings = ceil(target_amount / timeline_months)
gap               = max(0, required_savings - current_monthly_savings)
```

The status is `On Track` when the gap is zero and `At Risk` otherwise. Invalid non-positive target amounts or timelines raise `ValueError`.

In the graph, current monthly savings is total observed savings divided by the number of distinct `YYYY-MM` prefixes in transaction dates.

### Knowledge Retrieval

The Markdown files in `data/` are split into word chunks by `chunk_markdown`. Defaults are 900 words per chunk and 120 words of overlap. `retriever_agent.py` creates deterministic 256-dimensional token embeddings by hashing lowercase alphanumeric tokens with SHA-256. ChromaDB stores embeddings and source metadata using cosine distance.

Rebuild the local store with:

```powershell
python build_vectorstore.py
```

The Streamlit app also creates it on demand when `vectordb/` is missing or empty.

### Advisor Output

`agents/advisor_agent.py` always creates structured output containing:

- `financial_score`
- `recommendations`
- `warnings`
- `sources`
- `narrative`

The score is bounded to 0-100:

```text
score = clamp(round(savings_rate - 5 * number_of_risks + 50), 0, 100)
```

When an LLM is configured, the prompt includes the profile, risks, goal plan, category totals, normalized transactions, user question, and retrieved context. It instructs the model to prioritize CSV facts, avoid invented data, and state when information is insufficient.

## Streamlit Application

Run the UI with:

```powershell
python -m streamlit run app\streamlit_app.py
```

The application opens with a premium, dark landing experience for uploading a CSV and defining a goal. After analysis, a single narrative workspace presents the health score, financial DNA, discovered patterns, spending map, cash-flow trajectory, risk center, goal mission control, and AI executive brief. This replaces the earlier tabbed or sidebar-driven dashboard flow so the analysis reads like a financial intelligence report rather than a raw data browser.

The floating **Finance Copilot** lets users ask questions about the uploaded analysis and retrieved guidance. Its answers are grounded in the report and local finance knowledge base.

The chat uses a fixed floating container rather than a centered modal. It has no backdrop, does not block the page, and does not hide page content. On desktop it uses 380px width and 650px height, with responsive height on shorter screens.

The UI uses INR formatting. The sample form defaults to `Buy a car`, `1,000,000 INR`, and 36 months.

## Installation

Use Python 3.10 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell execution policy prevents activation, use the Python executable inside `.venv` directly or activate it using your shell’s normal virtual-environment command.

## Optional LLM Configuration

Create `.env` in the project root beside this README:

```text
OPENAI_API_KEY=your_actual_api_key
OPENAI_MODEL=openai.gpt-3.5-turbo
```

The configured endpoint is:

```text
https://openai.generative.engine.capgemini.com/v1
```

`OPENAI_MODEL` defaults to `openai.gpt-3.5-turbo`. Without `OPENAI_API_KEY`, deterministic recommendations and the deterministic grounded chat fallback remain available.

Never commit `.env`, API keys, or private transaction exports. Add `.env` to `.gitignore` before using real credentials if it is not already ignored.

## Testing

Run the complete suite:

```powershell
python -m unittest discover -s tests -v
```

The tests cover CSV parsing, categorization, metrics, risk rules, goal calculations, temporary Chroma creation and retrieval, full LangGraph execution, advisor scoring, recommendations, sources, and prompt grounding.

The sample dataset contains 133 transactions. Current core expectations are income `634000.0`, expenses `355826.0`, savings `278174.0`, and savings rate approximately `43.88%`.

For a quick syntax check:

```powershell
python -m py_compile app\streamlit_app.py
```

## Reproducible Graph Example

```python
from pathlib import Path

from graphs.finance_graph import finance_graph

root = Path.cwd()
result = finance_graph.invoke(
	{
		"csv_path": str(root / "transactions.csv"),
		"vector_db_path": str(root / "vectordb"),
		"goal_name": "Buy a car",
		"target_amount": 1_000_000,
		"timeline_months": 36,
		"query": "How much emergency fund should I keep?",
	}
)

print(result["profile"])
print(result["risks"])
print(result["goal_plan"])
print(result["report"])
```

For a fresh checkout, run `python build_vectorstore.py` before this example so the `personal_finance_knowledge` collection exists.

## Design Decisions

### Deterministic-first analysis

Core numbers, categories, risks, and goal calculations are ordinary Python functions. The most important outputs are therefore inspectable, testable, and available offline.

### Retrieval as supporting context

The CSV is the primary source for personal facts. Markdown documents supply general education. Retrieved documents include source filenames so the UI can show grounding sources.

### Explicit graph state

The LangGraph `FinanceState` TypedDict makes the workflow contract visible. Nodes communicate through values such as `transactions`, `profile`, `risks`, `goal_plan`, and `retrieved_documents`.

### Local processing

Uploaded files are written to a temporary CSV during analysis and removed in a `finally` block. Chroma persistence is local to the repository unless deployment configuration changes it.

## Current Limitations And Risks

- Categories are keyword-based and may misclassify unfamiliar merchants.
- Date validation is limited; monthly charts expect `DD-MM-YYYY` dates.
- Monthly savings uses distinct date-month prefixes rather than full calendar normalization.
- Risk thresholds are heuristics, not financial, legal, lending, or investment assessments.
- There is no authentication, multi-user storage, access control, or encryption layer.
- Uploaded transactions should be treated as sensitive personal data.
- The LLM path depends on external availability and organizational data-sharing policy.
- `main.py` is empty; supported entrypoints are `build_vectorstore.py` and `app/streamlit_app.py`.
- LangSmith tracing is not currently wired in.

## Extension Opportunities

1. Add configurable category rules and user corrections.
2. Add strict date parsing and clearer malformed-date errors.
3. Add configurable currency and locale formatting.
4. Separate observed-period totals from monthly-normalized metrics.
5. Add privacy controls, authentication, and encrypted persistence for production.
6. Add tests for malformed CSVs, zero income, negative savings, empty retrieval, and unusual dates.
7. Add optional LangSmith tracing behind environment configuration.
8. Add a non-Streamlit API layer for integrations.

## Disclaimer

Ledgerwise is an educational decision-support tool. Its outputs are based on uploaded transaction data, transparent rules, and retrieved educational material. They are not a substitute for advice from a qualified financial professional and should not be treated as regulated financial advice.
