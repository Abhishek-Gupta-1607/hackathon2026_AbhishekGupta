# hackathon2026-abhishekgupta

Production-style autonomous support resolution agent for the Agentic AI Hackathon 2026.

## What this agent does
- Ingests mock support tickets from JSON.
- Classifies + triages each ticket by urgency and category.
- Executes multi-step tool chains (>=3 calls) to resolve tickets autonomously.
- Escalates uncertain/unresolvable cases with structured summaries.
- Writes full decision + tool-call audit trail to `audit_log.json`.
- Processes tickets concurrently (async workers).

## Tech stack
- Python 3.10+
- `asyncio` for concurrency
- OpenAI-compatible LLM API integration (optional, env-based)
- FastAPI service layer (`/process_ticket`, `/process_tickets`)
- Streamlit demo UI
- Standard-library schema validation checks before irreversible actions
- Deterministic mock tool layer with realistic failures (timeouts, malformed payload)
- Semantic knowledge retrieval (`src/knowledge_base.py`)

## Project structure
- `src/main.py` - entrypoint
- `src/agent.py` - orchestration loop, retries, triage, action logic
- `src/mock_tools.py` - simulated tools (read/write actions)
- `src/knowledge_base.py` - semantic retrieval for policy/FAQ snippets
- `src/models.py` - typed models and audit schemas
- `api.py` - FastAPI backend
- `ui.py` - Streamlit frontend
- `data/tickets.json` - 20-ticket demo dataset
- `failure_modes.md` - failure analysis
- `audit_log.json` - generated after demo run
- `dead_letter_queue.json` - tickets flagged for retry/manual inspection
- `architecture.png` - architecture diagram
- `Dockerfile` - containerized run

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` is intentionally minimal, so this works even offline.

## Configure LLM API (optional but recommended)
Use any OpenAI-compatible endpoint:

```bash
export OPENAI_API_KEY="your_api_key"
export OPENAI_MODEL="gpt-4o-mini"
export OPENAI_BASE_URL="https://api.openai.com/v1"
```

If no API key is set, the agent still works in deterministic fallback mode.

## Run
```bash
python -m src.main --tickets data/tickets.json --out audit_log.json --concurrency 5
```

Single command for judges:
```bash
python -m src.main
```

Outputs:
- `audit_log.json`
- `dead_letter_queue.json`

Run without LLM:
```bash
python -m src.main --disable-llm
```

## Run API backend
```bash
uvicorn api:app --reload
```

API endpoints:
- `GET /health`
- `POST /process_ticket`
- `POST /process_tickets`

## Run UI
```bash
streamlit run ui.py
```

The UI sends ticket requests to `http://localhost:8000/process_ticket`.

## Run with Docker
```bash
docker build -t hackathon2026-agent .
docker run --rm -v "$(pwd)":/app hackathon2026-agent
```

## Demo expectations
- Run should process all 20 tickets end-to-end.
- `audit_log.json` should contain tool calls, reasoning summary, decisions, and outcomes for each ticket.
- Some tickets are intentionally escalated to show safe handling and confidence awareness.

## Security notes
- No hardcoded API keys.
- API keys are read from environment variables only.
- Never commit `.env` or secrets.

## GitHub submission checklist
- [x] `README.md`
- [x] `failure_modes.md`
- [x] `audit_log.json` (generate by running the agent)
- [x] `dead_letter_queue.json` (generated dead-letter output)
- [x] architecture file (`architecture.png`)
- [ ] recorded demo (`demo.mp4`, optional to upload now)

## Publish to GitHub (public repo)
1. Create a public repository named `hackathon2026-abhishekgupta` on GitHub.
2. From project root run:

```bash
git init
git add .
git commit -m "Build production-ready autonomous support resolution agent with LLM + tool orchestration"
git branch -M master
git remote add origin https://github.com/<your-username>/hackathon2026-abhishekgupta.git
git push -u origin master
```

3. Verify files are visible in GitHub:
   - `README.md`
   - `architecture.png`
   - `failure_modes.md`
   - `audit_log.json`
   - `dead_letter_queue.json`
   - `api.py`
   - `ui.py`
   - `demo.mp4` (after recording)
