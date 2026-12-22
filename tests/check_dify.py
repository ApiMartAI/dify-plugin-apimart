"""Local SDK checks. Run with Python 3.12 in the temporary Dify SDK virtualenv."""
from pathlib import Path
import os
import sys
import json
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT / 'apimart')
sys.path.insert(0, os.getcwd())
from dify_plugin import DifyPluginEnv
from dify_plugin.core.plugin_registration import PluginRegistration
from dify_plugin.entities.model import ModelType
from dify_plugin.errors.model import CredentialsValidateFailedError, InvokeError
from dify_plugin.entities.model.message import UserPromptMessage, TextPromptMessageContent
import requests
from access import LIST_URL

REG = PluginRegistration(DifyPluginEnv())
MODEL = REG.get_model_instance("apimart", ModelType.LLM)
NAME = "deepseek-v4.1-flash"
CREDS = dict(api_key="offline-placeholder", output_cap="512")
CHAT = {"id": NAME, "category": "chat"}
MESSAGES = [UserPromptMessage(content="Hello")]


def response(body, code=200, stream=False):
    r = requests.Response()
    r.status_code = code
    r.headers["Content-Type"] = "text/event-stream" if stream else "application/json"
    r._content = (body if stream else json.dumps(body)).encode()
    r._content_consumed = True
    r.encoding = "utf-8"
    return r


