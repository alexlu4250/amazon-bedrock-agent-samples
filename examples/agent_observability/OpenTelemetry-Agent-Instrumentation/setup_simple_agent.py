"""One-shot POC: create a Bedrock Agent + Lambda tool, and write the
agent IDs back into config.json for main.py to pick up.

Run once: `python setup_simple_agent.py`
Then:     `python main.py`

Re-run anytime to recreate the agent (force_recreate=True).
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]  # examples/agent_observability/<this> -> repo root

sys.path.append(str(REPO_ROOT))
sys.path.append(str(REPO_ROOT / "src"))

# The repo already ships a stub Lambda we can reuse.
SRC_LAMBDA = REPO_ROOT / "examples" / "sdk" / "lambda_lookup_user_profile.py"
DST_LAMBDA = HERE / "lambda_lookup_user_profile.py"
if not DST_LAMBDA.exists():
    shutil.copy(SRC_LAMBDA, DST_LAMBDA)

from src.utils.bedrock_agent import Agent  # noqa: E402

AGENT_NAME = "poc_user_profile_agent"
MODEL_ID = "us.anthropic.claude-3-5-haiku-20241022-v1:0"

Agent.set_force_recreate_default(True)
agent = Agent.create(
    name=AGENT_NAME,
    role="User profile lookup assistant",
    goal="Look up user profile data when asked",
    instructions=(
        "When the user asks about a user (by id), call the lookup_user_profile "
        "tool with that id and summarize the result. Otherwise answer normally."
    ),
    tool_code=str(DST_LAMBDA.name),
    tool_defs=[
        {
            "name": "lookup_user_profile",
            "description": "Return user profile JSON for the given user id.",
            "parameters": {
                "input_string": {
                    "description": "User id to look up",
                    "type": "string",
                    "required": True,
                }
            },
        }
    ],
    llm=MODEL_ID,
    verbose=True,
)

cfg_path = HERE / "config.json"
cfg = json.loads(cfg_path.read_text())
cfg["agent"]["agentId"] = agent.agent_id
cfg["agent"]["agentAliasId"] = agent.agent_alias_id
cfg["user"]["userId"] = cfg["user"].get("userId") or "poc-user"
cfg["user"]["agent_model_id"] = MODEL_ID
cfg["question"]["question"] = (
    "Look up the profile for user id 1234 and summarize what you find."
)
cfg_path.write_text(json.dumps(cfg, indent=2))

print("\n--- POC agent ready ---")
print(f"agentId      : {agent.agent_id}")
print(f"agentAliasId : {agent.agent_alias_id}")
print(f"model        : {MODEL_ID}")
print(f"config.json  : updated")
print("\nNext: python main.py")
