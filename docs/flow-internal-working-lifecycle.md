# Flow, Internal Working, and Lifecycle

This document explains how the AI-first HCP CRM module works from the user action in the browser through the LangGraph agent, tool execution, draft updates, and database persistence.

## Product Flow

The application is designed as an AI-controlled interaction logger.

- The left pane is the HCP interaction form.
- The left pane is read-only for the user.
- The right pane is the AI Copilot chat.
- The user describes the interaction in natural language.
- The assistant extracts CRM fields, updates the draft, plans follow-ups, records materials, and saves the interaction when asked.

The intended user experience is:

1. The user opens the frontend at `http://localhost:5173`.
2. The user types a natural-language prompt into the AI Copilot.
3. The frontend sends the prompt and current `session_id` to the backend.
4. The backend runs the LangGraph agent.
5. The agent decides which CRM tool to call.
6. Tool output is converted into a structured patch.
7. The backend merges the patch into the current draft.
8. The updated draft is returned to the frontend.
9. Redux updates the UI, and the read-only form reflects the new values.
10. If the user asks to save, the backend persists the draft to MySQL.

## High-Level Architecture

```text
User
  |
  v
React UI
  |
  v
Redux Toolkit async thunk
  |
  v
FastAPI /api/chat
  |
  v
LangGraph agent
  |
  v
Groq LLM with CRM tools
  |
  v
Tool patch output
  |
  v
Draft merge layer
  |
  +----> Return updated draft to frontend
  |
  +----> Save to MySQL when save_interaction is called
```

## Frontend Internal Working

The frontend is a Vite React app.

Key files:

- `frontend/src/App.tsx`: renders the split-screen CRM layout.
- `frontend/src/features/crmSlice.ts`: owns chat messages, draft state, API calls, loading state, and errors.
- `frontend/src/store.ts`: configures the Redux store.
- `frontend/src/styles.css`: controls the visual layout and responsive behavior.

The frontend state contains:

- `sessionId`: a browser-generated ID used to keep one draft conversation together.
- `draft`: the current HCP interaction form values.
- `messages`: user and assistant chat history.
- `toolCalls`: latest tool activity shown in the UI.
- `status`: `idle`, `loading`, or `failed`.
- `error`: visible backend/API error message.

The form fields are intentionally rendered as read-only inputs. The user does not type into the form directly. Instead, the user types into the chat box, and the assistant updates the form through backend tool calls.

## Backend Internal Working

The backend is a FastAPI app.

Key files:

- `backend/app/main.py`: API routes, CORS setup, startup database initialization, and error handling.
- `backend/app/agent.py`: LangGraph workflow, session draft handling, tool-result merging, and save orchestration.
- `backend/app/tools.py`: five CRM tools exposed to the LLM.
- `backend/app/schemas.py`: Pydantic request, response, draft, and tool-call models.
- `backend/app/database.py`: SQLAlchemy model, MySQL engine, table creation, and upsert logic.
- `backend/app/config.py`: environment variable loading for Groq, database, and frontend origin.

On backend startup:

1. `get_settings()` reads `backend/.env`.
2. FastAPI configures CORS with `FRONTEND_ORIGIN`.
3. SQLAlchemy creates an engine using `DATABASE_URL`.
4. `init_db()` creates the `interactions` table if it does not already exist.
5. `agent_service` is initialized and compiles the LangGraph workflow.

## API Lifecycle

### Health Check

`GET /api/health`

Returns:

- API status.
- Current Groq model name.

This is useful for confirming the backend started and loaded the expected model.

### Chat Request

`POST /api/chat`

Request body:

```json
{
  "session_id": "browser-session-id",
  "message": "Today I met with Dr. Smith and discussed product X..."
}
```

Backend lifecycle:

1. FastAPI validates the request with `ChatRequest`.
2. A SQLAlchemy database session is opened through `get_db()`.
3. `agent_service.handle_message()` receives the session ID and user message.
4. The current draft is loaded from `agent_service.sessions`.
5. A system prompt is built with the current draft JSON and today's date.
6. LangGraph sends the system prompt and user message to the Groq model.
7. The model either calls a CRM tool or returns a direct answer.
8. If a tool is called, LangGraph executes it through `ToolNode`.
9. Tool output is parsed as JSON.
10. The patch is merged into the draft.
11. If the tool marks `should_save`, the draft is persisted to MySQL.
12. A response is returned with assistant text, updated draft, and tool-call activity.

Abbreviated response body:

```json
{
  "session_id": "browser-session-id",
  "assistant": "Interaction details extracted into the form.",
  "draft": {
    "hcp_name": "Dr. Smith",
    "interaction_date": "2026-07-13",
    "interaction_type": "in-person visit",
    "product_discussed": "Product X",
    "sentiment": "Positive",
    "saved": false
  },
  "tool_calls": [
    {
      "name": "log_interaction",
      "action": "create_draft",
      "message": "Interaction details extracted into the form.",
      "patch": {
        "hcp_name": "Dr. Smith",
        "product_discussed": "Product X",
        "sentiment": "Positive"
      }
    }
  ]
}
```

### Draft Reset

`POST /api/sessions/{session_id}/reset`

This clears the in-memory draft for the current session and returns a fresh empty draft.

## LangGraph Lifecycle

The graph in `backend/app/agent.py` has four main nodes:

```text
START
  |
  v
agent
  |
  +-- if tool call exists --> tools --> apply_tool_results --> respond --> END
  |
  +-- if no tool call -----> END
```

### 1. Agent Node

