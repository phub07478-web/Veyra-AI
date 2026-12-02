# Veyra AI

A minimal private chat webpage for your existing local Qwen / llama.cpp model.

## Run

1. Start your existing llama.cpp server on port `8010`.
2. Install Python 3.9+ if it is not already installed.
3. From this repository directory, run:

   ```bash
   python server.py
   ```

4. Open http://127.0.0.1:8090.

The webpage sends chat messages to the local proxy. The proxy forwards requests to:

`http://127.0.0.1:8010/v1/chat/completions`

## Configuration

Defaults can be changed with environment variables:

- `QWEN_CHAT_URL`: OpenAI-compatible chat-completions URL
- `QWEN_MODEL_ID`: model identifier sent to llama.cpp
- `QWEN_API_KEY`: optional API key
- `WEB_HOST` / `WEB_PORT`: webpage bind address and port

Or use command-line arguments:

```bash
python server.py --host 127.0.0.1 --port 8090 \
  --upstream http://127.0.0.1:8010/v1/chat/completions \
  --model huihui-qwen3.6-35b-a3b-q4_k
```

This server binds to localhost by default. It uses only Python's standard library; no extra packages or AI models are required.

The repository contains only a chat page and the local proxy needed to connect your existing model. It does not deploy the model or create a public endpoint.
