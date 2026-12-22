"""Text-only chat with APIMart key validation and per-model output limits."""
import json
from decimal import Decimal

import requests
from dify_plugin.entities.model.message import TextPromptMessageContent
from dify_plugin.errors.model import CredentialsValidateFailedError, InvokeError
from dify_plugin.interfaces.model.openai_compatible.llm import OAICompatLargeLanguageModel

from access import BASE, CATALOG, api_key, check_access


def settings(model, credentials):
    if model not in CATALOG:
        raise CredentialsValidateFailedError("Unsupported APIMart model ID.")
    rates = CATALOG[model]
    cap = str(credentials.get("output_cap", "2048"))
    if cap not in {"512", "2048", "4096", "8192"}:
        raise CredentialsValidateFailedError("Choose a supported output token limit.")
    limit = int(cap)
    estimate = credentials.get("output_estimate")
    if estimate not in (None, "", "off"):
        if estimate not in ("0.001", "0.005", "0.010", "0.025"):
            raise CredentialsValidateFailedError("Choose an available output cost estimate.")
        by_price = int(Decimal(estimate) * 1_000_000 // Decimal(str(rates["output"])))
        limit = min(limit, by_price)
    return dict(mode="chat", context_size=64000, max_tokens_to_sample=limit,
                function_calling_type="no_call", stream_function_calling="not_support",
                input_price=str(rates["input"]), output_price=str(rates["output"]),
                unit="0.000001", currency="USD")


def text_message(message):
    role = message.role.value
    if role not in ("user", "system", "assistant") or getattr(message, "tool_calls", None):
        raise InvokeError("APIMart accepts only system, user and assistant text.")
    content = message.content
    if isinstance(content, list) and all(isinstance(p, TextPromptMessageContent) for p in content):
        content = message.get_text_content()
    if not isinstance(content, str):
        raise InvokeError("Use text messages without file, image or audio attachments.")
    return {"role": role, "content": content}


def safe_stream(chunks):
    try:
        yield from chunks
    except Exception:
        raise InvokeError("APIMart stream interrupted. Check usage before retrying.") from None


class APIMartChat(OAICompatLargeLanguageModel):
    def validate_credentials(self, model, credentials):
        settings(model, credentials)
        check_access(credentials, model)

    def get_customizable_model_schema(self, model, credentials):
        cfg = settings(model, credentials)
        schema = super().get_customizable_model_schema(model, cfg)
        schema.parameter_rules = [r for r in schema.parameter_rules if r.name == "max_tokens"]
        for rule in schema.parameter_rules:
            rule.default = min(512, cfg["max_tokens_to_sample"])
        return schema

    def _invoke(self, model, credentials, prompt_messages, model_parameters,
                tools=None, stop=None, stream=True, user=None):
        if tools or not prompt_messages:
            raise InvokeError("Supply a text conversation without tools.")
        try:
            cfg = settings(model, credentials)
            key = api_key(credentials)
        except CredentialsValidateFailedError:
            raise InvokeError("Invalid APIMart model configuration.") from None
        params = model_parameters or {}
        limit = cfg["max_tokens_to_sample"]
        count = params.get("max_tokens", limit)
        if type(count) is not int or not 1 <= count <= limit:
            raise InvokeError(f"Choose max_tokens between 1 and {limit} for this APIMart model.")
        if set(params) - {"max_tokens"}:
            raise InvokeError("Only max_tokens is configurable.")
        payload = {"model": model, "messages": [text_message(m) for m in prompt_messages],
                   "stream": stream, "max_tokens": count}
        if stop:
            if not isinstance(stop, list) or len(stop) > 4 or not all(isinstance(s, str) for s in stop):
                raise InvokeError("Supply up to four text stop sequences.")
            payload["stop"] = stop

        try:
            response = requests.post(
                BASE + "/chat/completions",
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                data=json.dumps(payload).encode("utf-8"), stream=stream,
                timeout=(8, 120), allow_redirects=False,
            )
        except requests.RequestException:
            raise InvokeError("APIMart connection failed. Check network and usage before retrying.") from None
        if response.status_code != 200:
            response.close()
            raise InvokeError(f"APIMart returned HTTP {response.status_code}. Check model access and quota.")
        response.encoding = "utf-8"
        if stream:
            # The SDK's stream parser owns the response context until the iterator closes.
            return safe_stream(self._handle_generate_stream_response(model, cfg, response, prompt_messages))
        try:
            with response:
                return self._handle_generate_response(model, cfg, response, prompt_messages)
        except Exception:
            raise InvokeError("APIMart returned an unreadable completion. Check usage before retrying.") from None
