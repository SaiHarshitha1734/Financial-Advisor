<div align="center">

# 💜 Ledgerwise
### AI-Powered Personal Finance Advisor

**Understand Your Spending • Detect Financial Risks • Achieve Your Goals**

An intelligent, local-first personal finance application powered by AI, RAG, and explainable financial analytics.

<img src="assets/ledgerwise-banner.png" alt="Ledgerwise Personal Finance Advisor" width="100%"/>

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge)
![LangGraph](https://img.shields.io/badge/LangGraph-6C3FC5?style=for-the-badge)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6B6B?style=for-the-badge)

</div>

---

## ✨ Overview

**Ledgerwise** transforms raw financial transactions into meaningful insights, helping users understand spending habits, identify financial risks, and plan savings goals.

It combines **rule-based financial analysis, LangGraph orchestration, Retrieval-Augmented Generation (RAG), and optional Generative AI** to deliver an interactive financial intelligence experience.

---

## 🚀 Key Features

| Feature | Description |
|---------|-------------|
| 💳 **Smart Expense Tracking** | Automatically categorizes transactions and analyzes spending patterns. |
| 📊 **Financial Health Score** | Evaluates income, expenses, savings, and financial health. |
| 🛡️ **Risk Detection** | Identifies low savings, excessive shopping, and subscription risks. |
| 🎯 **Goal Planning** | Calculates monthly savings required to achieve financial goals. |
| 🤖 **Finance Copilot** | Answers questions using financial insights and retrieved knowledge. |
| 📈 **Interactive Dashboard** | Visualizes spending, cash flow, risks, and personalized recommendations. |

---

## ⚙️ How It Works

1. **Upload Transactions** — Import financial data through a CSV file.
2. **Analyze Spending** — Categorize expenses and calculate financial metrics.
3. **Detect Risks** — Identify potential financial concerns using explainable rules.
4. **Plan Goals** — Evaluate savings targets and monthly contributions.
5. **Retrieve Knowledge** — Find relevant financial education using RAG.
6. **Generate Insights** — Display recommendations and optional AI-powered explanations.

---

## 🛠️ Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Frontend** | Streamlit |
| **Backend** | Python |
| **AI Orchestration** | LangGraph |
| **RAG** | LangChain |
| **Vector Database** | ChromaDB |
| **LLM Integration** | Capgemini Generative Engine One (Optional) |
| **Data Processing** | Python, CSV |

---

## 💻 Getting Started

### 1. Clone the Repository

~~~bash
git clone https://github.com/YOUR_USERNAME/Ledgerwise.git
cd Ledgerwise
~~~

### 2. Install Dependencies

~~~bash
pip install -r requirements.txt
~~~

### 3. Build the Knowledge Base

~~~bash
python build_vectorstore.py
~~~

### 4. Launch the Application

~~~bash
python -m streamlit run app/streamlit_app.py
~~~

> **Note:** Python 3.10+ is required. An API key is optional. Core financial analysis works without an LLM.

---

## 🌟 What Makes Ledgerwise Different?

✅ **Local-First Architecture** — Core financial analysis runs locally.

✅ **Explainable Intelligence** — Transparent rules power financial calculations and risk detection.

✅ **RAG-Powered Assistance** — Financial education is retrieved from a local knowledge base.

✅ **Goal-Oriented Insights** — Connects spending behavior with financial objectives.

✅ **Optional Generative AI** — Enhances reports with grounded narratives and conversational assistance.

---

<div align="center">

### 💜 Make Smarter Financial Decisions with Ledgerwise

**From Transactions to Insights. From Insights to Action.**

*Built with Python, LangGraph, RAG, and Streamlit.*

</div>

---

> **Disclaimer:** Ledgerwise is an educational financial decision-support tool and does not provide regulated financial advice.
