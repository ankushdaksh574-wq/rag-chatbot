"""Request-local accounting for Groq chat completions."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import uuid4

from groq import DefaultHttpxClient


@dataclass
class CallUsage:
    calls: int = 0
    retries: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    reported_calls: int = 0
    http_attempts: int = 0

    def count_attempt(self, request):
        self.http_attempts += 1
        if request.headers.get("x-stainless-retry-count", "0") != "0":
            self.retries += 1

    @contextmanager
    def client(self):
        self.calls += 1
        with DefaultHttpxClient(event_hooks={"request": [self.count_attempt]}) as client:
            yield client

    def record_response(self, response):
        usage = response.usage_metadata or {}
        raw = response.response_metadata.get("token_usage") or {}
        inputs = usage.get("input_tokens", raw.get("prompt_tokens"))
        outputs = usage.get("output_tokens", raw.get("completion_tokens"))
        if inputs is not None and outputs is not None:
            self.input_tokens += inputs
            self.output_tokens += outputs
            self.reported_calls += 1


@dataclass
class QuestionUsage:
    request_id: str = field(default_factory=lambda: uuid4().hex)
    answer: CallUsage = field(default_factory=CallUsage)
    followup: CallUsage = field(default_factory=CallUsage)

    def summary(self):
        phases = (self.answer, self.followup)
        inputs = sum(p.input_tokens for p in phases)
        outputs = sum(p.output_tokens for p in phases)
        return {
            "request_id": self.request_id,
            "answer_calls": self.answer.calls,
            "followup_calls": self.followup.calls,
            "http_attempts": sum(p.http_attempts for p in phases),
            "retries": sum(p.retries for p in phases),
            "input_tokens": inputs,
            "output_tokens": outputs,
            "total_tokens": inputs + outputs,
            "calls_without_usage": sum(p.calls - p.reported_calls for p in phases),
        }
