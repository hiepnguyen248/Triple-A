# Triple-A

Triple-A is a local-first AI assistant for creating and operating Robot Framework test suites. It combines a React user interface, a FastAPI backend, Ollama-hosted language models, a searchable keyword knowledge base, Codebeamer test cases, and Jenkins jobs.

The main workflow is:

1. Connect to Codebeamer and enter one or more test case IDs in Generator.
2. Retrieve relevant Robot Framework keywords from the local knowledge base.
3. Ask an Ollama model to generate a Robot Framework suite.
4. Validate the generated suite, attempt one automatic repair, and display a quality report.
5. Review, edit, save, or download the `.robot` file.
6. Optionally trigger a Jenkins build and stream its console log.

Triple-A is intended to assist test engineers. Generated scripts still require human review and execution in the target environment.

## Features

| Area | What it provides |
| --- | --- |
| AI Chat | Streaming Ollama chat with optional knowledge-base context and per-user session history |
| Generator | Codebeamer TCID loading, keyword retrieval, streamed Robot Framework generation, repair, validation, editing, save, copy, and download |
| Runner | Jenkins job selection, parameterized build trigger, build-status polling, and streamed console output |
| Knowledge Base | Seed bundled content, upload documents, index Robot/Python keywords, search, inspect, and download sources |
| Configuration | Role-aware Codebeamer, Jenkins, Ollama, Exa Code, output-folder, and user-role administration |
| Authentication | Registration, bcrypt password hashes, JWT login, protected APIs, and super-admin/admin/member authorization |

## Architecture

```mermaid
flowchart LR
    Browser["React + Vite frontend"] -->|"JSON, JWT, SSE"| API["FastAPI backend"]
    API --> Ollama["Ollama LLM and embeddings"]
    API --> RAG["Qdrant + BM25 knowledge index"]
    API --> MongoDB["MongoDB or local JSON fallback"]
    API --> Codebeamer["Codebeamer REST API"]
    API --> Jenkins["Jenkins REST API"]
    API --> Scripts["Robot Framework script directory"]
    RAG --> Reranker["Optional BGE reranker"]
```

The frontend and backend are separate processes. During local development, Vite runs on port `3001` and FastAPI runs on port `8000`. The Vite development server proxies `/api` to the backend when `VITE_API_BASE_URL` is not set.

### Generator pipeline

The generator is deliberately more than a single LLM prompt:

1. **Input resolution** - The UI fetches complete Codebeamer test-item details for the TCIDs entered by the user. It does not generate from placeholder TCID-only data.
2. **Keyword discovery** - The backend searches exact structured keyword records first, then fills the context with hybrid dense-vector and BM25 results. Optional OEM and project-type filters narrow the results.
3. **Draft generation** - Test-item details, suite metadata, and retrieved keywords are sent to the selected Ollama model.
4. **Local validation** - The backend checks required Robot sections, test count, known keyword usage, minimum argument counts, generated custom keywords, and placeholders such as `TODO`.
5. **Repair pass** - If validation fails, the model gets the errors and one opportunity to repair the draft.
6. **Quality report** - Triple-A calculates a score and a `pass`, `review`, or `fail` status. It reports missing keywords, hallucination risks, traceability warnings, source files, and optional `robot --dryrun` results.
7. **Streaming** - Phase updates, validation results, final script chunks, and completion state are sent to the browser with Server-Sent Events (SSE).

The quality gate reduces obvious generation mistakes; it does not prove that test data, hardware assumptions, locators, or business behavior are correct.

### Knowledge retrieval

The RAG service uses an embedded Qdrant collection for dense-vector search and a BM25 index for exact terms. Reciprocal Rank Fusion combines both rankings. When enabled, `BAAI/bge-reranker-v2-m3` reranks the fused candidates before they are returned.

Robot Framework and Python keyword libraries are indexed as structured keyword records where possible. Records include the keyword name, arguments, documentation, example usage, source file, topic, and optional OEM/project metadata. Other documents are indexed as text chunks.

Supported upload formats are:

- `.txt`
- `.md`
- `.robot`
- `.resource`
- `.py`
- `.pdf`
- `.docx`

## Requirements

