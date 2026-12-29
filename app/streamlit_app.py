"""Multipage-style Streamlit interface for the personal finance advisor."""

import tempfile
import uuid
from datetime import date, timedelta
from html import escape
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from agents.advisor_agent import build_advisor_prompt, create_optional_llm
from agents.retriever_agent import build_vectorstore, retrieve
from graphs.finance_graph import finance_graph
from archive_store import ARCHIVE_PATH, delete_user, load_archive, record_analysis


ROOT = Path(__file__).resolve().parents[1]
VECTOR_DB_PATH = ROOT / "vectordb"


def money(value: float) -> str:
	return f"INR {value:,.0f}"


def health_label(score: int) -> str:
	if score >= 80:
		return "Financially stable"
	if score >= 60:
		return "Building momentum"
	return "Needs attention"


def health_note(score: int, profile: dict) -> str:
	if score >= 80:
		return f"You are retaining {profile['savings_rate']:.1f}% of observed income. Your money is moving with intention."
	if score >= 60:
		return "The fundamentals are working. A few deliberate changes could make your progress compound faster."
	return "There is useful work to do here. Start with the highest-impact signals below and build from there."


def insight_card(title: str, body: str, tone: str = "violet") -> None:
	st.markdown(
		f'<div class="insight-card {tone}"><div class="eyebrow">{escape(title)}</div>'
		f'<div class="insight-copy">{escape(body)}</div></div>',
		unsafe_allow_html=True,
	)


def ensure_vectorstore() -> None:
	if not VECTOR_DB_PATH.exists() or not any(VECTOR_DB_PATH.iterdir()):
		build_vectorstore(ROOT / "data", VECTOR_DB_PATH)


def run_analysis(file_bytes: bytes, goal_name: str, target_amount: float, timeline_months: int) -> dict:
	with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as temporary_file:
		temporary_file.write(file_bytes)
		csv_path = temporary_file.name
	try:
		return finance_graph.invoke(
			{
				"csv_path": csv_path,
				"vector_db_path": str(VECTOR_DB_PATH),
				"goal_name": goal_name,
				"target_amount": target_amount,
				"timeline_months": timeline_months,
				"query": f"How should I plan and save for {goal_name}?",
			}
		)
	finally:
		Path(csv_path).unlink(missing_ok=True)


