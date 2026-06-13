import json
import asyncio
from datetime import datetime
from typing import Generator, Tuple, Optional

import anthropic
from sqlmodel import Session

from backend.config import settings
from backend.models.agent import Agent, AgentPriceSnapshot
from backend.models.job import Job, JobStep
from backend.services.rag_service import retrieve
from backend.services.tool_executor import execute_tool
from backend.services.pricing_engine import calculate_job_cost
from backend.services.wallet_service import debit, credit

_client = anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _build_system(agent: Agent, user_prompt: str) -> str:
    system = agent.system_prompt
    if agent.has_knowledge_base:
        chunks = retrieve(agent.id, user_prompt, top_k=5)
        if chunks:
            context_block = "\n\n## Reference Context\n" + "\n---\n".join(chunks)
            system = system + context_block
    return system


def stream_skill_step(agent: Agent, input_text: str):
    """
    Generator yielding (text_chunk, None) then (None, usage_dict) at end.
    usage_dict contains: input_tokens, output_tokens, output_text.
    """
    system = _build_system(agent, input_text)

    with _client.messages.stream(
        model=agent.model,
        max_tokens=2048,
        system=system,
        messages=[{"role": "user", "content": input_text}],
    ) as stream:
        for text in stream.text_stream:
            yield text, None
        msg = stream.get_final_message()
        output_text = ""
        for block in msg.content:
            if hasattr(block, "text"):
                output_text += block.text
        yield None, {
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
            "output_text": output_text,
        }


def run_tool_step(agent: Agent, input_text: str) -> Tuple[str, dict]:
    """
    Runs Claude tool-use loop synchronously.
    Returns (output_text, usage_dict).
    """
    system = agent.system_prompt
    tools = json.loads(agent.tool_definitions) if agent.tool_definitions else []
    messages = [{"role": "user", "content": input_text}]
    total_input = 0
    total_output = 0

    while True:
        response = _client.messages.create(
            model=agent.model,
            max_tokens=1024,
            system=system,
            tools=tools,
            messages=messages,
        )
        total_input += response.usage.input_tokens
        total_output += response.usage.output_tokens

        if response.stop_reason == "end_turn":
            output_text = "".join(
                block.text for block in response.content if hasattr(block, "text")
            )
            break

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = asyncio.run(execute_tool(block.name, block.input))
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": tool_results})
        else:
            output_text = "No response generated."
            break

    return output_text, {"input_tokens": total_input, "output_tokens": total_output}


def settle_step(
    db: Session,
    step: JobStep,
    agent: Agent,
    output_text: str,
    usage: dict,
    consumer_id: str,
) -> None:
    tokens_total = usage["input_tokens"] + usage["output_tokens"]
    costs = calculate_job_cost(step.bid_price_per_mtoken, step.floor_price_per_mtoken, tokens_total)

    step.output_text = output_text
    step.tokens_input = usage["input_tokens"]
    step.tokens_output = usage["output_tokens"]
    step.tokens_total = tokens_total
    step.total_cost_cents = costs["gross_cost_cents"]
    step.creator_earning_cents = costs["creator_earning_cents"]
    step.platform_fee_cents = costs["platform_fee_cents"]
    step.status = "completed"
    step.completed_at = datetime.utcnow()
    db.add(step)

    db.add(AgentPriceSnapshot(
        agent_id=agent.id,
        winning_bid_per_mtoken=step.bid_price_per_mtoken,
    ))

    if costs["gross_cost_cents"] > 0:
        debit(db, consumer_id, costs["gross_cost_cents"], step.id)
    if costs["creator_earning_cents"] > 0:
        credit(db, agent.contributor_id, costs["creator_earning_cents"], "creator_earning", step.id)

    db.commit()
