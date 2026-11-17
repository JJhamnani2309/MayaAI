# Cloud API Setup Guide

Maya now supports **100+ LLM providers** through LiteLLM in addition to local Ollama models!

## Supported Providers

Maya uses [LiteLLM](https://github.com/BerriAI/litellm) which automatically detects the provider from the model name. **No provider-specific configuration needed!**

**Supported providers include:**
- **OpenAI** (GPT-4, GPT-3.5, GPT-4 Turbo, o1, etc.)
- **Anthropic** (Claude 3.5 Sonnet, Claude 3 Opus, Claude 3 Haiku, etc.)
- **Google** (Gemini Pro, Gemini 1.5 Pro, etc.)
- **Cohere** (Command R, Command R+, etc.)
- **Mistral AI** (Mistral Large, Mistral Medium, etc.)
- **Groq** (Llama 3, Mixtral, Gemma, etc.)
- **Together AI** (100+ open models)
- **Perplexity** (sonar models)
- **Replicate** (custom models)
- **Azure OpenAI**, **AWS Bedrock**, **Vertex AI**
- And 90+ more providers!

## Installation

### Install LiteLLM

```bash
cd backend
pip install litellm
```

Or install all dependencies:
```bash
pip install -r requirements.txt
```

That's it! No provider-specific SDKs needed.

## Using Cloud Models

### Through the UI

1. **Start Maya** (if not already running):
   ```bash
   ./start-dev.sh
   ```

2. **Open the sidebar** (☰ button in top-left)

3. **Expand "Cloud API" section**

4. **Click "+ Add API Key"**

5. **Fill in the details:**
   - **Name**: A friendly name (e.g., "OpenAI Key", "Anthropic Key")
   - **Provider**: Select the provider (used for organization only)
   - **API Key**: Your API key from the provider
   - **Models**: Comma-separated model names (see below for examples)

6. **Click "Add"**

7. **Select a model** from the dropdown

8. **Start chatting!** The active model indicator at the top will show a ☁️ icon

### Switching Between Local and Cloud

- **Local (Ollama)**: Expand "Local Model" section and select `qwen3:4b` or `qwen3.5:4b`
- **Cloud**: Expand "Cloud API" section and select any model you've configured

The active model is shown at the top of the sidebar with:
- 🖥️ Pink icon for local Ollama models
- ☁️ Green icon for cloud models

## Popular Model Names

LiteLLM automatically detects the provider from the model name!

### OpenAI
```
gpt-4, gpt-4-turbo, gpt-4o, gpt-3.5-turbo, o1-preview, o1-mini
```

### Anthropic
```
claude-3-5-sonnet-20241022, claude-3-opus-20240229, 
claude-3-sonnet-20240229, claude-3-haiku-20240307
```

### Google
```
gemini-pro, gemini-1.5-pro, gemini-1.5-flash
```

### Cohere
```
command-r-plus, command-r, command-light, command-nightly
```

### Mistral AI
```
mistral-large-latest, mistral-medium-latest, mistral-small-latest
```

### Groq (Fast inference)
```
llama-3.1-70b-versatile, llama-3.1-8b-instant, mixtral-8x7b-32768
```

### Together AI
```
meta-llama/Llama-3-70b-chat-hf, mistralai/Mixtral-8x7B-Instruct-v0.1
```

### Perplexity
```
sonar-small-chat, sonar-medium-chat, sonar-large-chat
```

**Tip:** Just use the exact model name from the provider's documentation. LiteLLM will figure it out!

## API Keys

### Where to Get API Keys

- **OpenAI**: https://platform.openai.com/api-keys
- **Anthropic**: https://console.anthropic.com/settings/keys
- **Google AI**: https://ai.google.dev/
- **Cohere**: https://dashboard.cohere.com/api-keys
- **Mistral**: https://console.mistral.ai/api-keys/
- **Groq**: https://console.groq.com/keys
- **Together AI**: https://api.together.xyz/settings/api-keys
- **Perplexity**: https://www.perplexity.ai/settings/api

### Security Notes

- API keys are stored locally in your browser
- Keys are sent from frontend to backend per-request (not stored on server)
- Never commit API keys to git or share them publicly
- You can delete API keys anytime from the UI

## Troubleshooting

### "Cloud providers require 'litellm' package"

Install LiteLLM:
```bash
cd backend
pip install litellm
```

### "API key is required"

Make sure you've:
1. Added an API key through the UI
2. Selected a model from that API key's dropdown
3. The API key is valid and not expired

### "Model not found" or authentication errors

- Double-check your API key is correct
- Verify the model name matches the provider's documentation
- Some models require special access (e.g., GPT-4, Claude Opus)

### Check Backend Logs

Monitor backend logs for detailed error messages:
```bash
tail -f backend.log
```

## Cost Considerations

- **Local Ollama**: Free, runs on your hardware
- **Cloud APIs**: Charged per token (varies by provider)
  - OpenAI GPT-4: ~$0.03/1K input tokens
  - Anthropic Claude 3.5 Sonnet: ~$0.003/1K input tokens
  - Groq: Very cheap (~$0.0001/1K tokens) with ultra-fast inference
  - Many providers offer free tiers!

**Tip:** Monitor usage on provider dashboards to avoid unexpected charges.

## Advanced: Custom Base URLs

LiteLLM supports custom base URLs for OpenAI-compatible APIs. To use them, prepend the model name:

```
# OpenRouter
openrouter/anthropic/claude-3.5-sonnet

# Ollama (if you want to use remote Ollama)
ollama/llama2

# Any OpenAI-compatible endpoint
openai/custom-model
```

You'll need to set the appropriate API base URL in environment variables or LiteLLM config.

## Features

- ✅ **100+ providers** with a single implementation
- ✅ Automatic provider detection from model name
- ✅ Switch between local and cloud models seamlessly
- ✅ Multiple API keys per provider
- ✅ Real-time streaming for all providers
- ✅ Unified error handling and logging
- ✅ Conversation history preserved across model switches
- ✅ Voice capabilities work with any LLM provider

Enjoy using Maya with any LLM provider! 🚀
