# Shopping Agent (prototype)

LangChain agent + Streamlit UI, using `openai/gpt-oss-120b` on GroqCloud. Managed with uv.

## Run
```bash
uv sync
cp .env.example .env        # then put your GROQ_API_KEY in it
uv run python src/setup_db.py   # creates resources/store.db (the app also does this automatically if missing)
uv run streamlit run src/app.py
```

## Layout
- `src/setup_db.py`   – creates and seeds products / reviews / orders tables
- `src/reviews_api.py` – rating aggregation helpers
- `src/tools.py`      – agent tools: `search_products`, `get_product_details`, `place_order`
- `src/agent.py`      – LangChain agent (Groq model, system prompt, in-memory chat memory)
- `src/app.py`        – Streamlit UI (sidebar: New chat + sample questions)

`place_order` simply inserts a row into the `orders` table.
