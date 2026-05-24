# LifeLog Agent

A personal health & productivity coach you talk to in a chat UI. It logs your daily entries to MongoDB Atlas, spots trends, and generates weekly reviews — all powered by a Gemini agent on Vertex AI.

Built for the [Google Cloud Rapid Agent Hackathon](https://googlecloudrapidhackathon.devpost.com/) (MongoDB partner track).

## Quick start (local)

```bash
cp .env.example .env          # fill in your Atlas URI, Vertex endpoint, and GCP creds
pip install -r requirements.txt
python scripts/seed.py         # optional — pre-populate some demo logs
python run.py                  # opens on http://localhost:5000
```

## Deploy to Cloud Run

Everything is scripted — just set your GCP project ID in `deploy.sh` and run it:

```bash
bash deploy.sh
```

The script handles Artifact Registry, Secret Manager, image build, deploy, and IAM bindings. Make sure your Atlas cluster allows Cloud Run's egress IPs (or `0.0.0.0/0` for testing).

## How it works

| Layer | What it does |
|---|---|
| **Flask app** | Serves the chat UI, validates input, manages sessions |
| **Vertex AI Agent Engine** | Gemini-based agent that interprets natural language and calls tools |
| **MongoDB Atlas** | Stores daily logs, goals, and cached insights |

You chat with the agent in the browser. It figures out what you mean ("log today: slept 7 hrs, feeling happy, went for a run") and writes structured entries to Mongo. Ask it "how was my week?" and it pulls your data and summarises it.

## Example prompts

- "Let me log today's entry."
- "How has my week been so far?"
- "Generate my weekly review."

## MongoDB MCP

For the hackathon partner path using MongoDB MCP, see [docs/MONGODB_MCP.md](docs/MONGODB_MCP.md).

## License

MIT