- Windows, macOS, or Linux
- Python 3.11 or 3.12 recommended
- Node.js 18 or newer and npm
- [Ollama](https://ollama.com/) running locally or reachable over HTTP
- MongoDB is optional
- Codebeamer is required for the Generator; it is optional for chat and knowledge management
- Jenkins is optional unless triggering test jobs

The optional reranker downloads a large Hugging Face model the first time it is enabled. Leave `RERANKER_ENABLED=false` for the lightest initial setup.

## Quick Start on Windows

From the repository root, pull the default Ollama models:

```powershell
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
```

Start Ollama if it is not already running:

```powershell
ollama serve
```

Open two terminals in the repository root.

Terminal 1:

```powershell
.\start_backend.bat
```

Terminal 2:

```powershell
.\start_frontend.bat
```

The scripts create the Python virtual environment, install missing dependencies, copy the example environment files when needed, and start both development servers.

Open:

- Application: `http://localhost:3001`
- API documentation: `http://localhost:8000/docs`
- Health status: `http://localhost:8000/health`

Register a user from the login screen. There is no built-in default account.

## Manual Setup

### Backend

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

Start FastAPI from the `backend` directory. This working directory matters because local data paths are relative to it.

```bash
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
```

Copy the frontend environment example:

```powershell
Copy-Item .env.example .env
```

Or on macOS/Linux:

```bash
cp .env.example .env
```

Start Vite:

```bash
npm run dev -- --host 127.0.0.1 --port 3001
```

## Configuration

Backend settings are loaded from `backend/.env` when the backend starts from `backend/`. Environment variables override values in that file. Copy `backend/.env.example` before changing settings.

### Ollama and storage

| Variable | Default/example | Purpose |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama HTTP endpoint |
| `OLLAMA_MODEL` | `qwen3.5:4b` | Default chat and generation model |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model used by Qdrant retrieval |
| `MONGO_URI` | `mongodb://localhost:27017/` | Optional MongoDB connection string |
| `MONGO_DB` | `rf_test_generator` | MongoDB database name |
| `KNOWLEDGE_BASE_DIR` | `./data/knowledge_base` | Source document directory, relative to `backend/` |
| `ROBOT_SCRIPTS_DIR` | `./data/robot_scripts` | Root directory for generated `.robot` files |

### RAG and reranking

| Variable | Default/example | Purpose |
| --- | --- | --- |
| `RAG_PERSIST_DIR` | `../rag_data` | Embedded Qdrant persistence directory |
| `RAG_CHUNK_SIZE` | `800` | Text chunk size used during indexing |
| `RAG_CHUNK_OVERLAP` | `150` | Overlap between adjacent chunks |
| `RAG_TOP_K` | `6` | Default number of retrieval results |
| `RAG_DENSE_WEIGHT` | `0.7` | Dense rank contribution to fusion |
| `RAG_BM25_WEIGHT` | `0.3` | BM25 rank contribution to fusion |
| `RERANKER_ENABLED` | `false` in `.env.example` | Enables the local cross-encoder reranker |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Hugging Face reranker model |
| `RERANKER_TOP_N` | `5` | Number of results retained after reranking |

### Application and authentication

| Variable | Default/example | Purpose |
| --- | --- | --- |
| `DEBUG` | `false` | Enables backend debug behavior when using `python main.py` |
| `AUTO_SEED_KB` | `false` | Starts knowledge-base seeding in the background at startup |
| `CORS_ORIGINS` | Local Vite URLs | Comma-separated browser origins allowed by FastAPI |
| `JWT_SECRET_KEY` | `change-me` in `.env.example` | Secret used to sign JWTs; replace it outside local development |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `JWT_EXPIRATION_MINUTES` | `1440` | Token lifetime in minutes |
| `SUPER_ADMIN_USERNAME` | `hiep2.nguyen` | Permanent super-admin account; this role cannot be changed through the UI or API |

If `JWT_SECRET_KEY` is omitted, the backend generates a new random key on each process start. Existing browser sessions then become invalid after a restart.

### Integration values

| Variable | Default | Purpose |
| --- | --- | --- |
| `CODEBEAMER_BASE_URL` | empty | Reserved Codebeamer base URL setting |
| `JENKINS_BASE_URL` | empty | Reserved Jenkins base URL setting |
| `JENKINS_USERNAME` | empty | Reserved Jenkins username setting |
| `JENKINS_API_TOKEN` | empty | Reserved Jenkins API token setting |
| `EXA_CODE_BASE_URL` | `https://api.exa.ai` | Exa Code Context API base URL |
| `EXA_API_KEY` | empty | Initial Exa API key; it can also be set by the super admin at runtime |

The super admin establishes Codebeamer and Jenkins connections at runtime from the Configuration tab. URLs and usernames are remembered in browser storage; passwords and Jenkins API tokens are not. Backend integration clients hold active connection details in process memory, so these connections must be re-established after a backend restart.

Ollama and Exa Code runtime settings are stored in the ignored local file `backend/data/local_db/runtime_settings.json`. The Exa API key is never returned by the API; clients receive only an `exa_api_key_configured` flag. Exa Code is currently available for configuration and connection testing only. It is not yet used to enrich the Generator or RAG pipeline.

### Roles and permissions

| Capability | Super admin | Admin | Member |
| --- | --- | --- | --- |
| View Configuration | Yes | Yes | No |
| Edit shared Codebeamer/Jenkins/Ollama/Exa settings | Yes | No | No |
| Check integration connections | Yes | Yes | No |
| Select the server-side output folder | Yes | Yes | No |
| Promote or demote admin users | Yes | No | No |
| Use Generator, Knowledge, Runner, and Assistant | Yes | Yes | Yes |

New accounts receive the `member` role. The username configured by `SUPER_ADMIN_USERNAME` always resolves to `super_admin`, including when older local user records contain another role. A super admin can assign only `admin` or `member` to other users.

### Frontend

| Variable | Example | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | Absolute backend URL used by the browser |

Remove or leave `VITE_API_BASE_URL` empty to use Vite's local `/api` proxy during development.

## First-Time Workflow

1. Start Ollama, the backend, and the frontend.
2. Register and sign in. Sign in as `SUPER_ADMIN_USERNAME` to perform the initial shared configuration.
3. Open **Knowledge Base** and seed the bundled documents, or upload your own Robot/Python keyword libraries.
4. As the super admin, open **Configuration**, connect Codebeamer, and verify Ollama. Configure Exa Code only when an Exa API key is available.
5. Open **Generator**, enter one or more TCIDs, and load their complete Codebeamer test details.
6. Choose the target OEM and project type, then generate the suite.
7. Review the quality report and source code. Use Validate again after manual edits.
8. Save the script below `ROBOT_SCRIPTS_DIR`, or download it through the browser.
9. As the super admin, connect Jenkins in **Configuration**, then use **Runner** to execute a configured CI job.

## User Interface Guide

### AI Chat

Streams answers from Ollama and can include knowledge-base context. The browser creates a session ID, while the backend scopes stored history to the authenticated user. RAG can be enabled or disabled per request.

### Generator

Accepts a comma/space/newline-separated list of numeric TCIDs and fetches their complete details from Codebeamer. It displays the backend generation phases, an editable Robot source panel, validation details, repair history, and quality metrics. Advanced RAG scope and file options stay collapsed until needed. Script paths are server paths, not paths on the browser's computer.

### Runner

Requires an active Jenkins connection. It can list jobs, trigger a job with optional parameters, monitor a known build number, and stream progressive console output.

### Knowledge Base

Shows document and chunk statistics, supports manual hybrid search, uploads one or more documents, processes them under a topic, and allows indexed sources to be viewed or downloaded. Seeding and processing progress are streamed with SSE.

### Config

The Configuration view is hidden from members. The super admin can edit and test Codebeamer, Jenkins, Ollama, and Exa Code settings and manage user roles. Admins can inspect shared settings, test connections, and choose an output folder, but cannot change shared integration settings or roles. Directory browsing is restricted to paths below the configured Robot script root.

## Repository Guide

```text
Triple-A/
|-- backend/                    FastAPI application
|   |-- main.py                 App startup, middleware, routes, health endpoint
|   |-- config.py               Pydantic environment settings
|   |-- requirements.txt        Python dependencies
|   |-- routes/                 HTTP and SSE API controllers
|   |-- services/               Business logic and external clients
|   |-- tests/                  Pytest quality-gate tests
|   |-- scripts/                Offline evaluation tools
|   |-- evaluation/             Golden generator cases and generated reports
|   `-- data/                   Bundled knowledge and runtime data
|-- frontend/                   React single-page application
|   |-- src/components/         Feature and layout components
|   |-- src/utils/api.js        Authenticated API and SSE client
|   |-- src/App.jsx             Shared state, auth gate, and tab rendering
|   |-- src/index.css           Application theme and component styles
|   |-- vite.config.js          Vite server and backend proxy
|   `-- package.json            Frontend scripts and dependencies
|-- docs/                       Engineering documentation
|-- start_backend.bat           Windows backend bootstrap
|-- start_frontend.bat          Windows frontend bootstrap
`-- README.md                   Project guide
```

### Backend routes

| File | Responsibility |
| --- | --- |
| `backend/routes/auth.py` | Registration, form-based login, JWT creation, and current-user lookup |
| `backend/routes/admin.py` | Runtime configuration, integration checks, user listing, and role management |
| `backend/routes/chat.py` | Blocking and streaming chat, history, session listing, and deletion |
| `backend/routes/codebeamer.py` | Connection management and Codebeamer project/tracker/item access |
| `backend/routes/generator.py` | Script generation, validation, save, list, download, and safe directory browsing |
| `backend/routes/jenkins.py` | Connection management, jobs, build triggers, status, and log streaming |
| `backend/routes/knowledge.py` | Seed, upload, process, search, stats, clear, view, and download operations |

### Backend services

| File | Responsibility |
| --- | --- |
| `backend/services/auth_service.py` | bcrypt password handling, JWT encode/decode, user lookup, and local user fallback |
| `backend/services/codebeamer_service.py` | Codebeamer REST client and normalization of multiple test-step response shapes |
| `backend/services/db_service.py` | MongoDB access and graceful local JSON persistence fallback |
| `backend/services/generator_service.py` | Keyword discovery, prompting, Ollama generation, one repair pass, and SSE output |
| `backend/services/generator_quality.py` | Quality scoring, traceability checks, placeholder checks, and Robot dry-run support |
| `backend/services/jenkins_service.py` | Jenkins REST operations and progressive console-log retrieval |
| `backend/services/keyword_extractor.py` | Structured Robot and Python keyword extraction |
| `backend/services/knowledge_service.py` | File ingestion, chunking, keyword indexing, migration, and statistics |
| `backend/services/llm_service.py` | Shared synchronous and asynchronous ChatOllama wrapper |
| `backend/services/rag_service.py` | Qdrant persistence, embeddings, BM25, rank fusion, filters, and reranking integration |
| `backend/services/reranker_service.py` | Lazy loading and execution of the BGE cross-encoder |
| `backend/services/robot_validator.py` | Lightweight Robot syntax, structure, keyword, and argument checks |
| `backend/services/runtime_config_service.py` | Persisted Ollama/Exa runtime settings and service reconfiguration |

### Frontend components

| File | Responsibility |
| --- | --- |
| `frontend/src/components/auth/Login.jsx` | Sign in, registration, username remembering, and theme choice |
| `frontend/src/components/chat/ChatTab.jsx` | Streaming Markdown chat, source display, and code copying |
| `frontend/src/components/connect/ConnectTab.jsx` | Role-aware integration settings, connection checks, output folder, and user-role management |
| `frontend/src/components/generator/GeneratorTab.jsx` | Codebeamer input resolution, generation stream, editor, quality report, and file actions |
| `frontend/src/components/knowledge/KnowledgeTab.jsx` | Knowledge statistics, search, uploads, seeding, document tree, view, and download |
| `frontend/src/components/runner/RunnerTab.jsx` | Jenkins job controls, build state, and terminal-style logs |
| `frontend/src/components/layout/Sidebar.jsx` | Main navigation, badges, connection indicators, and logout |
| `frontend/src/components/layout/TopBar.jsx` | Current-view heading and global layout controls |
| `frontend/src/components/layout/ErrorBoundary.jsx` | Recovery screen for React rendering errors |

## API Overview

FastAPI exposes an interactive, always-current schema at `http://localhost:8000/docs`. Except for registration, login, root, health, and schema pages, application endpoints require:

```http
Authorization: Bearer <access-token>
```

| Group | Endpoints |
| --- | --- |
| System | `GET /`, `GET /health`, `GET /docs`, `GET /redoc` |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Admin | Users and roles, runtime settings, Ollama check, and Exa Code check under `/api/admin` |
| Chat | `POST /api/chat/send`, `POST /api/chat/stream`, chat history/session endpoints |
| Codebeamer | Connect/disconnect/status, projects, trackers, items, batch fetch, and raw item debug |
| Generator | `generate`, `validate`, `save`, `scripts`, `download`, and `browse` |
| Jenkins | Connect/disconnect/status, jobs, trigger, build status, and build log |
| Knowledge | `seed`, `stats`, `search`, `upload`, `process`, `documents`, `clear`, view, and download |

The streaming endpoints use `text/event-stream`. The frontend accepts JSON payloads on lines beginning with `data: `. Generator events include `phase`, `keywords`, `validation`, `token`, `done`, and `error` types.

### Authentication example

Register:

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"qa_user","password":"change-this-password"}'
```

Log in:

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=qa_user&password=change-this-password"
```

