from pathlib import Path

p = Path("src/school_portraits/module2.py")
t = p.read_text()

start = t.index("def live_judge() -> Agent:")
end = t.index("def receipts(")
new_block = '''def build_judge(model) -> Agent:
    """The picture judge for any chat model.

    Gemma's chat template accepts at most one system message, and only first. The course
    version sent two in a row (``instructions=`` plus the schema prompt that PromptedOutput
    adds), which Token Factory rejects with "Conversation roles must alternate". So this agent
    has no instructions, and NativeOutput passes the schema through ``response_format``: the
    request is a single user turn (see ``judge_prompt``).
    """
    return Agent(model, output_type=NativeOutput(Review), model_settings={"temperature": 0})


def live_judge() -> Agent:
    return build_judge(judge_model())


def judge_prompt(brief: str, data: bytes) -> list:
    """The judge's whole input: instructions and brief as text, then the picture."""
    return [f"{INSTRUCTIONS}\\n\\n{brief}", BinaryContent(data=data, media_type="image/png")]


'''
t = t[:start] + new_block + t[end:]
t = t.replace(
    """            run = await judge.run(
                [brief, BinaryContent(data=data, media_type="image/png")], usage=usage
            )""",
    """            run = await judge.run(judge_prompt(brief, data), usage=usage)""",
)
t = t.replace("PromptedOutput, ", "NativeOutput, ")
p.write_text(t)
