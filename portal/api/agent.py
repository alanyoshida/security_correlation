"""Ontology test with an LLM agent (spec ontology-tests, "Teste com agente de LLM"; design P7).

The agent is Claude through the Messages API with tool use. It answers the
question of a test case using three read-only tools that wrap context/tools.py:

  resolve_observable(type, value, at, network, scope)
  traverse(pattern, start, at)
  search_facts(pattern, traversal_id)

The proposal is not a tool argument: the server fixes it for each run (and, for
an edit proposal, the edited ontology folder), so the agent cannot choose what
it sees. No tool writes anything. Limits: 15 tool rounds and 3 minutes per run.
The whole transcript, with the calls, the answers and the token usage, is kept.

Without ANTHROPIC_API_KEY the agent is off and the portal says why.
Data leaves the machine: the tool results go to the Anthropic API. The spike only
has synthetic data; real data needs the security sign-off first.
"""
import json
import os
import time

from context.stores import config
from context.toolbox import Toolbox, spec  # noqa: F401  (Toolbox and spec are used by the endpoints and tests)

DEFAULT_MODEL = "claude-opus-5-5"
MAX_ROUNDS = 15
MAX_SECONDS = 180
MAX_TOKENS = 16000
EFFORT = "medium"
# Models that take the server-side refusal fallback ("default" routes by refusal category).
FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM = """You are an incident response analyst for a cloud security team.
You get one question about a security alert. Answer it with a remediation plan.

Use the tools to investigate: resolve the observable of the alert into entities,
traverse the investigation pattern from them, and search the facts (findings,
risks, incidents) linked to what the traversal reached.

Rules:
- Cite only entities, findings, risks and incidents that the tools returned, by their IDs.
- If a tool returns nothing for a step, say that the step found nothing; do not guess.
- If the observable resolves to more than one entity, say so and use the network or
  scope in the question to pick one; if the question has neither, stop and ask for it.
- Write the plan in the language of the question, with these parts: what the resource
  is and where it runs, the likely way in, containment, fix, blast radius through its
  identity, and the related risks and past incidents."""

# The agent of the portal uses three of the shared tools (context/toolbox.py), strict for the Messages API.
AGENT_TOOLS = ("resolve_observable", "traverse", "search_facts")
TOOLS = [{**spec(name), "strict": True} for name in AGENT_TOOLS]
TOOL_NAMES = {t["name"] for t in TOOLS}


def settings():
    """{enabled, reason, model}. The agent is on only with an API key."""
    c = config()
    key = os.environ.get("ANTHROPIC_API_KEY") or c.get("ANTHROPIC_API_KEY")
    model = os.environ.get("ANTHROPIC_MODEL") or c.get("ANTHROPIC_MODEL") or DEFAULT_MODEL
    if not key:
        return {"enabled": False, "model": model,
                "reason": "ANTHROPIC_API_KEY is not set in .env; the other tests stay available"}
    return {"enabled": True, "model": model, "reason": None, "key": key}


def default_client(key):
    import anthropic
    return anthropic.Anthropic(api_key=key, max_retries=2)


def block_dict(block):
    return block.to_dict() if hasattr(block, "to_dict") else dict(block)


def usage_dict(usage):
    if usage is None:
        return {}
    data = usage.to_dict() if hasattr(usage, "to_dict") else dict(usage)
    return {k: v for k, v in data.items() if isinstance(v, (int, float, str)) or v is None}