Use the returned `access_token` as a Bearer token for protected endpoints.

## Data and Persistence

Runtime paths are interpreted relative to `backend/` when the documented start command is used.

| Path | Contents | Version-control behavior |
| --- | --- | --- |
| `backend/data/knowledge_base/` | Bundled and processed source documents | Bundled examples are tracked |
| `rag_data/` | Embedded Qdrant data when using the example configuration | Local runtime state |
| `backend/data/local_db/` | JSON fallback for users and application data | Ignored |
| `backend/data/uploads/` | Temporary uploaded files | Ignored |
| `backend/data/robot_scripts/` | Default generated Robot suites | Ignored |
| `backend/evaluation/reports/` | Timestamped quality evaluation output | Ignored |

MongoDB is preferred when available. If it cannot be reached, database operations degrade to local JSON storage. This fallback is suitable for local development, not concurrent production workloads.

## Development and Verification

### Backend tests

Run from the repository root with the virtual environment active:

```bash
python -m pytest backend/tests
```

The current tests focus on generator quality behavior for known and invented keywords.

### Offline generator evaluation

Golden cases live in `backend/evaluation/golden_cases/`. The evaluator does not require Ollama or Codebeamer unless Robot dry-run behavior itself needs external libraries.

```bash
python backend/scripts/evaluate_generator.py
```

