"""Use lesson 2.4's image review in a batch, keeping one usage receipt per attempt."""

import json
import os
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, model_validator
from pydantic_ai import Agent, BinaryContent, NativeOutput, RunUsage, UnexpectedModelBehavior

from school_portraits.paths import ROOT, RUNS

ENV_FILE = ROOT / ".env"
TRACES = RUNS / "judge"
VISION_MODEL = "google/gemma-3-27b-it"
INSTRUCTIONS = (
    "Review the illustration against the supplied brief. PASS only if everything "
    "under Must show is clearly visible and nothing under Must not show appears. "
    "Otherwise RETRY, list the problems and suggest a fix for the prompt."
)


class Review(BaseModel):
    """The Review from lesson 2.4, where it is defined in the notebook."""

    verdict: Literal["PASS", "RETRY"]
    problems: list[str]
    fix: str

    @model_validator(mode="after")
    def retry_says_what_to_change(self):
        if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
            raise ValueError("A RETRY needs at least one problem and a fix for the prompt.")
        return self


class LLMPrice(BaseModel):
    input_per_m: float
    output_per_m: float

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.input_per_m + tokens_out * self.output_per_m) / 1e6


def token_factory_model(model_name: str):
    """One model on Nebius Token Factory (copied from Module 2's agent_utils.py)."""
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    return OpenAIChatModel(
        model_name=model_name,
        provider=OpenAIProvider(
            base_url="https://api.tokenfactory.nebius.com/v1/",
            api_key=os.environ["NEBIUS_API_KEY"],
        ),
    )


def judge_model():
    key = dotenv_values(ENV_FILE).get("NEBIUS_API_KEY")
    if key:
        os.environ["NEBIUS_API_KEY"] = key
    elif not os.getenv("NEBIUS_API_KEY"):
        raise ValueError("Set NEBIUS_API_KEY in .env or in your environment.")
    return token_factory_model(VISION_MODEL)


async def check_judge_account() -> None:
    models = await judge_model().client.models.list()
    if VISION_MODEL not in {model.id for model in models.data}:
        raise ValueError(f"{VISION_MODEL} is unavailable on this account.")
    source = ".env" if dotenv_values(ENV_FILE).get("NEBIUS_API_KEY") else "kernel environment"
    print(f"Token Factory model access verified: {VISION_MODEL} (key from {source})")


def build_judge(model) -> Agent[None, Review]:
    """The picture judge for any chat model.

    Gemma's chat template accepts at most one system message, and only first. The course
    version sent two in a row (``instructions=`` plus the schema prompt that PromptedOutput
    adds), which Token Factory rejects with "Conversation roles must alternate". So this agent
    has no instructions, and NativeOutput passes the schema through ``response_format``: the
    request is a single user turn (see ``judge_prompt``).
    """
    return Agent(model, output_type=NativeOutput(Review), model_settings={"temperature": 0})


def live_judge() -> Agent[None, Review]:
    return build_judge(judge_model())


def judge_prompt(brief: str, data: bytes) -> list:
    """The judge's whole input: instructions and brief as text, then the picture."""
    return [f"{INSTRUCTIONS}\n\n{brief}", BinaryContent(data=data, media_type="image/png")]


def receipts(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


async def review_once(judge: Agent[None, Review], brief: str, data: bytes, path: Path) -> dict:
    """Recover a finished verdict and include token use from earlier interrupted attempts."""
    previous = receipts(path)
    if previous and previous[-1]["review"] is not None:
        return previous[-1]["review"]
    usage = RunUsage()
    result = None
    try:
        try:
            run = await judge.run(judge_prompt(brief, data), usage=usage)
            result = {
                "verdict": run.output.verdict,
                "reasons": run.output.problems,
                "fix": run.output.fix,
            }
        except UnexpectedModelBehavior as exc:
            result = {"verdict": "UNPARSEABLE", "reasons": [str(exc)]}
        result["tokens_in"] = usage.input_tokens + sum(r["tokens_in"] for r in previous)
        result["tokens_out"] = usage.output_tokens + sum(r["tokens_out"] for r in previous)
        return result
    finally:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as out:
            print(
                json.dumps(
                    {
                        "tokens_in": usage.input_tokens,
                        "tokens_out": usage.output_tokens,
                        "review": result,
                    }
                ),
                file=out,
            )