def run_agent(question, toolbox, client, model=DEFAULT_MODEL, max_rounds=MAX_ROUNDS, max_seconds=MAX_SECONDS,
              clock=time.monotonic, system=SYSTEM, tools=None, finish=None, messages=None, pause=None, check_delivery=None, max_deliveries=3, **create):
    """Runs the tool loop. Returns {answer, stop, rounds, tool_calls, usage, transcript, model, seconds,
    delivery, rejected, messages, pending}.

    tools: the tool definitions offered (default: the three of the case agent). finish: the name of
    the delivery tool among them; calling it ends the run and its input becomes `delivery`. Without
    that call, delivery is None (the run is incomplete for the assistants).

    check_delivery: an optional function delivery -> list of problems. With problems, the delivery
    is refused: its tool_result goes back as an error with the list, the run goes on, and the
    attempt is kept in `rejected` ({delivery, problems}). After max_deliveries refused attempts the
    run stops with "delivery_limit".

    messages: a history to continue (the question is then None). pause: the name of a tool that
    stops the run to wait for a person (stop "waiting"); `pending` then holds its tool_use id, its
    input and the results of the other calls of that round. The caller resumes with
    messages + [{"role": "user", "content": pending results + the tool_result of the answer}].
    `messages` (plain dicts) is returned so that the caller can keep it. create: extra arguments of
    messages.create (for example cache_control).
    """
    tools = TOOLS if tools is None else tools
    names = {t["name"] for t in tools}
    start = clock()
    messages = list(messages) if messages is not None else [{"role": "user", "content": question}]
    pending = None
    transcript, tool_calls = [], []
    totals = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    rounds, answer, stop, delivery = 0, None, None, None
    rejected = []
    extra = {"betas": [FALLBACK_BETA], "fallbacks": "default"} if model in FALLBACK_MODELS else {}
    while True:
        remaining = max_seconds - (clock() - start)
        if remaining <= 0:
            stop = "time_limit"
            break
        response = client.beta.messages.create(
            model=model, max_tokens=MAX_TOKENS, system=system, tools=tools, messages=messages,
            output_config={"effort": EFFORT}, timeout=max(remaining, 1.0), **extra, **create)
        usage = usage_dict(getattr(response, "usage", None))
        for k in totals:
            totals[k] += usage.get(k) or 0
        content = list(response.content)
        transcript.append({"role": "assistant", "stop_reason": response.stop_reason,
                           "model": getattr(response, "model", model),
                           "content": [block_dict(b) for b in content], "usage": usage})
        if response.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": [block_dict(b) for b in content]})
            continue
        if response.stop_reason != "tool_use":
            stop = response.stop_reason
            answer = "\n".join(b.text for b in content if getattr(b, "type", None) == "text").strip() or None
            if stop == "refusal":
                details = getattr(response, "stop_details", None)
                stop = f"refusal ({getattr(details, 'category', None)})"
            break
        if rounds >= max_rounds:
            stop = "round_limit"
            break
        rounds += 1
        messages.append({"role": "assistant", "content": [block_dict(b) for b in content]})
        results, asked = [], None
        for block in content:
            if getattr(block, "type", None) != "tool_use":
                continue
            call = {"round": rounds, "name": block.name, "input": block.input}
            try:
                if block.name not in names:
                    raise ValueError(f"unknown tool {block.name}")
                if block.name == pause and asked is None and delivery is None:
                    asked = {"tool_use_id": block.id, "input": dict(block.input)}
                    call.update(output="waiting for the person", is_error=False)
                    tool_calls.append(call)
                    continue
                if block.name == finish:
                    problems = (check_delivery(dict(block.input)) or []) if check_delivery and delivery is None else []
                    if problems:
                        rejected.append({"delivery": dict(block.input), "problems": list(problems)})
                        text, is_error = ("Refused: fix these problems and deliver again.\n- "
                                          + "\n- ".join(problems)), True
                    else:
                        if delivery is None:
                            delivery = dict(block.input)
                        text, is_error = "received", False
                else:
                    output = toolbox.run(block.name, dict(block.input))
                    text, is_error = json.dumps(output, ensure_ascii=False, default=str), False
            except Exception as error:  # the agent sees the error and may try again
                text, is_error = f"Error: {error}", True
            call.update(output=text, is_error=is_error)
            tool_calls.append(call)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": text,
                            **({"is_error": True} if is_error else {})})
        if asked is not None and delivery is None:
            pending = {**asked, "results": results}
            transcript.append({"role": "user", "tool_results": [{"name": c["name"], "input": c["input"],
                                                                 "output": c["output"], "is_error": c["is_error"]}
                                                                for c in tool_calls if c["round"] == rounds]})
            stop = "waiting"
            answer = "\n".join(b.text for b in content if getattr(b, "type", None) == "text").strip() or None
            break
        if asked is not None:  # delivered in the same round: the question needs no answer
            results.append({"type": "tool_result", "tool_use_id": asked["tool_use_id"], "content": "not needed"})
        messages.append({"role": "user", "content": results})
        transcript.append({"role": "user", "tool_results": [{"name": c["name"], "input": c["input"],
                                                             "output": c["output"], "is_error": c["is_error"]}
                                                            for c in tool_calls if c["round"] == rounds]})
        if delivery is not None:
            stop = "delivered"
            answer = "\n".join(b.text for b in content if getattr(b, "type", None) == "text").strip() or None
            break
        if check_delivery and len(rejected) >= max_deliveries:
            stop = "delivery_limit"
            answer = "\n".join(b.text for b in content if getattr(b, "type", None) == "text").strip() or None
            break
    return {"answer": answer, "stop": stop, "rounds": rounds, "tool_calls": tool_calls, "usage": totals,
            "transcript": transcript, "model": model, "seconds": round(clock() - start, 1), "delivery": delivery,
            "rejected": rejected, "messages": messages, "pending": pending}


