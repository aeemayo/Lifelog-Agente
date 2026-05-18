# LifeLog Agent

A personal health and productivity coach that logs daily entries, analyses trends, and generates weekly reviews using MongoDB Atlas. Built for the Google Cloud Rapid Agent Hackathon (MongoDB partner track).

## Setup Instructions

1. **Clone the repository** (if not already done).
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure Environment**:
   - Copy `.env.example` to `.env`
   - Fill in your MongoDB Atlas connection string (M0 free tier, database `lifelog_db`).
   - Fill in your Vertex Agent Engine query URL and Google service-account credentials.
4. **Seed the Database**:
   ```bash
   python scripts/seed.py
   ```
5. **Run the Application**:
   ```bash
   python run.py
   ```
6. **Open** `http://localhost:5000` in your browser.

## Example Prompts

Try these in the chat UI once the app is running:
- "Let me log today's entry."
- "How has my week been so far?"
- "Generate my weekly review."

## MongoDB MCP

For the hackathon partner path and local database inspection through VS Code Copilot or another MCP client, see [docs/MONGODB_MCP.md](docs/MONGODB_MCP.md).

## License

MIT
