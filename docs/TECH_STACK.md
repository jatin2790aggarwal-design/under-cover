# Tech stack

- `backend/`: FastAPI and SQLite. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: LangChain's `create_agent` with one entry point that takes a claim id and a thread id. It reaches claims and its instructions only through the backend's API. By default, it uses Google Gemini `gemini-2.5-flash`; set `MODEL_NAME` to choose another Gemini model. Set `USE_OPEN_ROUTER=true` to use OpenRouter instead, defaulting to `openai/gpt-6-luna` with low reasoning effort; `MODEL_NAME` can choose another OpenRouter model such as `openrouter/free`.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. Set `GOOGLE_API_KEY` in `.env` for the default Gemini provider. For OpenRouter, set `USE_OPEN_ROUTER=true` and provide `OPENROUTER_API_KEY` in `.env`.
