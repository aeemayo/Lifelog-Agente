# MongoDB MCP Setup

For the hackathon partner requirement, MongoDB MCP is attached to the deployed Vertex Agent Engine agent, not to this Flask app.

The production path is:

```text
User -> Flask chat UI -> Vertex Agent Engine -> MongoDB MCP on Cloud Run -> MongoDB Atlas
```

## Production Setup

1. Deploy the MongoDB MCP server to Cloud Run.
2. Store the MongoDB Atlas connection string in Secret Manager.
3. Copy the Cloud Run service URL.
4. In Google Agent Platform, add a tool with:

```text
MCP display name: MongoDB LifeLog MCP
Endpoint URL: https://YOUR-CLOUD-RUN-SERVICE/mcp
Authentication: None for a temporary demo, or the auth option configured for your service
```

Do not use a local VS Code MCP URL such as `http://127.0.0.1:PORT/mcp`; the deployed Google agent cannot reach your laptop.

## Cloud Run Deploy Example

```bash
gcloud run deploy mongodb-mcp \
  --project=lifelog-agent-496518 \
  --image=docker.io/mongodb/mongodb-mcp-server:latest \
  --region=us-west1 \
  --set-env-vars=MDB_MCP_TRANSPORT=http,MDB_MCP_HTTP_HOST=0.0.0.0,MDB_MCP_HTTP_PORT=8080,MDB_MCP_READ_ONLY=true \
  --set-secrets=MDB_MCP_CONNECTION_STRING=mongodb-uri:latest \
  --allow-unauthenticated
```

Use `MDB_MCP_READ_ONLY=true` for the first demo. Remove it only when you intentionally want the agent to write to MongoDB and your Atlas user has limited write permissions.

## Safety Notes

- Keep the Atlas URI in Secret Manager.
- Use the least-privilege MongoDB Atlas user you can.
- Prefer read-only MCP for demos unless write tools are required.
- Add authentication in front of Cloud Run before treating the MCP server as production-grade.
- Do not commit Atlas connection strings, service-account JSON files, or local MCP tokens.
