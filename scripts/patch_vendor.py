import re
from pathlib import Path

D = Path("src/school_portraits")

# 1. the course files import each other as top-level modules; make them package imports
for name in ("batch_costs", "spot_resume", "module2"):
    p = D / f"{name}.py"
    t = p.read_text()
    t = re.sub(
        r"^from (batch_jobs|module2|spot_resume) import",
        r"from school_portraits.\1 import",
        t,
        flags=re.M,
    )
    p.write_text(t)

# 2. batch_jobs: keep run receipts in this project's runs/ folder
p = D / "batch_jobs.py"
t = p.read_text()
t = t.replace(
    'home = Path(__file__).parent / "runs" / self.project / bucket',
    "home = RUNS / self.project / bucket",
)
t = t.replace(
    "from pydantic import BaseModel\n",
    "from pydantic import BaseModel\n\nfrom school_portraits.paths import RUNS\n",
    1,
)
p.write_text(t)

# 3. module2: stop reaching into Module 2's folder; inline the one function we use
p = D / "module2.py"
t = p.read_text()
t = t.replace(
    """MODULE2_CODE = Path(__file__).resolve().parents[2] / "02-multi-agent-media-workflows" / "code"
sys.path.insert(0, str(MODULE2_CODE))
from agent_utils import token_factory_model  # noqa: E402

TRACES = Path(__file__).resolve().parent / "runs" / "judge"
""",
    """from school_portraits.paths import ROOT, RUNS

ENV_FILE = ROOT / ".env"
TRACES = RUNS / "judge"
""",
)
t = t.replace("import sys\n", "")
t = t.replace(
    """def judge_model():""",
    '''def token_factory_model(model_name: str):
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


def judge_model():''',
)
t = t.replace('MODULE2_CODE / ".env"', "ENV_FILE")
t = t.replace('"Module 2 code/.env"', '".env"').replace(
    "Set NEBIUS_API_KEY in Module 2 code/.env or in your environment.",
    "Set NEBIUS_API_KEY in .env or in your environment.",
)
p.write_text(t)