The `agent` node calls Groq with the system prompt, current draft, user message, and available CRM tools.

The model decides whether the message requires a tool. Examples:

- A new visit note should call `log_interaction`.
- A correction should call `edit_interaction`.
- Material/sample updates should call `record_materials`.
- Follow-up planning should call `plan_follow_up`.
- Saving/submitting should call `save_interaction`.

### 2. Tool Node

The `tools` node executes the selected LangChain tool.

Each tool returns a JSON string with:

- `name`: tool name.
- `action`: business action performed.
- `message`: human-readable activity text.
- `patch`: structured field updates.
- `metadata`: merge or save instructions.

### 3. Apply Tool Results Node

The `apply_tool_results` node reads each `ToolMessage`, parses the JSON payload, and applies it to the draft.

Merge behavior:

- Normal fields replace the previous value.
- `materials_shared` and `samples_provided` are merged without duplicates when marked as merge fields.
- Explicitly cleared fields are set to `None` or an empty list.
- `updated_at` is refreshed after every tool patch.

### 4. Respond Node

The `respond` node asks the model to produce a concise assistant response based on:

- The original user message.
- The tool events that ran.
- The current draft after patching.

The response is returned to the frontend and displayed in the chat.

## Tool Lifecycle

The backend exposes exactly five CRM tools.

### `log_interaction`

Used for creating the main interaction draft from a natural-language visit note.

Typical fields:

- HCP name.
- Interaction date.
- Interaction type.
- Product discussed.
- Sentiment.
- Outcome status.
- Materials shared.
- Samples provided.
- Summary.
- Attendees.

### `edit_interaction`

Used when the user corrects or updates existing draft details.

It preserves previous draft values unless the user explicitly changes or clears them.

### `record_materials`

Used when the user mentions brochures, studies, samples, starter kits, digital assets, or consent.

It merges new materials and samples with the existing draft lists.

### `plan_follow_up`

Used when the user asks to schedule or define the next action.

Typical fields:

- Follow-up date.
- Follow-up type.
- Follow-up owner.
- Next steps.
- Priority.
- Outcome status.

### `save_interaction`

Used only when the user asks to save, submit, or finalize.

It marks the tool payload with `should_save=true`, which tells the backend to persist the draft through SQLAlchemy.

## Draft Lifecycle

Each browser session has a draft stored in memory in `agent_service.sessions`.

Draft states:

1. Empty draft: created when the app starts or reset is clicked.
2. Working draft: updated by tool patches as the user chats.
3. Dirty draft: `saved=false` after new edits.
4. Saved draft: `saved=true` after `save_interaction` persists it.

Important behavior:

- Drafts are keyed by `session_id`.
- Drafts are not manually edited through the UI.
- Drafts remain in backend memory while the server process is running.
- Restarting the backend clears in-memory session drafts.
- Saved records remain in MySQL.

## Database Lifecycle

The SQL table is represented by the `Interaction` SQLAlchemy model.

When saving:

1. The current `InteractionDraft` is passed to `upsert_interaction()`.
2. If `draft.interaction_id` exists, SQLAlchemy loads that record and updates it.
3. If no record exists, SQLAlchemy creates a new `Interaction`.
4. ISO date strings are converted into Python `date` objects.
5. JSON list fields are stored in MySQL JSON columns.
6. The transaction is committed.
7. SQLAlchemy refreshes the saved object.
8. The saved database ID is copied back into `draft.interaction_id`.
9. The draft is marked as `saved=true`.

## Error Lifecycle

The backend converts common failure cases into HTTP errors:

- Missing `GROQ_API_KEY`: returns a configuration error.
- Groq API/model/auth failures: returned as a Groq API error.
- Database failures: returned as a database operation error.

The frontend catches failed chat requests in `sendMessage`.

If the backend provides a `detail` message, the frontend displays that exact detail in the chat pane. This makes configuration issues visible instead of silently failing.

## Configuration Lifecycle

Backend configuration comes from `backend/.env`.

Required values:

```text
GROQ_API_KEY=your_real_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
DATABASE_URL=mysql+pymysql://hcp_user:hcp_password@localhost:3306/hcp_crm
FRONTEND_ORIGIN=http://localhost:5173
```

Frontend configuration comes from `frontend/.env`.

```text
VITE_API_URL=http://localhost:8000
```

The `.env` files are ignored by Git so secrets are not committed.

## End-to-End Demo Lifecycle

Use this sequence to demonstrate the complete lifecycle:

1. New interaction:

```text
Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive and I shared the brochures.
```

Expected result: `log_interaction` creates the draft and fills the main form fields.

2. Correction:

```text
Sorry, the name was actually Dr. John and the sentiment was negative.
```

Expected result: `edit_interaction` updates only the corrected fields.

3. Materials and samples:

```text
I also emailed the clinical study and provided two starter samples with consent confirmed.
```

Expected result: `record_materials` merges the new material and sample values.

4. Follow-up:

```text
Schedule a high-priority follow-up call next Friday with me as the owner.
```

Expected result: `plan_follow_up` creates follow-up details and priority.

5. Save:

```text
Save this interaction.
```

Expected result: `save_interaction` saves the current draft to MySQL and returns a saved interaction ID.

## Design Notes

- The read-only form is intentional because the challenge asks for an AI-first CRM flow.
- The assistant is the only writer to the form state.
- The backend uses structured tools so the LLM does not directly mutate the database.
- The save action is explicit; drafts are not persisted until the user asks to save.
- MySQL is the long-term storage layer, while backend session memory is only temporary draft state.
