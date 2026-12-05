# QuerySense – Smart Text-to-SQL System

**Tagline:** *Ask Naturally. Query Intelligently.*

QuerySense is a production-structured, AI-powered Text-to-SQL analytics platform built with **Streamlit**, **SQLAlchemy**, **Pandas**, **Plotly**, **sqlglot**, and the **Google Gemini API (`google-genai`)**. Its signature capability is an **Ambiguity Detection & Clarification Engine** that detects underspecified natural-language questions, presents schema-grounded interpretations, and confirms user intent before generating and executing read-only SQL.

---

## Key Features

- **Intelligent Ambiguity Detection:** Identifies ambiguous adjectives (`best`, `top`, `performing best`), unclear time ranges (`recent orders`), missing ranking metrics, and entity ambiguities before generating SQL.
- **Interactive Clarification Engine:** Presents selectable schema-grounded options plus custom user clarification, combining the original question and confirmed interpretation into an explicit analytical intent.
- **Modular Gemini Flash Integration:** Uses the official `google-genai` SDK behind an abstract `LLMProvider` interface so alternative LLM backends can be added cleanly.
- **Strict Read-Only SQL Security:** Multi-layered protection combining `sqlglot` AST parsing, `sqlparse` statement splitting, schema table/column validation, automatic row limits, and SQLite URI read-only mode (`mode=ro` + `PRAGMA query_only = ON`).
- **Dark AI Analytics Dashboard:** Seven functional workspaces (`Overview`, `AI Query Assistant`, `Database Explorer`, `SQL Workspace`, `Query History`, `Analytics`, `Settings`) styled in a dark navy/charcoal theme.
- **PostgreSQL-Ready Database Layer:** Uses SQLite (`data/sample.db`) initially, with dialect and connection abstractions ready for PostgreSQL.

---

## Project Architecture

```text
QuerySense/
├── app.py                        # Main Streamlit entrypoint & sidebar navigation
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment configuration template
├── .gitignore                    # Excludes .env, .venv, local databases
├── README.md                     # Project documentation
├── core/
│   ├── llm_provider.py           # Abstract LLMProvider interface & typed errors
│   ├── gemini_client.py          # Official google-genai SDK client
│   ├── nlp_processor.py          # Semantic entity, filter, aggregation & time extraction
│   ├── ambiguity_detector.py     # Ambiguity Detection Engine
│   ├── clarification_engine.py   # Multi-turn clarification & intent synthesis
│   ├── sql_generator.py          # Dialect-aware SQL generation & self-repair
│   ├── sql_validator.py          # AST-based SQL security & schema validation
│   └── query_executor.py         # Safe read-only SQL execution & stats
├── database/
│   ├── models.py                 # SQLAlchemy ORM models (e-commerce + history)
│   ├── db_manager.py             # DB abstraction (SQLite / future PostgreSQL)
│   ├── schema_inspector.py       # Tables, columns, PKs, FKs, samples & prompts
│   └── sample_data.py            # Deterministic e-commerce database initializer
├── ui/
│   ├── styles.py                 # Dark analytics CSS, SVG brand mark & Plotly theme
│   ├── dashboard.py              # Overview KPIs, status & quick-start prompts
│   ├── chat_interface.py         # Conversational AI Query Assistant
│   ├── database_explorer.py      # Interactive schema & sample data browser
│   ├── sql_workspace.py          # SQL inspection, validation & manual execution
│   ├── query_history.py          # Persistent query audit log & replay
│   ├── analytics.py              # Plotly bar/line/pie charts & summary metrics
│   └── settings.py               # AI/DB configuration & connectivity checks
├── utils/
│   ├── config.py                 # Safe .env configuration loader
│   └── helpers.py                # Formatting, CSV export, chart recommendation
├── assets/
│   └── logo.svg                  # QuerySense brand mark
├── tests/
│   ├── conftest.py
│   ├── test_database.py
│   ├── test_ambiguity.py
│   ├── test_sql_validator.py
│   └── test_sql_generator.py
└── data/
    └── sample.db                 # Auto-created deterministic e-commerce SQLite DB
```

---

## Sample E-Commerce Database Schema

`data/sample.db` is automatically initialized with deterministic, referentially intact sample data across 5 tables:

- **`customers`** (`customer_id`, `name`, `email`, `city`, `registration_date`)
- **`orders`** (`order_id`, `customer_id`, `order_date`, `status`, `total_amount`)
- **`products`** (`product_id`, `product_name`, `category`, `price`, `stock_quantity`)
- **`order_items`** (`item_id`, `order_id`, `product_id`, `quantity`, `unit_price`)
- **`payments`** (`payment_id`, `order_id`, `payment_method`, `payment_status`, `payment_date`)

To re-initialize the sample database manually:

```bash
python -m database.sample_data
```

---

## Installation & Running

1. **Create and activate a virtual environment (recommended):**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and set your `GEMINI_API_KEY` (obtained from Google AI Studio) and preferred Gemini Flash model (default: `gemini-3.5-flash-lite`).

   > **Note:** If `GEMINI_API_KEY` is omitted, the app still starts cleanly so you can inspect the schema, test SQL validation/execution in SQL Workspace, explore Analytics, and preview ambiguity detection.

4. **Launch QuerySense:**

   ```bash
   streamlit run app.py
   ```

---

## Running the Test Suite

```bash
pytest -v
```

The test suite verifies database initialization, schema inspection, read-only driver enforcement, ambiguity detection (`"Who is the best customer?"`, `"Show recent orders."`, `"Which product is performing best?"`), clear question passthrough (`"Show all customers from Jaipur."`), clarification resolution, SQL generation, destructive/invalid SQL rejection, valid execution, and empty result handling.

---

## Future PostgreSQL Support

`database/db_manager.py` and `core/sql_validator.py` abstract the database engine and SQL dialect (`sqlite` vs `postgresql` / `postgres`). To migrate to PostgreSQL later, install `psycopg2-binary`, set `DB_BACKEND=postgresql` alongside `POSTGRES_*` variables in `.env`, and `DatabaseManager` will route read-only connections and dialect-aware SQL generation accordingly.
