"""Baseline: one ReAct agent with read-only tools. It proposes; it never executes."""
import os
from typing import Literal
from pydantic import BaseModel
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.chat_models import init_chat_model
from langchain_core.tools import tool
import sim

Service = Literal["api", "payments", "db", "cache"]

class Diagnosis(BaseModel):
    service: Service
    action: Literal[tuple(sim.ACTIONS)]
    evidence: str

def build_tools(sid):
    @tool
    def get_metrics(service: Service) -> dict:
        """Current metrics for api, payments, db or cache."""
        return sim.metrics(sid, service)
    @tool
    def get_logs(service: Service) -> list:
        """Recent log lines for a service."""
        return sim.logs(sid, service)
    @tool
    def get_deploys(service: Service) -> list:
        """Recent releases for a service."""
        return sim.deploys(sid, service)
    return [get_metrics, get_logs, get_deploys]

def diagnose(sid, model=None):
    llm = init_chat_model(model or os.getenv("MODEL", "groq:openai/gpt-oss-120b"), max_retries=6)
    agent = create_agent(llm, build_tools(sid),
                         system_prompt="You are an on-call engineer.\n" + sim.RUNBOOK
                         + "\nAlways finish by calling the Diagnosis tool, even for no_action. Never answer in plain text."
                         + " Before deciding, check metrics for all four services and logs for any that look unusual. Choose no_action only after that.",
                         response_format=ToolStrategy(Diagnosis))
    out = agent.invoke({"messages": [("user", "An alert fired for the shop. Investigate; it may be a false alarm.")]},
                       {"recursion_limit": 25})
    return out["structured_response"], out["messages"]
