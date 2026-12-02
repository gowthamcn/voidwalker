# VOIDWALKER

**Think. Plan. Collaborate. Execute. Evolve.**

Voidwalker is an autonomous multi-agent AI system that uses intelligent agents to collaborate, plan, and execute complex tasks with AI reasoning, memory, tool integration, and self-correction.

An autonomous multi-agent AI system being built from scratch as a serious portfolio and engineering project.

## Technology Stack

- Python 3.11+
- uv
- LangGraph, LangChain, langchain-core (planned — Phase 2+)
- langchain-openai, langchain-ollama (planned)
- Ollama with qwen3:4b for local inference
- OpenAI-compatible hosted API (Agnes 2.5 Flash optional)
- ddgs, arxiv, pypdf, fpdf2 (planned — Phase 5)
- Streamlit (planned — Phase 7)
- Pydantic, pydantic-settings, python-dotenv
- SQLite, SQLAlchemy (planned — Phase 6+)
- pytest, Ruff, Git

## Quickstart (Phase 1)

```bash
cd "C:\Users\gowth\Downloads\voidwalker"
uv venv
uv sync --group dev
uv run python -m voidwalker --check-config
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Configuration

Copy `.env.example` to `.env` and adjust as needed. Never commit real credentials.

```bash
cp .env.example .env
```

## Roadmap

The project follows a 10-phase roadmap. Phase 1 (project foundation) is current. See `docs/ROADMAP.md`.

## Security

- No API keys or secrets are hardcoded.
- `.env` is gitignored; only `.env.example` is tracked.
- Hosted API access is never assumed.
