"""Assumption-based multi-agent research simulation.

No mentor-provided Module 8 notebook or specification was present in the
project files at implementation time. This module therefore implements a
transparent, deterministic orchestration assumption rather than claiming to
reproduce an unavailable design. The role sequence is Moderator -> Persona
Context -> Synthetic Participant -> Research Analyst -> Insight Synthesizer.
The participant response reuses Module 5; these are simulated roles, not
independent LLM agents.
"""

from __future__ import annotations

from modules.module5 import SyntheticInterviewEngine


AGENT_SPEC = (
    {
        "name": "Research Moderator",
        "responsibility": "Validates and forwards the research question without changing its intent.",
    },
    {
        "name": "Persona Context",
        "responsibility": "Summarizes the selected synthetic persona's existing research attributes.",
    },
    {
        "name": "Synthetic Participant",
        "responsibility": "Produces a persona-conditioned interview response through Module 5.",
    },
    {
        "name": "Research Analyst",
        "responsibility": "Relates the response to the persona's existing behaviour and decision style.",
    },
    {
        "name": "Insight Synthesizer",
        "responsibility": "Packages the simulated response and analyst interpretation as research hypotheses.",
    },
)


def run_multi_agent_interaction(
    persona: dict,
    research_question: str,
    seed: int | None = None,
) -> dict:
    """Run the documented role sequence for one synthetic persona."""
    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary.")
    if not isinstance(research_question, str) or not research_question.strip():
        raise ValueError("Research question cannot be empty.")

    question = research_question.strip()
    name = str(persona.get("name", "Synthetic user"))
    behaviour = str(persona.get("behavior", "Unspecified behaviour"))
    decision_style = str(persona.get("decision_style", "Unspecified decision style"))
    profile_context = (
        f"{name}: {behaviour}; {decision_style}; "
        f"segment {persona.get('customer_segment', 'not specified')}."
    )

    activities = [
        {
            "agent": AGENT_SPEC[0]["name"],
            "activity": "Forwarded the supplied research question.",
            "input": question,
            "output": question,
        },
        {
            "agent": AGENT_SPEC[1]["name"],
            "activity": "Prepared context from the selected synthetic persona.",
            "input": str(persona.get("user_id", "no user ID")),
            "output": profile_context,
        },
    ]

    response = SyntheticInterviewEngine(seed=seed).generate_answer(question, persona)
    activities.append(
        {
            "agent": AGENT_SPEC[2]["name"],
            "activity": "Generated a synthetic participant response using Module 5.",
            "input": question,
            "output": response["answer"],
        }
    )

    analysis = (
        f"The response is considered alongside the persona's {behaviour.lower()} "
        f"behaviour and {decision_style.lower()} decision style."
    )
    activities.append(
        {
            "agent": AGENT_SPEC[3]["name"],
            "activity": "Connected the response to existing persona attributes.",
            "input": response["answer"],
            "output": analysis,
        }
    )
    insight = (
        f"Research hypothesis for {name}: investigate whether {behaviour.lower()} "
        f"participants value the needs expressed in this response."
    )
    activities.append(
        {
            "agent": AGENT_SPEC[4]["name"],
            "activity": "Packaged the simulated response as a hypothesis for follow-up.",
            "input": analysis,
            "output": insight,
        }
    )

    return {
        "user_id": persona.get("user_id"),
        "user_name": name,
        "research_question": question,
        "persona_context": profile_context,
        "interaction_flow": [agent["name"] for agent in AGENT_SPEC],
        "agent_activities": activities,
        "simulation_result": {
            "answer": response["answer"],
            "reasoning": response["reasoning"],
            "confidence_score": response["confidence_score"],
        },
        "final_research_insights": [insight],
    }