class TestAPIMart(unittest.TestCase):
    def setUp(self):
        # Fail if any unmocked HTTP request would go out.
        p = patch("requests.sessions.Session.request", side_effect=AssertionError("unexpected network access"))
        p.start()
        self.addCleanup(p.stop)

    def test_registration(self):
        self.assertIsNotNone(REG.get_model_provider_instance("apimart"))
        self.assertEqual(type(MODEL).__name__, "APIMartChat")
        self.assertEqual({m["id"] for m in json.loads(Path("catalog.json").read_text())},
                         {"gpt-5.4", NAME, "claude-sonnet-5-5"})
        for profile in json.loads(Path("catalog.json").read_text()):
            entry = MODEL.get_customizable_model_schema(profile["id"], CREDS)
            self.assertEqual([(r.name, r.max) for r in entry.parameter_rules], [("max_tokens", 512)])
            self.assertEqual(float(entry.pricing.output), profile["output"])

    def test_validate_without_chat(self):
        with patch("requests.get", return_value=response({"data": [CHAT]})) as get:
            MODEL.validate_credentials(NAME, CREDS)
            self.assertEqual(get.call_args.args, (LIST_URL,))
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer offline-placeholder")

    def test_reject_wrong_scope(self):
        for data in ([], [{"id": NAME, "category": "image"}], [dict(CHAT, id="gpt-5.4")], None):
            with patch("requests.get", return_value=response({"data": data})):
                with self.assertRaises(CredentialsValidateFailedError):
                    MODEL.validate_credentials(NAME, CREDS)

    def test_catalog_failures(self):
        for code in [301, 401, 403, 429, 500]:
            with patch("requests.get", return_value=response({"error": "offline-placeholder"}, code)):
                with self.assertRaises(CredentialsValidateFailedError) as err:
                    MODEL.validate_credentials(NAME, CREDS)
                self.assertNotIn("offline-placeholder", str(err.exception))

    def test_bad_config(self):
        for creds in [{}, dict(CREDS, output_cap="99999"), dict(CREDS, api_key="a\nb")]:
            with self.assertRaises(CredentialsValidateFailedError):
                MODEL.validate_credentials(NAME, creds)
        with self.assertRaises(CredentialsValidateFailedError):
            MODEL.validate_credentials("other", CREDS)

    def test_budget_and_request_boundaries(self):
        for params in [{"max_tokens":513},{"max_tokens":0},{"max_tokens":True},{"model":"other"},
                       {"max_completion_tokens":99999},{"stream":False},{"extra_headers":{"dummy":"test"}}]:
            with self.assertRaises(InvokeError):
                MODEL._invoke(NAME, CREDS, MESSAGES, params)

    def test_provider_failure(self):
        with patch("requests.post", return_value=response({"error":"offline-placeholder"}, 403)):
            with self.assertRaises(InvokeError) as err:
                MODEL._invoke(NAME, CREDS, MESSAGES, {}, stream=False)
            self.assertNotIn("offline-placeholder", str(err.exception))

    def test_chat(self):
        result = {"id":"test", "model":NAME, "object":"chat.completion", "created":1,
                  "choices":[{"message":{"role":"assistant","content":"hello"},"index":0,"finish_reason":"stop"}],
                  "usage":{"prompt_tokens":30,"completion_tokens":5,"total_tokens":35}}
        with patch("requests.post",return_value=response(result)) as post:
            out=MODEL.invoke(model=NAME,credentials=dict(CREDS, endpoint_url="https://invalid.example/"),
                             prompt_messages=MESSAGES,model_parameters={"max_tokens":48},stream=False)
            out, = list(out)
            self.assertEqual(out.delta.message.content, "hello")
            self.assertEqual(out.delta.usage.total_tokens, 35)
            self.assertEqual(post.call_args.args[0], "https://api.apimart.ai/api/v1/chat/completions")
            data=json.loads(post.call_args.kwargs["data"])
            self.assertEqual(data["max_tokens"],48)
            self.assertEqual(data["model"],NAME)
            self.assertFalse(data["stream"])

    def test_stream(self):
        parts=[{"id":"test","model":NAME,"object":"chat.completion.chunk","created":1,
                "choices":[{"index":0,"delta":{"role":"assistant","content":"hi"},"finish_reason":None}]},
               {"id":"test","model":NAME,"object":"chat.completion.chunk","created":1,
                "choices":[{"index":0,"delta":{},"finish_reason":"stop"}],
                "usage":{"prompt_tokens":11, "completion_tokens":3,"total_tokens":14}}]
        events="".join("data: "+json.dumps(item)+"\n\n" for item in parts)+"data: [DONE]\n\n"
        with patch("requests.post",return_value=response(events,stream=True)) as post:
            out=list(MODEL.invoke(model=NAME,credentials=CREDS,prompt_messages=MESSAGES,
                                  model_parameters={"max_tokens":128},stream=True))
            self.assertIn("hi","".join(chunk.delta.message.content or "" for chunk in out))
            self.assertTrue(json.loads(post.call_args.kwargs["data"])["stream"])

    def test_cost_limits(self):
        for model, expected in [("gpt-5.4", 83), (NAME, 1093), ("claude-sonnet-5-5", 105)]:
            creds = dict(CREDS, output_cap="4096", output_estimate="0.001")
            rule, = MODEL.get_customizable_model_schema(model, creds).parameter_rules
            self.assertEqual(rule.max, expected)
            self.assertEqual(rule.default, min(expected, 512))
            with self.assertRaises(InvokeError):
                MODEL._invoke(model, creds, MESSAGES, {"max_tokens": expected + 1})
            with patch("requests.post", return_value=response({}, 403)) as post:
                with self.assertRaises(InvokeError):
                    MODEL._invoke(model, creds, MESSAGES, {})
                self.assertEqual(json.loads(post.call_args.kwargs["data"])["max_tokens"], expected)

    def test_token_limit_wins_and_price_input_is_restricted(self):
        creds = dict(CREDS, output_estimate="0.025")
        rule, = MODEL.get_customizable_model_schema(NAME, creds).parameter_rules
        self.assertEqual(rule.max, 512)
        for cost in ("0", "unlimited", 55, "-1"):
            with self.assertRaises(CredentialsValidateFailedError):
                MODEL.validate_credentials(NAME, dict(CREDS, output_estimate=cost))

    def test_text_only(self):
        from dify_plugin.entities.model.message import ImagePromptMessageContent
        image = ImagePromptMessageContent(format="png", url="https://invalid.example/file.png",
                                          mime_type="image/png", detail="low")
        with self.assertRaises(InvokeError):
            MODEL._invoke(NAME, CREDS, [UserPromptMessage(content=[image])], {})
        with self.assertRaises(InvokeError):
            MODEL._invoke(NAME, CREDS, MESSAGES, {}, tools=["tool"])
        with self.assertRaises(InvokeError):
            MODEL._invoke(NAME, CREDS, MESSAGES, {}, stop=["x"] * 5)

    def test_redirect_not_followed(self):
        msg = UserPromptMessage(content=[TextPromptMessageContent(data="text")])
        with patch("requests.post", return_value=response({}, 307)) as post:
            with self.assertRaises(InvokeError):
                MODEL._invoke(NAME, CREDS, [msg], {}, stop=["END"], user="local-user")
            self.assertFalse(post.call_args.kwargs["allow_redirects"])
            self.assertEqual(post.call_args.kwargs["timeout"], (8, 120))
            body = json.loads(post.call_args.kwargs["data"])
            self.assertEqual(body["messages"], [{"role": "user", "content": "text"}])
            self.assertEqual(body["stop"], ["END"])
            self.assertNotIn("user", body)

    def test_stream_errors_are_redacted(self):
        events = 'data: {"error":"offline-placeholder"}\n\n'
        with patch("requests.post", return_value=response(events, stream=True)):
            with self.assertRaises(InvokeError) as err:
                list(MODEL._invoke(NAME, CREDS, MESSAGES, {}, stream=True))
            self.assertNotIn("offline-placeholder", str(err.exception))

    def test_transport_errors_are_redacted(self):
        with patch("requests.post", side_effect=requests.Timeout("offline-placeholder")):
            with self.assertRaises(InvokeError) as err:
                MODEL._invoke(NAME, CREDS, MESSAGES, {}, stream=False)
            self.assertNotIn("offline-placeholder", str(err.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
