# Models

The playground uses one chat provider and one embedder. There is no local model
runtime in the container.

## Chat

Pi talks to **Ollama Cloud directly** over its OpenAI-compatible API.

| Setting | Value |
|---|---|
| Provider id | `ollama-cloud` |
| Base URL | `https://ollama.com/v1` |
| API | `openai-completions` |
| Model | `deepseek-v4.1-flash` |
| Credential | `OLLAMA_API_KEY` |

The provider definition lives in `~/.pi/agent/models.json`; the default provider
and model live in `~/.pi/agent/settings.json`. The committed sources are
`tooling/config/pi/agent/models.json` and `settings.json`, which the entrypoint
seeds into the agent directory only when the file is missing.

No local binary, no `ollama serve`, and no `ollama signin` browser state is
involved. The credential is the API key.

To use another cloud model, pick an id from the cloud catalog and put it in the
model entry:

```bash
curl -s https://ollama.com/api/tags | jq -r '.models[].name'
```

Then set `defaultModel` in `~/.pi/agent/settings.json` to that id. The id is the
bare name; the `:cloud` suffix is a local-daemon alias and is not used here.

## Embeddings

The vector pipeline uses **`BAAI/bge-small-en-v1.5`** (384-dimensional vectors),
served by the Central KB embed-server over HTTP on port 9001.

| Source | Speed | How |
|---|---|---|
| embed-server HTTP sidecar | ~100ms | `host.containers.internal:9001` (or `EMBED_SERVER_URL`) |

There is no socket path and no Ollama fallback. If the embed-server is down,
embedding calls fail with `EmbeddingUnavailableError`; `search-kb` then has no
vector search, and the router is unaffected because it is lexical.

The single client is `tooling/embed/embedder.py`. Do not add a provider SDK
anywhere else.

> **Never mix embedding dimensions.** The index holds 384-dim `float32`
> vectors. A different model or dimension invalidates it; rebuild the index
> after changing the embedder. The router index is FTS5 and needs no rebuild
> for embedder changes.