Enable Robot Framework dry-run checks:

```bash
python backend/scripts/evaluate_generator.py --run-dryrun
```

Reports are written to `backend/evaluation/reports/`. The default release threshold is an average score of at least 80 with every expected case status matched.

### Frontend build

```bash
cd frontend
npm run build
```

### Recommended release checks

```bash
python -m compileall backend
python -m pytest backend/tests
python backend/scripts/evaluate_generator.py
cd frontend && npm run build
```

See `docs/generator_quality_strategy.md` for the quality-gate rationale and current limitations.

## Security Notes

- Replace `JWT_SECRET_KEY=change-me` before shared or deployed use.
- Serve the application behind HTTPS when credentials or tokens cross a network.
- Codebeamer passwords and Jenkins API tokens are sent to the backend to establish connections; do not expose the backend to untrusted networks without additional controls.
- Registered users receive the `member` role. Server-side authorization protects super-admin configuration changes, role management, admin connection checks, and output-folder browsing; hiding controls in the UI is not the security boundary.
- The Exa API key is persisted locally and never returned to the frontend, but the local JSON fallback is not a secrets vault. Use a proper secret store before production deployment.
- Codebeamer and Jenkins clients are process-level singletons. The current implementation is most appropriate for a trusted local or single-team deployment, not isolated multi-tenant credential handling.
- File viewing and generated-script operations resolve and validate paths against configured roots to reduce path traversal risk.
- Do not treat generated scripts or a passing local quality score as approval for production execution.

