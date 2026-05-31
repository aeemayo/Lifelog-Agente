# LifeLog Agent

LifeLog Agent is a personal health and productivity coach with a browser chat UI. It stores structured daily logs in MongoDB Atlas, exposes lightweight insight APIs, and forwards chat messages to a Gemini-powered Vertex AI Agent Engine endpoint.

Built for the [Google Cloud Rapid Agent Hackathon](https://googlecloudrapidhackathon.devpost.com/) MongoDB partner track.

## Features

- Chat UI served by Flask from `static/`
- Vertex AI Agent Engine integration with per-browser session caching
- MongoDB Atlas storage for logs, goals, and cached insights
- Public read APIs for recent logs and insight summaries
- Admin-protected log write/read endpoint
- Request rate limiting, origin checks, secure headers, and server-side session binding

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file:

```bash
MONGODB_URI="mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/?retryWrites=true&w=majority"
MONGODB_DB_NAME="lifelog_db"
FLASK_SECRET_KEY="replace-with-a-generated-secret"
VERTEX_AGENT_ENGINE_QUERY_URL="https://LOCATION-aiplatform.googleapis.com/v1/projects/PROJECT/locations/LOCATION/reasoningEngines/ENGINE:query"
APP_USERNAME="admin"
APP_PASSWORD="replace-with-a-strong-password"
ALLOWED_ORIGINS="http://localhost:5000"
DEFAULT_USER_ID="aeem"
```

Generate a Flask secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Run the app:

```bash
SEED_CONFIRM=lifelog-dev-seed python scripts/seed.py
python run.py
```

Open `http://localhost:5000`.

The seed step is optional and replaces existing demo data for `DEFAULT_USER_ID`. The app creates MongoDB indexes on startup when MongoDB is reachable. For local Vertex calls, authenticate with Google Application Default Credentials before chatting:

```bash
gcloud auth application-default login
```

## Configuration

| Variable | Required | Default | Description |
|---|---:|---|---|
| `MONGODB_URI` | Yes | none | MongoDB Atlas connection string. |
| `MONGODB_DB_NAME` | No | `lifelog_db` | Database used for `logs`, `goals`, and `insights`. |
| `FLASK_SECRET_KEY` | Yes | none | Flask session signing key. The app will not start without it. |
| `VERTEX_AGENT_ENGINE_QUERY_URL` | For chat | empty | Vertex AI Agent Engine `:query` URL. |
| `APP_USERNAME` | For admin APIs | empty | Basic auth username for `/logs`. |
| `APP_PASSWORD` | For admin APIs | empty | Basic auth password for `/logs`. |
| `ALLOWED_ORIGINS` | No | request host | Comma-separated origins allowed for mutating requests. |
| `DEFAULT_USER_ID` | No | `aeem` | Fallback user id used by configuration. |
| `AGENT_TIMEOUT_SECONDS` | No | `15` | Timeout for Vertex API calls. |
| `VERTEX_SESSION_CACHE_MAX` | No | `256` | Maximum cached Vertex sessions. |
| `MAX_CONTENT_LENGTH` | No | `16384` | Maximum request body size in bytes. |
| `RATE_LIMIT_REQUESTS` | No | `60` | Requests allowed per rate-limit window. |
| `RATE_LIMIT_WINDOW_SECONDS` | No | `60` | Rate-limit window length. |
| `MAX_LOGS_PER_USER_PER_DAY` | No | `10` | Per-user daily log write limit. |

## API

### `POST /chat`

Sends a message to the Vertex agent. The first valid `user_id` is bound to the browser session.

```json
{
  "user_id": "aeem",
  "message": "Log today: slept 7 hours, felt focused, drank 2 litres of water."
}
```

Response:

```json
{
  "response": "Saved today's log."
}
```

### `GET /api/logs`

Returns recent logs for a user.

```text
/api/logs?user_id=aeem&limit=30
```

### `GET /api/insights`

Returns aggregate stats and the latest log for a user.

```text
/api/insights?user_id=aeem&days=7
```

### `GET /logs`

Admin endpoint for recent logs. Requires HTTP Basic auth using `APP_USERNAME` and `APP_PASSWORD`.

```bash
curl -u "$APP_USERNAME:$APP_PASSWORD" "http://localhost:5000/logs?days=7"
```

### `POST /logs`

Admin endpoint for inserting a structured log. Requires HTTP Basic auth and `Content-Type: application/json`.

```bash
curl -u "$APP_USERNAME:$APP_PASSWORD" \
  -H "Content-Type: application/json" \
  -d '{"mood":"focused","energy":8,"sleep_hours":7,"exercise":true}' \
  http://localhost:5000/logs
```

### `GET /health`

Returns app and database health.

```json
{
  "status": "ok",
  "db": "connected"
}
```

## Data Model

Daily logs can include:

- `created_at`
- `sleep_hours`
- `mood`
- `energy`
- `exercise`
- `exercise_type`
- `water_litres`
- `notes`
- `tags`

Supported moods are `focused`, `anxious`, `tired`, `happy`, `neutral`, `stressed`, `calm`, and `sad`.

## Docker

Build and run locally:

```bash
docker build -t lifelog-agent .
docker run --rm -p 8080:8080 --env-file .env lifelog-agent
```

The container runs Gunicorn on port `8080`.

## Cloud Run

This repo includes a Dockerfile suitable for Cloud Run. A typical deployment flow is:

```bash
gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/REPOSITORY/lifelog-agent
gcloud run deploy lifelog-agent \
  --image REGION-docker.pkg.dev/PROJECT/REPOSITORY/lifelog-agent \
  --region REGION \
  --set-env-vars MONGODB_DB_NAME=lifelog_db,ALLOWED_ORIGINS=https://YOUR-SERVICE-URL \
  --set-secrets MONGODB_URI=mongodb-uri:latest,FLASK_SECRET_KEY=flask-secret-key:latest,APP_USERNAME=app-username:latest,APP_PASSWORD=app-password:latest
```

Store secrets such as Atlas connection strings, Flask secrets, admin passwords, and service-account credentials outside the repository.

## MongoDB MCP

For the hackathon partner track, MongoDB MCP is attached to the deployed Vertex Agent Engine agent rather than this Flask app. See [docs/MONGODB_MCP.md](docs/MONGODB_MCP.md) for the MCP setup notes and agent instructions.

## Project Structure

```text
app/
  agent.py       Vertex Agent Engine client
  config.py      Environment-backed configuration
  db.py          MongoDB access and aggregations
  routes.py      Flask routes and validation
  security.py    Auth, rate limiting, origin checks, headers
static/          Browser UI
scripts/seed.py  Optional demo data seeding
run.py           Local Flask entrypoint
Dockerfile       Production container entrypoint
```

## License

MIT