# --- endpoints -----------------------------------------------------------------------------------
from fastapi import APIRouter, Depends, HTTPException, Request  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from portal.api.auth import Person, require  # noqa: E402

router = APIRouter()


@router.get("/api/agent/status")
def status(request: Request, person: Person = Depends(require("reader"))):
    s = request.app.state.agent_settings()
    return {k: v for k, v in s.items() if k != "key"} | {"max_rounds": MAX_ROUNDS, "max_seconds": MAX_SECONDS,
                                                          "sends_data_to": "Anthropic API (synthetic data only)"}


class AgentRun(BaseModel):
    case: str = Field(min_length=1, max_length=40)
    proposal: str | None = Field(None, max_length=40)


def question_of(case):
    where = case.get("network") or case.get("scope")
    base = case.get("question") or "Investigue o alerta e proponha um plano de remediação."
    return (f"{base}\n\nAlerta: o endereço {case['observable']} se comunicou com um destino suspeito "
            f"em {case.get('at')}" + (f", na rede ou escopo {where}" if where else "")
            + f". Padrão de investigação: {case['pattern']}.")


@router.post("/api/agent/run", status_code=202)
def run(body: AgentRun, request: Request, person: Person = Depends(require("tester"))):
    """Runs the agent on a case without the proposal and, when given, with it; both go to the test results."""
    from portal.api.cases import list_cases
    from portal.api.graph import ontology_for
    from portal.api.proposals import start_job
    from portal.api.results import ontology_version

    s = request.app.state.agent_settings()
    if not s["enabled"]:
        request.app.state.audit.record(request, person, "refused", action="run_agent", target=body.case,
                                       detail=s["reason"])
        raise HTTPException(503, f"the agent is off: {s['reason']}")
    case = list_cases(request.app.state.workspace).get(body.case)
    if not case:
        raise HTTPException(404, f"no case {body.case}")
    client = request.app.state.agent_client(s["key"])
    state = request.app.state
    question = question_of(case)
    ontology_default = state.workspace.ontology

    def one(proposal):
        toolbox = Toolbox(state.new_graph(), state.new_facts(), proposal,
                          ontology_for(request, proposal) or ontology_default)
        r = run_agent(question, toolbox, client, model=s["model"])
        state.results.save({"kind": "agent", "case": case["id"], "proposal": proposal,
                            "ontology_version": ontology_version(state.workspace.root), "person": person.username,
                            "summary": r["stop"], "detail": {"question": question, **r}})
        return {"proposal": proposal, "answer": r["answer"], "stop": r["stop"], "rounds": r["rounds"],
                "usage": r["usage"], "seconds": r["seconds"],
                "tool_calls": [{"round": c["round"], "name": c["name"], "input": c["input"],
                                "is_error": c["is_error"]} for c in r["tool_calls"]]}

    def work():
        runs = {"without": one(None)}
        if body.proposal:
            runs["with"] = one(body.proposal)
        return {"case": case["id"], "question": question, "model": s["model"], **runs}

    return start_job(request, person, "run_agent", case["id"], work,
                     params={"proposal": body.proposal, "model": s["model"]})