## Troubleshooting

### The UI reports `Failed to fetch`

Confirm that FastAPI is running at `http://localhost:8000/health`. Then verify `frontend/.env` and `CORS_ORIGINS`. Restart Vite after changing `VITE_API_BASE_URL`.

### Ollama generation or embeddings fail

Check the server and installed models:

```bash
ollama list
curl http://localhost:11434/api/tags
```

The names in `OLLAMA_MODEL` and `OLLAMA_EMBEDDING_MODEL` must exactly match installed model tags.

### Knowledge search returns no results

Open Knowledge Base and seed or process documents first. Check `/health` for RAG configuration and document counts. Changing the embedding model generally requires rebuilding the index.

### Reranker startup is slow

Set `RERANKER_ENABLED=false` for local development. When enabled, the model is downloaded and warmed in a background worker; retrieval falls back to fused search if reranking is unavailable.

### MongoDB is unavailable

The app continues with local JSON persistence. Start MongoDB and restart the backend to use the configured database.

### A script cannot be saved to the selected folder

The folder must exist inside `ROBOT_SCRIPTS_DIR`. Paths outside that root are rejected with HTTP 403 by design.

### Login stops working after a backend restart

Set a stable `JWT_SECRET_KEY` in `backend/.env`, restart the backend, and sign in again.

## Current Limitations

- Business correctness still requires human review and execution against the real system under test.
- Automated test coverage currently concentrates on generator quality rather than all route and integration behavior.
- Exa Code can be configured and tested, but is not yet connected to retrieval or script generation.
- Codebeamer and Jenkins connections are held in memory and are not isolated per user.
- The local JSON fallback is not designed for multiple backend processes.
- The repository does not include Docker, production deployment manifests, or Jenkins pipeline definitions.
- No license file is currently included. Add an explicit license before distributing or reusing the project outside its intended environment.

## Contributing

Keep changes scoped to the relevant frontend component, route, and service. For generator changes, add or update a golden case and run the offline evaluator. For API contract changes, update both `backend/routes/` and `frontend/src/utils/api.js`, then verify the production frontend build.
