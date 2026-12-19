# Relay AI Assistant

Run the live application from this branch with Docker Desktop or Docker Engine and Compose.

```sh
git clone --branch feature/relay-ai-assistant --single-branch https://github.com/Devendra-Chaurasiya/graphana-test.git
cd graphana-test
docker compose -f compose.relay.yaml up -d --build
```

Open [Relay](http://localhost:8080) and try **GitHub commits** without a key. To ask AI questions, open **Settings**, enter your own OpenAI key, check model access and save. See the **[Relay setup and contributor guide](docs/relay.md)** for RAG, MCP tools, credentials, troubleshooting and tests.

**Automatic GitHub writes** are enabled for Agent mode with a saved personal access token. Limit the token to your intended repository. Relay checks each result and reports it in the [MCP dashboard](http://localhost:3000/d/relay-mcp/relay-mcp).

Relay uses `Devendra-Chaurasiya/graphana-test` for unspecified requests. Check the GitHub target shown in the header. To use another project, select it during GitHub connection.