def months_until(target_date: date) -> int:
	return max(1, (target_date - date.today()).days // 30 + 1)


def make_goal(name: str, target_amount: float, target_date: date, priority: str, notes: str) -> dict:
	return {
		"id": uuid.uuid4().hex,
		"name": name.strip() or "Untitled goal",
		"target_amount": float(target_amount),
		"target_date": target_date.isoformat(),
		"priority": priority,
		"notes": notes.strip(),
		"created_at": date.today().isoformat(),
		"archived": False,
	}


def initialize_goals() -> None:
	if "goals" not in st.session_state:
		st.session_state["goals"] = []
	if "active_goal_id" not in st.session_state:
		st.session_state["active_goal_id"] = None
	if "goal_panel_open" not in st.session_state:
		st.session_state["goal_panel_open"] = False
	if "page" not in st.session_state:
		st.session_state["page"] = "upload"
	if "archive_user" not in st.session_state:
		st.session_state["archive_user"] = None
	if "confirm_delete_user" not in st.session_state:
		st.session_state["confirm_delete_user"] = None


def active_goal() -> dict | None:
	return next((goal for goal in st.session_state["goals"] if goal["id"] == st.session_state["active_goal_id"]), None)


def refresh_analysis(goal: dict) -> None:
	file_bytes = st.session_state.get("analysis_csv")
	if not file_bytes:
		return
	analysis = run_analysis(file_bytes, goal["name"], goal["target_amount"], months_until(date.fromisoformat(goal["target_date"])))
	analysis["goal_name"] = goal["name"]
	st.session_state["analysis"] = analysis
	if st.session_state.get("user_name"):
		record_analysis(st.session_state["user_name"], st.session_state.get("analysis_filename", "transactions.csv"), len(file_bytes), analysis, st.session_state["goals"])


def render_archive() -> None:
	archive = load_archive(ARCHIVE_PATH)
	render_nav("Archive", analysis_ready=bool(st.session_state.get("analysis")))
	st.markdown('<div class="hero-kicker">FINANCIAL JOURNEY</div><h1 class="page-title">Your archive.</h1><p class="page-subtitle">A durable record of the people, goals, and financial signals Ledgerwise has studied.</p>', unsafe_allow_html=True)
	users = archive["users"]
	if not users:
		st.info("No archived users yet. Enter a name and upload a statement to begin.")
		return
	user_keys = list(users)
	selected_key = st.session_state.get("archive_user") if st.session_state.get("archive_user") in users else user_keys[0]
	left, right = st.columns([0.9, 1.6], gap="large")
	with left:
		st.markdown('<div class="panel-section-title">USERS</div>', unsafe_allow_html=True)
		for key in user_keys:
			user = users[key]
			active = " active" if key == selected_key else ""
			st.markdown(f'<div class="archive-user-card{active}"><strong>{escape(user["name"])}</strong><small>{len(user.get("uploads", []))} uploads · {len(user.get("goals", []))} goals</small></div>', unsafe_allow_html=True)
			if st.button("View history", key=f"view_user_{key}"):
				st.session_state["archive_user"] = key
				st.rerun()
			if st.button("Delete", key=f"delete_user_{key}"):
				st.session_state["confirm_delete_user"] = key
				st.rerun()
	with right:
		user = users[selected_key]
		st.markdown(f'<div class="archive-summary"><div class="eyebrow">PROFILE SUMMARY</div><h2>{escape(user["name"])}</h2><p>First upload {escape(user["first_upload"][:10])} · Last active {escape(user["last_activity"][:10])}</p><div class="archive-stats"><span>Uploads<strong>{len(user.get("uploads", []))}</strong></span><span>Analyses<strong>{len(user.get("analyses", []))}</strong></span><span>Goals<strong>{len(user.get("goals", []))}</strong></span><span>Latest score<strong>{user.get("analyses", [{}])[-1].get("financial_score", "-")}</strong></span></div></div>', unsafe_allow_html=True)
		st.markdown('<div class="panel-section-title">ANALYSIS HISTORY</div>', unsafe_allow_html=True)
		for item in reversed(user.get("analyses", [])):
			st.markdown(f'<div class="archive-history-row"><strong>{escape(item.get("goal_name", "Financial review"))}</strong><span>{item.get("financial_score", "-")}/100 · {escape(item.get("analyzed_at", "")[:10])}</span></div>', unsafe_allow_html=True)
		st.markdown('<div class="panel-section-title">GOAL HISTORY</div>', unsafe_allow_html=True)
		for goal in user.get("goals", []):
			status = "Archived" if goal.get("archived") else "Active"
			st.markdown(f'<div class="archive-history-row"><strong>{escape(goal["name"])}</strong><span>{money(goal["target_amount"])} · {status} · created {escape(goal.get("created_at", ""))}</span></div>', unsafe_allow_html=True)
		st.markdown('<div class="panel-section-title">UPLOAD HISTORY</div>', unsafe_allow_html=True)
		for upload in reversed(user.get("uploads", [])):
			st.markdown(f'<div class="archive-history-row"><strong>{escape(upload["filename"])}</strong><span>{upload["size"]:,} bytes · {escape(upload["uploaded_at"][:10])}</span></div>', unsafe_allow_html=True)
	if st.session_state.get("confirm_delete_user") in users:
		key = st.session_state["confirm_delete_user"]
		st.warning(f'Are you sure you want to permanently delete {users[key]["name"]} archived history?')
		confirm_left, confirm_right = st.columns(2)
		with confirm_left:
			if st.button("Cancel", key="cancel_delete_user"):
				st.session_state["confirm_delete_user"] = None
				st.rerun()
		with confirm_right:
			if st.button("Delete permanently", key="confirm_delete_user_button", type="primary"):
				delete_user(key, ARCHIVE_PATH)
				st.session_state["confirm_delete_user"] = None
				st.session_state["archive_user"] = None
				st.rerun()


def goal_metrics(goal: dict, result: dict | None) -> dict:
	plan = result["report"]["goal_plan"] if result else {}
	current = float(plan.get("current_savings", 0))
	required = max(1, float(plan.get("required_savings", 1)))
	progress = min(100, round(current / required * 100))
	score = int(result["report"]["financial_score"]) if result else 0
	estimated = date.fromisoformat(goal["target_date"])
	if current > 0:
		estimated = min(estimated, date.today() + timedelta(days=max(1, round(goal["target_amount"] / current * 30))))
	return {"progress": progress, "health": score, "probability": min(99, max(5, round(score * 0.75 + progress * 0.25))), "estimated": estimated}


def render_goal_manager(result: dict | None) -> None:
	initialize_goals()
	with st.container(key="goalmanager-launcher"):
		if st.button("◎  Goal Manager", key="goal_manager_toggle", help="Manage financial goals"):
			st.session_state["goal_panel_open"] = not st.session_state["goal_panel_open"]
			st.rerun()
	if not st.session_state["goal_panel_open"]:
		return

	with st.container(key="goalmanager-panel"):
		panel_left, panel_right = st.columns([5, 1])
		with panel_left:
			st.markdown('<div class="panel-kicker">GOAL CONTROL CENTER</div><h3>Manage your goals</h3>', unsafe_allow_html=True)
		with panel_right:
			if st.button("×", key="goal_manager_close", help="Close goal manager"):
				st.session_state["goal_panel_open"] = False
				st.rerun()
		selected = active_goal()
		if selected:
			metrics = goal_metrics(selected, result)
			st.markdown(f'<div class="goal-preview"><span class="eyebrow">ACTIVE GOAL</span><strong>{escape(selected["name"])}</strong><div class="goal-preview-grid"><span>Target<strong>{money(selected["target_amount"])}</strong></span><span>Progress<strong>{metrics["progress"]}%</strong></span><span>Health<strong>{metrics["health"]}/100</strong></span><span>Success<strong>{metrics["probability"]}%</strong></span></div><small>Estimated completion: {metrics["estimated"].strftime("%d %b %Y")}</small></div>', unsafe_allow_html=True)
		else:
			st.info("Create a goal to make it your active financial target.")
		st.markdown('<div class="panel-section-title">GOAL HISTORY</div>', unsafe_allow_html=True)
		for goal in st.session_state["goals"]:
			metrics = goal_metrics(goal, result)
			active_class = " active" if goal["id"] == st.session_state["active_goal_id"] else ""
			st.markdown(f'<div class="goal-history-card{active_class}"><div><strong>{escape(goal["name"])}</strong><small>{money(goal["target_amount"])} · {escape(goal["priority"])} priority</small></div><span>{metrics["progress"]}%<small> progress</small></span></div>', unsafe_allow_html=True)
			card_left, card_middle, card_right = st.columns([2, 2, 2])
			with card_left:
				if st.button("Select", key=f"select_{goal['id']}", disabled=goal["archived"]):
					st.session_state["active_goal_id"] = goal["id"]
					refresh_analysis(goal)
					st.rerun()
			with card_middle:
				if st.button("Archive" if not goal["archived"] else "Restore", key=f"archive_{goal['id']}"):
					goal["archived"] = not goal["archived"]
					if goal["archived"] and goal["id"] == st.session_state["active_goal_id"]:
						st.session_state["active_goal_id"] = None
					st.rerun()
			with card_right:
				if st.button("Delete", key=f"delete_{goal['id']}"):
					st.session_state["goals"] = [item for item in st.session_state["goals"] if item["id"] != goal["id"]]
					if goal["id"] == st.session_state["active_goal_id"]:
						remaining = next((item for item in st.session_state["goals"] if not item["archived"]), None)
						st.session_state["active_goal_id"] = remaining["id"] if remaining else None
						if remaining:
							refresh_analysis(remaining)
					st.rerun()
		with st.expander("Edit active goal", expanded=False):
			if selected:
				with st.form(f"edit_goal_{selected['id']}"):
					name = st.text_input("Goal name", value=selected["name"])
					amount = st.number_input("Target amount (INR)", min_value=1.0, value=selected["target_amount"], step=10000.0)
					target = st.date_input("Target date", value=date.fromisoformat(selected["target_date"]))
					priority = st.selectbox("Priority", ["High", "Medium", "Low"], index=["High", "Medium", "Low"].index(selected["priority"]))
					notes = st.text_area("Description / notes", value=selected["notes"])
					if st.form_submit_button("Save changes", type="primary", width="stretch"):
						selected.update(name=name.strip() or selected["name"], target_amount=amount, target_date=target.isoformat(), priority=priority, notes=notes.strip())
						refresh_analysis(selected)
						st.rerun()
		with st.expander("Create a new goal", expanded=False):
			with st.form("create_goal"):
				name = st.text_input("New goal name", placeholder="Emergency fund")
				amount = st.number_input("New target amount (INR)", min_value=1.0, value=500000.0, step=10000.0)
				target = st.date_input("New target date", value=date.today() + timedelta(days=365))
				priority = st.selectbox("New priority", ["High", "Medium", "Low"], index=1)
				notes = st.text_area("New description / notes")
				if st.form_submit_button("Add goal", type="primary", width="stretch"):
					goal = make_goal(name, amount, target, priority, notes)
					st.session_state["goals"].append(goal)
					st.session_state["active_goal_id"] = goal["id"]
					refresh_analysis(goal)
					st.rerun()


def metric_card(label: str, value: str, detail: str = "") -> None:
	st.markdown(
		f'<div class="metric-card"><div class="metric-label">{label}</div>'
		f'<div class="metric-value">{value}</div><div class="metric-detail">{detail}</div></div>',
		unsafe_allow_html=True,
	)


def render_nav(active: str, analysis_ready: bool = False) -> None:
	items = ["Dashboard", "Financial Health", "Insights", "Goals", "Archive"]
	anchors = {
		"Dashboard": "content",
		"Financial Health": "financial-health" if analysis_ready else "upload",
		"Insights": "insights" if analysis_ready else "upload",
		"Goals": "goals" if analysis_ready else "upload",
		"Archive": "archive",
	}
	links = "".join(
		f'<a class="nav-link {"active" if item == active else ""}" href="?page={"archive" if item == "Archive" else ("dashboard" if item == "Dashboard" else anchors[item])}#{anchors[item]}">{item}</a>'
		for item in items
	)
	st.markdown(
		f'<div class="top-nav" id="page-top"><a class="brand" href="?page=upload#upload"><span class="brand-mark">L</span>'
		f'<span>Ledgerwise</span></a><div class="nav-links">{links}</div><div class="nav-status"><span></span> Local-first</div></div>',
		unsafe_allow_html=True,
	)
	st.markdown('<a class="scroll-top" href="#page-top" aria-label="Back to top" title="Back to top">&#8593;</a>', unsafe_allow_html=True)


def render_kpis(result: dict) -> None:
	profile = result["report"]["profile"]
	goal = result["report"]["goal_plan"]
	kpis = [
		("◈", "Financial health", f'{result["report"]["financial_score"]}/100', "AI score"),
		("↗", "Savings rate", f'{profile["savings_rate"]:.1f}%', "of observed income"),
		("◎", "Goal progress", f'{min(100, round(goal["current_savings"] / max(1, goal["required_savings"]) * 100))}%', "monthly momentum"),
		("⌁", "Cash flow", money(profile["savings"]), "observed savings"),
	]
	columns = st.columns(4, gap="medium")
	for column, (icon, label, value, detail) in zip(columns, kpis):
		with column:
			st.markdown(
				f'<div class="metric-card"><div class="metric-top"><span class="metric-icon">{icon}</span>'
				f'<span class="metric-trend">LIVE</span></div><div class="metric-label">{label}</div>'
				f'<div class="metric-value">{value}</div><div class="metric-detail">{detail}</div></div>',
				unsafe_allow_html=True,
			)


def render_chat(result: dict | None) -> None:
	if "chat_messages" not in st.session_state:
		st.session_state["chat_messages"] = []
	if "chat_open" not in st.session_state:
		st.session_state["chat_open"] = False

	with st.container(key="chatlauncher"):
		if st.button("💬  AI Copilot", help="Open finance assistant", key="chat_toggle"):
			st.session_state["chat_open"] = not st.session_state["chat_open"]
			st.rerun()

	if not st.session_state["chat_open"]:
		return

	with st.container(key="chatpanel"):
		left, right = st.columns([5, 1])
		with left:
			st.markdown("#### Finance assistant")
		with right:
			if st.button("×", help="Close finance assistant", key="chat_close"):
				st.session_state["chat_open"] = False
				st.rerun()
		st.caption("Answers are grounded in your report and the finance knowledge base.")
		for message in st.session_state["chat_messages"]:
			with st.chat_message(message["role"]):
				st.write(message["content"])
		if result is None:
			st.info("Analyze a CSV first to ask questions about your finances.")
			return
		question = st.text_input("Ask a question", key="chat_question", label_visibility="collapsed")
		if not st.button("Send", key="chat_send", type="primary", width="stretch") or not question:
			return
		ensure_vectorstore()
		documents = retrieve(question, VECTOR_DB_PATH, top_k=3)
		llm = create_optional_llm()
		if llm is not None:
			response = llm.invoke(
				build_advisor_prompt(
					result["profile"],
					result["risks"],
					result["goal_plan"],
					documents,
					category_totals=result["category_totals"],
					transactions=result["transactions"],
					question=question,
				)
			)
			answer = response.content if hasattr(response, "content") else str(response)
		else:
			answer = (
				f"From your uploaded CSV, total income is {money(result['profile']['income'])}, "
				f"total expenses are {money(result['profile']['expenses'])}, and savings are "
				f"{money(result['profile']['savings'])}.\n\n"
				"Your category totals are: "
				+ ", ".join(
					f"{category}: {money(amount)}"
					for category, amount in result["category_totals"].items()
				)
				+ "\n\nRelevant guidance from "
				+ ", ".join(document["source"] for document in documents)
				+ ":\n\n"
				+ "\n\n".join(document["text"] for document in documents[:2])
			)
		st.session_state["chat_messages"].extend(
			[
				{"role": "user", "content": question},
				{
					"role": "assistant",
					"content": answer + "\n\nSources: " + ", ".join(d["source"] for d in documents),
				},
			]
		)
		st.rerun()


def render_upload_page() -> None:
	render_nav("Dashboard", analysis_ready=False)
	st.markdown('<div id="content" class="hero-grid">', unsafe_allow_html=True)
	left, right = st.columns([1.05, 0.95], gap="large")
	with left:
		st.markdown('<div class="hero-kicker">PRIVATE FINANCIAL INTELLIGENCE</div>', unsafe_allow_html=True)
		st.markdown('<h1 class="hero-title">Ledgerwise</h1>', unsafe_allow_html=True)
		st.markdown('<p class="hero-subtitle">Transform transactions into <span>financial intelligence.</span></p>', unsafe_allow_html=True)
		st.markdown('<p class="hero-copy">A calm, intelligent read on where your money is going, what it is building, and what deserves your attention next.</p>', unsafe_allow_html=True)
		st.markdown('<div class="hero-actions"><a class="primary-action" href="#upload">Start your read <span>↗</span></a><span class="secondary-action">Private by design</span></div>', unsafe_allow_html=True)
	with right:
		st.markdown('<div class="preview-stack"><div class="preview-label">YOUR MONEY, MADE LEGIBLE <span>● READY WHEN YOU ARE</span></div>'
			'<div class="preview-card preview-empty"><span class="preview-empty-icon">✦</span><span class="preview-card-label">YOUR INTELLIGENCE WORKSPACE</span>'
			'<h3>Upload a statement to begin</h3><p>Your financial health, goals, and AI insights will appear here after Ledgerwise analyzes your transactions.</p>'
			'<div class="preview-steps"><span><b>01</b> Upload CSV</span><span><b>02</b> Analyze</span><span><b>03</b> Understand</span></div></div></div>', unsafe_allow_html=True)
	st.markdown('</div><div id="upload" class="upload-panel"><div class="panel-kicker">BEGIN YOUR READ</div><h2>Upload financial statements</h2><p>Drop in a transaction export and Ledgerwise will map the patterns behind your money.</p></div>', unsafe_allow_html=True)
	with st.form("analysis_form"):
		user_name = st.text_input("Name", value=st.session_state.get("user_name", ""), placeholder="Your name")
		uploaded_file = st.file_uploader("Transaction CSV", type=["csv"], label_visibility="collapsed")
		goal_name = st.text_input("Goal name", value="Buy a car", placeholder="What are you building toward?")
		left, right = st.columns(2)
		with left:
			target_amount = st.number_input("Target amount (INR)", min_value=1.0, value=1_000_000.0, step=10_000.0, format="%.0f")
		with right:
			timeline_months = st.number_input("Timeline (months)", min_value=1, value=36, step=1)
		submitted = st.form_submit_button("Analyze my finances  →", type="primary", width="stretch")
	if submitted:
		if not user_name.strip():
			st.error("Enter your name before analyzing.")
		elif uploaded_file is None:
			st.error("Upload a CSV before analyzing.")
		else:
			with st.spinner("Analyzing your transactions..."):
				ensure_vectorstore()
				file_bytes = uploaded_file.getvalue()
				st.session_state["user_name"] = user_name.strip()
				st.session_state["analysis_filename"] = uploaded_file.name
				goal = make_goal(goal_name, target_amount, date.today() + timedelta(days=timeline_months * 30), "High", "")
				st.session_state["analysis_csv"] = file_bytes
				st.session_state["goals"] = [goal]
				st.session_state["active_goal_id"] = goal["id"]
				analysis = run_analysis(file_bytes, goal["name"], target_amount, timeline_months)
				analysis["goal_name"] = goal["name"]
				record_analysis(st.session_state["user_name"], uploaded_file.name, len(file_bytes), analysis, st.session_state["goals"])
				st.session_state["analysis"] = analysis
				st.session_state["page"] = "Dashboard"
				st.rerun()
	st.markdown('<div class="privacy-note"><span>●</span> Local-first by design. Your transaction file stays on this machine.</div>', unsafe_allow_html=True)


def render_dashboard(result: dict) -> None:
	report = result["report"]
	profile = report["profile"]
	score = int(report["financial_score"])
	render_nav("Financial Health", analysis_ready=True)
	active = active_goal()
	if active:
		st.markdown(f'<div class="active-goal-indicator"><span>ACTIVE GOAL</span><strong>◎ {escape(active["name"])}</strong></div>', unsafe_allow_html=True)
	st.markdown('<div class="hero-kicker">ANALYSIS COMPLETE · YOUR FINANCES HAVE BEEN DECODED</div>', unsafe_allow_html=True)
	st.markdown(f'<h1 class="page-title">Your financial <span>signal.</span></h1><p class="page-subtitle">A clearer read on {escape(result.get("goal_name", "your next goal"))}, built from your actual transaction patterns.</p>', unsafe_allow_html=True)
	render_kpis(result)
	left, right = st.columns([1.15, 0.85], gap="large")
	with left:
		st.markdown(
				f'<div class="score-card" id="financial-health"><div class="score-ring" style="--score:{score * 3.6}deg"><div><strong>{score}</strong><small>/ 100</small></div></div>'
			f'<div class="score-copy"><div class="eyebrow">FINANCIAL HEALTH</div><h2>{health_label(score)}</h2><p>{health_note(score, profile)}</p></div></div>',
			unsafe_allow_html=True,
		)
	with right:
		st.markdown('<div class="signal-card"><div class="eyebrow">THE SNAPSHOT</div><div class="signal-row"><span>Money in</span><strong>{}</strong></div><div class="signal-row"><span>Money out</span><strong>{}</strong></div><div class="signal-row"><span>Kept to grow</span><strong class="green">{:.1f}%</strong></div></div>'.format(money(profile["income"]), money(profile["expenses"]), profile["savings_rate"]), unsafe_allow_html=True)
	st.markdown('<div class="section-heading" id="snapshot"><div><div class="eyebrow">YOUR FINANCIAL DNA</div><h2>The Wealth Builder</h2></div><span class="confidence">AI READ · HIGH CONFIDENCE</span></div>', unsafe_allow_html=True)
	dna_left, dna_right = st.columns([1, 1], gap="large")
	with dna_left:
		st.markdown('<div class="dna-card"><div class="dna-orbit">◒</div><div><h3>Strategic Saver</h3><p>You create room before you create noise. Your strongest pattern is a consistent gap between income and lifestyle.</p></div></div>', unsafe_allow_html=True)
	with dna_right:
		st.markdown('<div class="trait-list"><div><span>01</span>Intentional cash flow</div><div><span>02</span>Goal-oriented momentum</div><div><span>03</span>Room to optimize recurring spend</div></div>', unsafe_allow_html=True)
	st.markdown('<div class="section-heading" id="insights"><div><div class="eyebrow">WHAT WE DISCOVERED</div><h2>Patterns worth noticing</h2></div></div>', unsafe_allow_html=True)
	findings = [("01 / CASH FLOW", f"You keep {profile['savings_rate']:.1f}% of income after observed expenses.", "green"), ("02 / GOAL VELOCITY", f"Your current monthly savings are {money(report['goal_plan']['current_savings'])} against a {money(report['goal_plan']['required_savings'])} target.", "violet")]
	if report["risks"]:
		findings.append(("03 / SIGNAL", report["risks"][0]["explanation"], "amber"))
	else:
		findings.append(("03 / SIGNAL", "No threshold-based risk signals surfaced in this dataset.", "green"))
	for title, body, tone in findings:
		insight_card(title, body, tone)
	left, right = st.columns(2, gap="large")
	with left:
		st.markdown('<div class="section-heading compact"><div><div class="eyebrow">SPENDING MAP</div><h2>Where it moves</h2></div></div>', unsafe_allow_html=True)
		category_frame = pd.DataFrame(list(report["category_totals"].items()), columns=["Category", "Amount"])
		figure = px.pie(category_frame, names="Category", values="Amount", hole=0.72, color_discrete_sequence=["#8b7bff", "#40d991", "#ffb547", "#ff7b8a", "#5cc8ff", "#c0a7ff"])
		figure.update_layout(margin=dict(t=10, b=10, l=10, r=10), legend_title_text="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#9ba7bd", height=310)
		st.plotly_chart(figure, width="stretch")
	with right:
		st.markdown('<div class="section-heading compact"><div><div class="eyebrow">CASH FLOW</div><h2>The trajectory</h2></div></div>', unsafe_allow_html=True)
		transactions = pd.DataFrame(result["transactions"])
		transactions["month"] = pd.to_datetime(transactions["date"], format='%d-%m-%Y').dt.to_period("M").astype(str)
		transactions["income"] = transactions.apply(lambda row: row["amount"] if row["type"] == "Credit" else 0, axis=1)
		transactions["expense"] = transactions.apply(lambda row: abs(row["amount"]) if row["type"] == "Debit" else 0, axis=1)
		monthly = transactions.groupby("month")[["income", "expense"]].sum().reset_index().melt("month", var_name="Flow", value_name="Amount")
		figure = px.area(monthly, x="month", y="Amount", color="Flow", markers=True, color_discrete_map={"income": "#40d991", "expense": "#8b7bff"})
		figure.update_layout(margin=dict(t=10, b=10, l=10, r=10), legend_title_text="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#9ba7bd", height=310)
		st.plotly_chart(figure, width="stretch")


def render_risks(result: dict) -> None:
	risk_list = result["report"]["risks"]
	st.markdown('<div class="section-heading"><div><div class="eyebrow">RISK CENTER</div><h2>Signals to keep in view</h2></div><span class="confidence">THRESHOLD-BASED · EXPLAINABLE</span></div>', unsafe_allow_html=True)
	if not risk_list:
		insight_card("CLEAR SIGNAL", "No threshold-based risks surfaced in this dataset.", "green")
		return
	for risk in risk_list:
		st.markdown(
			f'<div class="risk-card"><div class="risk-top"><span class="risk-icon">!</span><span class="severity">{escape(risk["severity"])}</span></div>'
			f'<h3>{escape(risk["risk"])}</h3><p>{escape(risk["explanation"])}</p><div class="risk-action">Review this signal in your next money session →</div></div>',
			unsafe_allow_html=True,
		)


def render_goals(result: dict) -> None:
	goal = result["report"]["goal_plan"]
	st.markdown(f'<div class="section-heading" id="goals"><div><div class="eyebrow">GOAL CENTER · {escape(result.get("goal_name", "YOUR GOAL").upper())}</div><h2>Mission control</h2></div><span class="status-pill {"on-track" if goal["status"] == "On Track" else "at-risk"}">{escape(goal["status"])}</span></div>', unsafe_allow_html=True)
	progress = min(100, round(goal["current_savings"] / max(1, goal["required_savings"]) * 100))
	st.markdown(f'<div class="goal-card"><div class="goal-head"><div><span class="muted-label">MONTHLY MOMENTUM</span><strong>{progress}%</strong><p>{money(goal["current_savings"])} current capacity · {money(goal["required_savings"])} required</p></div><div class="goal-target"><span>TARGET</span><strong>{money(goal["target_amount"])}</strong></div></div><div class="progress-track"><div style="width:{progress}%"></div></div><div class="goal-foot"><span>Gap: {money(goal["gap"])}</span><span>Timeline: {goal["timeline_months"]} months</span></div></div>', unsafe_allow_html=True)


def render_brief(result: dict) -> None:
	report = result["report"]
	st.markdown('<div class="section-heading" id="ai-brief"><div><div class="eyebrow">AI EXECUTIVE BRIEF</div><h2>The read, in plain English</h2></div></div>', unsafe_allow_html=True)
	brief = report.get("narrative") or "Your transaction history shows a measurable savings engine. Keep the current momentum, then direct the next improvement toward recurring spend and your selected goal."
	st.markdown(f'<div class="brief-card"><div class="brief-mark">L.</div><div><p class="brief-lead">{escape(brief)}</p><div class="brief-grid"><div><span>CURRENT POSITION</span><p>{health_label(int(report["financial_score"]))} at {report["financial_score"]}/100.</p></div><div><span>IMMEDIATE ACTION</span><p>{escape(report["recommendations"][0] if report["recommendations"] else "Keep reviewing your monthly cash flow.")}</p></div></div></div></div>', unsafe_allow_html=True)
	st.caption("Educational decision support based on your uploaded transactions and retrieved financial guidance, not regulated financial advice.")


def render_verdict(result: dict) -> None:
	return None


st.set_page_config(page_title="Ledgerwise", page_icon="L", layout="wide")
st.markdown(
	"""
	<style>
	@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
	:root { --ink:#F8FAFC; --muted:#B8C1D9; --panel:#0B1226; --line:rgba(255,255,255,.08); --violet:#7C5CFF; --cyan:#00D4FF; --green:#22C55E; --amber:#F59E0B; }
	.stApp { background:radial-gradient(circle at 88% -10%, #1d1950 0, #0a1023 32%, #050816 75%); color:var(--ink); font-family:'DM Sans', sans-serif; }
	[data-testid="stHeader"] { background:transparent; } [data-testid="stToolbar"] { visibility:hidden; }
	.block-container { max-width:1400px; padding:20px 4vw 64px; } h1,h2,h3 { font-family:'Space Grotesk', sans-serif; color:var(--ink); letter-spacing:0; } h2 { font-size:1.45rem; margin:5px 0 18px; }
	html { scroll-behavior:smooth; scroll-padding-top:100px; }
	#financial-health, #goals, #insights, #ai-brief { scroll-margin-top:100px; }
	.top-nav { position:sticky; top:12px; z-index:10; display:flex; align-items:center; justify-content:space-between; gap:24px; min-height:68px; padding:10px 16px 10px 20px; margin:0 0 42px; background:rgba(11,18,38,.92); border:1px solid var(--line); border-radius:18px; backdrop-filter:blur(18px); box-shadow:0 16px 40px rgba(0,0,0,.22); }
	.scroll-top { position:fixed; left:24px; bottom:24px; z-index:10000; display:grid; place-items:center; width:48px; height:48px; color:#fff!important; background:var(--violet); border:1px solid rgba(255,255,255,.18); border-radius:50%; box-shadow:0 8px 26px rgba(124,92,255,.4); font-size:1.45rem; font-weight:700; line-height:1; text-decoration:none!important; opacity:1; pointer-events:auto; transform:none; transition:opacity .2s,transform .2s; }
	.brand { display:flex; align-items:center; gap:10px; color:var(--ink)!important; text-decoration:none!important; font:600 1.1rem 'Space Grotesk',sans-serif; letter-spacing:-.02em; } .brand-mark { display:grid; place-items:center; width:30px; height:30px; color:white; background:linear-gradient(135deg,var(--violet),var(--cyan)); border-radius:9px; font-weight:700; }
	.nav-links { display:flex; align-items:center; gap:5px; } .nav-link { color:var(--muted)!important; padding:10px 13px; border-radius:10px; text-decoration:none!important; font-size:.84rem; transition:background .2s,color .2s; } .nav-link:hover,.nav-link.active { color:var(--ink)!important; background:rgba(124,92,255,.16); } .nav-status { color:var(--muted); font-size:.75rem; white-space:nowrap; } .nav-status span { display:inline-block; width:7px; height:7px; margin-right:5px; background:var(--green); border-radius:50%; box-shadow:0 0 12px var(--green); }
	.hero-kicker,.eyebrow,.panel-kicker,.muted-label { color:var(--violet); font-size:.68rem; font-weight:700; letter-spacing:.15em; }
	.hero-grid { margin-bottom:40px; } .hero-title { font-size:clamp(3.8rem,7vw,6.2rem); line-height:.95; margin:18px 0 18px; background:linear-gradient(110deg,#fff 15%,#b8adff 75%); -webkit-background-clip:text; color:transparent; } .hero-subtitle,.page-title { font:500 clamp(2rem,4vw,4.2rem)/1.04 'Space Grotesk',sans-serif; margin:0; } .hero-subtitle span,.page-title span { color:var(--violet); } .hero-copy,.page-subtitle { max-width:560px; color:var(--muted); font-size:1rem; line-height:1.7; margin:22px 0 26px; }
	.hero-actions { display:flex; align-items:center; gap:18px; margin-top:26px; } .primary-action { display:inline-flex; gap:16px; align-items:center; color:#fff!important; text-decoration:none!important; padding:13px 18px; background:var(--violet); border-radius:10px; font-weight:700; box-shadow:0 10px 28px rgba(124,92,255,.3); } .primary-action span { color:#dcd5ff; } .secondary-action { color:var(--muted); font-size:.84rem; }
	.preview-stack { padding:6px 0 0 16px; } .preview-label { display:flex; justify-content:space-between; color:var(--muted); font-size:.68rem; font-weight:700; letter-spacing:.12em; margin-bottom:12px; } .preview-label span { color:var(--green); font-size:.58rem; } .preview-card { background:rgba(11,18,38,.84); border:1px solid var(--line); border-radius:20px; box-shadow:0 20px 50px rgba(0,0,0,.2); backdrop-filter:blur(18px); } .preview-score { padding:20px 22px; } .preview-score > div:first-child { display:flex; align-items:center; gap:10px; } .preview-icon { color:var(--cyan); font-size:1.15rem; } .preview-card-label { color:var(--muted); font-size:.65rem; font-weight:700; letter-spacing:.11em; } .preview-score strong { display:block; margin:13px 0 8px; font:600 3.4rem 'Space Grotesk'; } .preview-score small { color:var(--muted); font-size:1rem; } .preview-bar { height:7px; background:#1b2642; border-radius:8px; overflow:hidden; } .preview-bar i { display:block; width:82%; height:100%; background:linear-gradient(90deg,var(--violet),var(--cyan)); border-radius:8px; } .preview-positive { color:var(--green); font-size:.72rem; display:block; margin-top:10px; } .preview-row { display:grid; grid-template-columns:1fr 1.2fr; gap:12px; margin-top:12px; } .preview-goal,.preview-insight { padding:18px; min-height:140px; } .preview-goal strong { display:block; margin-top:20px; font:600 2.25rem 'Space Grotesk'; } .preview-insight .preview-icon { display:block; margin-bottom:16px; color:var(--violet); } .preview-insight p { color:var(--ink); line-height:1.45; font-size:.9rem; margin:16px 0 0; }
	.preview-empty { min-height:320px; padding:28px; display:flex; flex-direction:column; justify-content:center; } .preview-empty-icon { display:grid; place-items:center; width:42px; height:42px; margin-bottom:24px; color:var(--violet); background:rgba(124,92,255,.14); border-radius:13px; font-size:1.25rem; } .preview-empty h3 { margin:14px 0 8px; font-size:1.5rem; } .preview-empty p { max-width:390px; color:var(--muted); line-height:1.6; margin:0; } .preview-steps { display:flex; gap:12px; margin-top:28px; padding-top:18px; border-top:1px solid var(--line); color:var(--muted); font-size:.7rem; } .preview-steps span { display:flex; flex-direction:column; gap:7px; } .preview-steps b { color:var(--cyan); font-family:'Space Grotesk'; }
	.upload-panel,.score-card,.signal-card,.dna-card,.trait-list,.insight-card,.risk-card,.goal-card,.brief-card,.metric-card { background:rgba(11,18,38,.85); border:1px solid var(--line); border-radius:20px; box-shadow:0 18px 50px rgba(0,0,0,.18); backdrop-filter:blur(14px); } .upload-panel { padding:24px 28px 8px; border-bottom:0; border-radius:20px 20px 0 0; margin-top:0; } .upload-panel h2 { margin-bottom:4px; } .upload-panel p { color:var(--muted); margin-top:0; }
	[data-testid="stForm"] { background:rgba(11,18,38,.85); border:1px solid var(--line); border-top:0; border-radius:0 0 20px 20px; padding:0 28px 24px; } label,.stCaption,[data-testid="stFileUploaderDropzone"] small { color:var(--muted)!important; } input, textarea { background:#070d1e!important; color:var(--ink)!important; border-color:var(--line)!important; border-radius:10px!important; } input::placeholder, textarea::placeholder { color:#71809b!important; opacity:1!important; } [data-testid="stFileUploaderDropzone"] { background:rgba(7,13,30,.7)!important; border:1px dashed rgba(124,92,255,.75)!important; border-radius:14px!important; min-height:104px!important; box-shadow:inset 0 0 35px rgba(124,92,255,.08); } [data-testid="stFileUploaderDropzone"] button { background:var(--violet)!important; color:#fff!important; border:0!important; border-radius:8px!important; } [data-testid="stFileUploaderDropzone"] button span, [data-testid="stFileUploaderDropzone"] button div { color:#fff!important; } [data-testid="stFileUploaderDropzone"] section, [data-testid="stFileUploaderDropzone"] section * { color:var(--muted)!important; } .stButton button,[data-testid="stFormSubmitButton"] button { background:var(--violet); color:#fff; border:0; border-radius:10px; font-weight:700; min-height:45px; } .privacy-note { color:var(--muted); font-size:.78rem; margin-top:16px; } .privacy-note span,.green { color:var(--green); }
	.metric-card { padding:18px 20px; min-height:122px; } .metric-top { display:flex; align-items:center; justify-content:space-between; margin-bottom:13px; } .metric-icon { color:var(--cyan); font-size:1.15rem; } .metric-trend { color:var(--green); font-size:.58rem; letter-spacing:.1em; } .metric-label { color:var(--muted); font-size:.78rem; } .metric-value { color:var(--ink); font:600 1.65rem 'Space Grotesk'; margin:6px 0 4px; } .metric-detail { color:#8490ab; font-size:.7rem; }
	.page-title { font-size:clamp(2.8rem,6vw,5.5rem); margin-top:15px; } .page-subtitle { margin-top:14px; margin-bottom:28px; } .score-card { display:flex; align-items:center; gap:32px; padding:28px; min-height:220px; } .score-ring { --score:290deg; display:grid; place-items:center; width:160px; height:160px; flex:0 0 160px; border-radius:50%; background:conic-gradient(var(--violet) var(--score),#1b2642 0); position:relative; } .score-ring:before { content:''; position:absolute; inset:11px; background:#0b1226; border-radius:50%; } .score-ring div { position:relative; text-align:center; } .score-ring strong { font:600 3.8rem 'Space Grotesk'; display:block; } .score-ring small { color:var(--muted); } .score-copy h2 { margin:7px 0; font-size:1.8rem; } .score-copy p { color:var(--muted); line-height:1.6; }
	.signal-card { padding:22px 26px; } .signal-row { display:flex; justify-content:space-between; padding:16px 0; border-bottom:1px solid var(--line); color:var(--muted); } .signal-row:last-child { border-bottom:0; } .signal-row strong { color:var(--ink); } .section-heading { display:flex; justify-content:space-between; align-items:end; margin:48px 0 18px; } .section-heading.compact { margin-top:18px; } .confidence { color:var(--muted); font-size:.68rem; letter-spacing:.12em; } .dna-card { padding:24px; display:flex; gap:24px; align-items:center; min-height:150px; } .dna-orbit { color:var(--violet); font-size:5rem; } .dna-card h3 { margin:0 0 8px; font-size:1.5rem; } .dna-card p,.trait-list { color:var(--muted); line-height:1.6; } .trait-list { padding:0 18px; } .trait-list div { border-bottom:1px solid var(--line); padding:15px 0; } .trait-list span { color:var(--violet); margin-right:18px; font-family:'Space Grotesk'; }
	.insight-card { padding:21px 24px; margin:10px 0; border-left:3px solid var(--violet); } .insight-card.green { border-left-color:var(--green); } .insight-card.amber { border-left-color:var(--amber); } .insight-copy { color:var(--ink); margin-top:8px; font-size:1.02rem; }
	.risk-card { padding:24px; margin:12px 0; border-left:3px solid var(--amber); } .risk-top { display:flex; justify-content:space-between; align-items:center; } .risk-icon { display:grid; place-items:center; width:27px; height:27px; border-radius:50%; background:#ffb54722; color:var(--amber); font-weight:700; } .severity { color:var(--amber); font-size:.7rem; letter-spacing:.1em; } .risk-card h3 { margin:17px 0 8px; } .risk-card p { color:var(--muted); } .risk-action { color:var(--ink); font-size:.8rem; margin-top:20px; } .status-pill { padding:7px 11px; border-radius:20px; font-size:.7rem; } .on-track { color:var(--green); background:#40d99118; } .at-risk { color:var(--amber); background:#ffb54718; }
	.goal-card { padding:30px; } .goal-head { display:flex; justify-content:space-between; } .goal-head strong { display:block; font:600 3.2rem 'Space Grotesk'; margin-top:7px; } .goal-head p,.goal-target span,.goal-foot { color:var(--muted); } .goal-target { text-align:right; } .goal-target strong { font-size:1.15rem; margin-top:10px; } .progress-track { background:#28324c; height:9px; border-radius:8px; margin:28px 0 14px; overflow:hidden; } .progress-track div { height:100%; background:linear-gradient(90deg,var(--violet),var(--green)); border-radius:8px; } .goal-foot { display:flex; justify-content:space-between; font-size:.78rem; }
	.brief-card { display:flex; gap:25px; padding:30px; border-top:2px solid var(--violet); } .brief-mark { color:var(--violet); font:600 2rem 'Space Grotesk'; } .brief-lead { font:1.25rem/1.55 'Space Grotesk'; margin:0 0 28px; } .brief-grid { display:grid; grid-template-columns:1fr 1fr; gap:25px; } .brief-grid span { color:var(--violet); font-size:.65rem; letter-spacing:.12em; } .brief-grid p { color:var(--muted); line-height:1.5; }
	.active-goal-indicator { display:inline-flex; align-items:center; gap:12px; margin:0 0 18px; padding:8px 13px; background:rgba(124,92,255,.12); border:1px solid rgba(124,92,255,.3); border-radius:10px; color:var(--muted); font-size:.68rem; letter-spacing:.08em; } .active-goal-indicator strong { color:var(--ink); font:600 .82rem 'Space Grotesk'; letter-spacing:0; }
	.archive-user-card,.archive-summary,.archive-history-row { background:rgba(11,18,38,.85); border:1px solid var(--line); border-radius:14px; box-shadow:0 12px 35px rgba(0,0,0,.14); } .archive-user-card { padding:14px 16px; margin:8px 0 4px; } .archive-user-card.active { border-color:var(--violet); background:rgba(124,92,255,.13); } .archive-user-card strong { display:block; color:var(--ink); font:600 .9rem 'Space Grotesk'; } .archive-user-card small { display:block; color:var(--muted); margin-top:5px; font-size:.68rem; } .archive-summary { padding:24px; } .archive-summary h2 { margin-bottom:5px; } .archive-summary p { color:var(--muted); font-size:.8rem; } .archive-stats { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-top:22px; } .archive-stats span { color:var(--muted); font-size:.65rem; } .archive-stats strong { display:block; color:var(--ink); margin-top:5px; font:600 1.15rem 'Space Grotesk'; } .archive-history-row { display:flex; justify-content:space-between; gap:14px; padding:14px 16px; margin:8px 0; } .archive-history-row strong { color:var(--ink); font:600 .8rem 'Space Grotesk'; } .archive-history-row span { color:var(--muted); font-size:.68rem; text-align:right; }
	.st-key-goalmanager-launcher { position:fixed; right:24px; bottom:82px; width:150px; z-index:10001; } .st-key-goalmanager-launcher button { width:150px; min-height:44px; background:rgba(11,18,38,.96); color:var(--ink); border:1px solid rgba(124,92,255,.6); border-radius:13px; box-shadow:0 8px 28px rgba(0,0,0,.4); font-size:.78rem; font-weight:700; }
	.st-key-goalmanager-panel { position:fixed; right:20px; top:88px; bottom:76px; width:390px; max-width:calc(100vw - 40px); z-index:10000; overflow-y:auto; box-sizing:border-box; padding:20px; background:rgba(11,18,38,.97); backdrop-filter:blur(20px); border:1px solid rgba(124,92,255,.38); border-radius:20px; box-shadow:0 18px 60px rgba(0,0,0,.62); animation:goal-panel-in .24s ease-out; } .st-key-goalmanager-panel h3 { margin:6px 0 20px; } .goal-preview { padding:16px; margin-bottom:20px; background:rgba(124,92,255,.1); border:1px solid rgba(124,92,255,.28); border-radius:14px; } .goal-preview > strong { display:block; margin:8px 0 15px; font:600 1.35rem 'Space Grotesk'; } .goal-preview-grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:14px; } .goal-preview-grid span { color:var(--muted); font-size:.66rem; } .goal-preview-grid strong { display:block; color:var(--ink); margin-top:4px; font:600 .95rem 'Space Grotesk'; } .goal-preview small,.goal-history-card small { color:var(--muted); font-size:.67rem; } .panel-section-title { margin:20px 0 10px; color:var(--violet); font-size:.66rem; font-weight:700; letter-spacing:.15em; } .goal-history-card { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:13px; margin:8px 0 4px; background:rgba(255,255,255,.03); border:1px solid var(--line); border-radius:12px; } .goal-history-card.active { border-color:var(--violet); background:rgba(124,92,255,.13); } .goal-history-card strong,.goal-history-card span { display:block; color:var(--ink); font:600 .86rem 'Space Grotesk'; } .goal-history-card div small { display:block; margin-top:4px; } .goal-history-card > span { color:var(--cyan); text-align:right; } .goal-history-card > span small { display:block; color:var(--muted); font:400 .6rem 'DM Sans'; }
	@keyframes goal-panel-in { from { opacity:0; transform:translateX(24px); } to { opacity:1; transform:translateX(0); } }
	.st-key-chatlauncher { position:fixed; right:24px; bottom:24px; width:150px; z-index:10000; } .st-key-chatlauncher button { width:150px; min-height:46px; background:var(--violet); color:white; border:0; border-radius:13px; box-shadow:0 8px 28px rgba(124,92,255,.38); font-size:.82rem; font-weight:700; } .st-key-chatpanel { position:fixed; right:20px; bottom:82px; width:380px; height:min(650px,calc(100vh - 110px)); max-width:calc(100vw - 40px); z-index:9999; overflow-y:auto; box-sizing:border-box; padding:18px; background:rgba(11,18,38,.94); backdrop-filter:blur(18px); border:1px solid var(--line); border-radius:20px; box-shadow:0 12px 40px rgba(0,0,0,.55); }
	@media (max-width:700px) { .block-container { padding:16px 16px 90px; } .top-nav { margin-bottom:28px; gap:8px; } .nav-links { gap:1px; } .nav-link { padding:8px 5px; font-size:.67rem; } .nav-status { display:none; } .hero-subtitle { font-size:2.25rem; } .hero-actions { flex-wrap:wrap; } .preview-stack { padding:28px 0 0; } .preview-row { grid-template-columns:1fr 1.15fr; } .score-card { flex-direction:column; align-items:flex-start; } .score-ring { width:145px; height:145px; flex-basis:145px; } .section-heading { align-items:flex-start; flex-direction:column; gap:10px; } .dna-card { align-items:flex-start; flex-direction:column; gap:8px; } .brief-grid { grid-template-columns:1fr; } .archive-stats { grid-template-columns:1fr 1fr; } .archive-history-row { flex-direction:column; } .archive-history-row span { text-align:left; } .goal-head strong { font-size:2.4rem; } .scroll-top { left:16px; bottom:16px; } .st-key-goalmanager-launcher { right:16px; bottom:72px; } .st-key-goalmanager-panel { right:16px; top:72px; bottom:64px; width:calc(100vw - 32px); } .st-key-chatlauncher { right:16px; bottom:16px; } .st-key-chatpanel { width:calc(100vw - 32px); right:16px; bottom:72px; } }
	</style>
	""",
	unsafe_allow_html=True,
)

analysis = st.session_state.get("analysis")
initialize_goals()
requested_page = st.query_params.get("page", st.session_state.get("page", "upload"))
st.session_state["page"] = requested_page

if requested_page == "archive":
	render_archive()
elif requested_page == "upload":
	render_upload_page()
	if analysis is not None:
		st.caption("Your previous analysis is preserved in this session.")
elif analysis is not None:
	render_dashboard(analysis)
	render_risks(analysis)
	render_goals(analysis)
	render_brief(analysis)

render_goal_manager(analysis)

render_chat(analysis)