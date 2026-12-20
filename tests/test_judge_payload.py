"""The judge must send Gemma a single user turn: Token Factory rejects two system messages."""

import asyncio
import json

import httpx2
from openai import AsyncOpenAI
from pydantic_ai import PromptedOutput
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from school_portraits.module2 import INSTRUCTIONS, build_judge, judge_prompt

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
VERDICT = {"verdict": "PASS", "problems": [], "fix": ""}


def recording_model(sent: list[dict]) -> OpenAIChatModel:
    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        reply = {"role": "assistant", "content": json.dumps(VERDICT)}
        return httpx2.Response(
            200,
            json={
                "id": "x", "object": "chat.completion", "created": 0, "model": "m",
                "choices": [{"index": 0, "finish_reason": "stop", "message": reply}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )  # fmt: skip

    client = AsyncOpenAI(
        base_url="http://test/v1",
        api_key="k",
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return OpenAIChatModel("google/gemma-3-27b-it", provider=OpenAIProvider(openai_client=client))


def test_judge_request_is_one_user_turn():
    sent: list[dict] = []
    judge = build_judge(recording_model(sent))
    result = asyncio.run(judge.run(judge_prompt("Must show: a child.", PNG)))

    assert result.output.verdict == "PASS"
    messages = sent[0]["messages"]
    assert [m["role"] for m in messages] == ["user"]
    text = messages[0]["content"][0]["text"]
    assert text.startswith(INSTRUCTIONS) and text.endswith("Must show: a child.")
    assert "response_format" in sent[0]  # the schema travels natively, not as a second prompt


def test_course_version_sent_two_system_messages():
    """Documents the bug: instructions plus PromptedOutput gives two consecutive system turns."""
    from pydantic_ai import Agent

    from school_portraits.module2 import Review

    sent: list[dict] = []
    old = Agent(
        recording_model(sent), output_type=PromptedOutput(Review), instructions=INSTRUCTIONS
    )
    asyncio.run(old.run(judge_prompt("brief", PNG)[1:]))
    assert [m["role"] for m in sent[0]["messages"]][:2] == ["system", "system"]
