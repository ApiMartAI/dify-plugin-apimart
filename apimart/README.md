# APIMart chat for Dify

Add a text model to a Dify workflow with a per-model output limit. When you save a configuration, the plugin checks whether your key can access that specific chat model. It sends no prompt during this check. During generation it rejects requests that exceed your configured output limit before contacting APIMart.

## Setup

1. Install the APIMart model provider in a Dify workspace where you can manage plugins and models. For a development build, use the installation instructions in the [source repository](https://github.com/ApiMartAI/dify-plugin-apimart).
2. Sign in to the [APIMart key console](https://apimart.ai/keys). Create a dedicated API key and allow the desired chat model in its group and model restrictions. Copy the key once and keep it private.
3. In Dify settings, open **Model Providers**, find **APIMart**, and add a custom model. Enter an exact ID from the table below and paste the key into the secret field. No endpoint or organization ID is required.
4. Select a maximum of 512, 2048, 4096 or 8192 output tokens. Optionally choose an estimated output cost in USD. Save the model. If the key cannot see that model in the [catalog](https://docs.apimart.ai/en/api-reference/texts/models/list), check its restrictions before trying again.

## Usage and limits

Choose your saved model in an LLM node. Try the prompt `Reply with the word blue.` with `max_tokens` set to 32. Check the answer and inspect usage in the run details. The plugin is free to install. APIMart bills generation under your account terms. A successful catalog check does not confirm available credit.

The table gives the Gold base rates in USD per million tokens used for estimates, recorded on 2026-12-21. See each model page for current prices.

| Supported model ID | Input | Output |
| --- | ---: | ---: |
| [gpt-5.4](https://apimart.ai/model/llm/gpt-5.4) | 2 | 12 |
| [deepseek-v4.1-flash](https://apimart.ai/model/llm/deepseek-v4.1-flash) | 0.2286 | 0.9143 |
| [claude-sonnet-5-5](https://apimart.ai/model/llm/claude-sonnet-5-5) | 1.9 | 9.5 |

When you set an estimate the plugin divides it by the model's output rate per token, rounds down, and takes the smaller of this result and the token limit. For example, with `gpt-5.4`, 2048 tokens and USD 0.001, the maximum becomes 83 tokens. Choose a lower value in the LLM node if needed. Revisit existing nodes after lowering the limit.

This limits the requested `max_tokens` for one generation. The estimate excludes input, cache adjustments, tier differences, retries and other calls. Actual rates and model behavior can change. Check APIMart usage for the billed amount. There is no automatic retry or model substitution.

The provider exposes a 64,000-token context setting, text messages, streaming and non-streaming replies, and up to four stop sequences. Attachments, tool calls, and arbitrary completion parameters are unsupported.

## Connection requirements

Allow outbound HTTPS on port 443 to `api.apimart.ai`. The plugin uses `GET /v1/models?expand=category&category=chat` for validation and [`POST /api/v1/chat/completions`](https://docs.apimart.ai/en/api-reference/texts/general/chat-completions-nostream) for generation. It refuses redirects and custom destinations. Connection and read timeouts are 4 and 12 seconds for catalog checks and 8 and 120 seconds for chat. Read timeouts apply between reads.

For HTTP 401 or 403, check your key and model access. For HTTP 429, check your rate limits before retrying. For interrupted streams, check usage first. Never include your key or private prompts in a support request.

See [PRIVACY.md](PRIVACY.md) for the data flow. Contact wangsan@apimart.ai for help.
