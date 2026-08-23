"""Planner agent. Input: raw user prompt. Output: structured spec dict."""

from app.agents.prompts.planner_prompt import PLANNER_SYSTEM_PROMPT, build_planner_prompt
from app.llm.client import generate_json


def run_planner(user_prompt: str) -> dict:
    prompt = build_planner_prompt(user_prompt)
    spec = generate_json(prompt, system=PLANNER_SYSTEM_PROMPT)
    return spec
