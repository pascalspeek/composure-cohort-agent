# COMPOSURE Cohort Agent

Multi-agent coaching system built with **Google ADK 2.3.0** — Kaggle AI Agents Intensive Capstone, track **Agents for Business**.

> COMPOSURE is a 4-week online cohort program (max 8 participants) that trains entrepreneurs and executives to stay in control under pressure. This agent system automates the full cohort lifecycle: intake, daily micro-tasks, and weekly check-ins — with PII protection enforced at every layer.

📺 **Demo video:** [YouTube](https://youtu.be/NhmvZuDx6TA) · 📄 **Kaggle writeup:** [COMPOSURE Cohort Agent](https://www.kaggle.com/competitions/vibecoding-agents-capstone-project/writeups/composure-cohort-agent)

---

## The Problem

A solo coach running a premium cohort program spends hours per week on repetitive operations: processing sign-ups, sending the right daily task to the right participant on the right day, chasing missing check-ins, and writing progress feedback. At 8 participants this is manageable but error-prone; it also handles sensitive personal data (names, email addresses, personal notes) that should never leak between participants or into LLM prompts unprotected.

## The Solution

A coordinator-led multi-agent system that runs the cohort end-to-end:

- **Intake Agent** — processes sign-ups, rejects duplicates, creates participant profiles, sends welcome emails
- **Daily Task Agent** — selects the correct micro-task from a 4-week task library (week × day), simplifies tasks when the last check-in score was low, and reminds participants who skipped their check-in
- **Check-in Agent** — stores weekly scores + notes, generates personalized feedback per week context, and alerts the coach on low scores
- **Policy Server** — every tool call passes through a hybrid guardrail: 3 deterministic structural layers + 1 semantic layer (Gemini)

All inter-agent payloads use `[[NAAM]]` / `[[EMAIL]]` placeholders instead of raw PII; a context resolver substitutes real values only at the final delivery step.

## Architecture

```mermaid
flowchart TD
    U[User / Participant] --> C[Coordinator<br/>LlmAgent · classifies & delegates]
    C -->|AgentTool| I[Intake Agent]
    C -->|AgentTool| D[Daily Task Agent]
    C -->|AgentTool| K[Check-in Agent]
    I --> P[Policy Server]
    D --> P
    K --> P
    P -->|Layer 4: semantic check| G[(Gemini API)]
    P --> T[Tools: profiles · tasks · email]
    K -->|score ≤ 3| A[Coach alert]
    D -->|missed check-in| A
```

**Coordinator pattern:** the coordinator is an `LlmAgent` that classifies each incoming request (intake / daily task / check-in) and delegates via `AgentTool` — chosen over sub-agent handoff because results must flow back to the coordinator for PII-safe summarization and coach alerts.

**Policy Server layers** (evaluated in order, fail-fast):

| Layer | Type | Check |
|---|---|---|
| 1 | Structural (YAML) | Environment blocks — e.g. email tools disabled on `localhost` |
| 2 | Structural (YAML) | Role permissions — `deelnemer` (participant) cannot call `get_all_profiles` or read others' check-ins |
| 3 | Structural (regex) | Raw PII in payloads — blocks raw email addresses, suggests `[[EMAIL]]` |
| 4 | Semantic (Gemini) | Intent analysis — detects prompt-injection attempts in participant input |

Layer 4 can be mocked (`mock_semantic=True`) for fast, API-free CI runs.

## Course Concepts Demonstrated (5)

1. **Multi-agent systems (ADK)** — `LlmAgent` coordinator + 3 specialist sub-agents wired via `AgentTool` (`coordinator.py`)
2. **Tool interoperability** — profile, task, and email tools exposed as guarded tools behind the policy layer
3. **Agent security** — hybrid Policy Server: structural + semantic gating, role-based access, environment blocking (`policy_server.py`, `policies.yaml`)
4. **Agent Skills** — the COMPOSURE coaching methodology encoded as a reusable skill/task library (`agents/daily_task_agent.py`)
5. **Spec-Driven Development** — every behavior is defined first in Gherkin BDD scenarios; the spec is the source of truth (`specs/cohort_agent.md`)

## Repository Structure

```
capstone-cohort-agent/
├── coordinator.py          # LlmAgent coordinator + demo runner
├── agents/
│   ├── intake_agent.py     # sign-up processing, duplicate check, welcome email
│   ├── daily_task_agent.py # 4-week task library, adaptive task selection
│   └── checkin_agent.py    # weekly check-ins, feedback, coach alerts
├── policy_server.py        # 4-layer hybrid guardrail (structural + semantic)
├── policies.yaml           # structural gating rules (env, roles, PII regex)
├── context_resolver.py     # [[PLACEHOLDER]] → real value substitution
├── specs/
│   └── cohort_agent.md     # Gherkin BDD spec — source of truth
├── test_policy_server.py   # security scenario verification
├── composure_cohort_agent.ipynb  # Kaggle notebook version
└── capstone_demo.mp4       # demo recording
```

## Setup & Run

Requires Python ≥ 3.10 and [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/pascalspeek/composure-cohort-agent.git
cd composure-cohort-agent
uv sync

# Set your Gemini API key (no key is stored in the repo)
$env:GEMINI_API_KEY = "your-key-here"        # PowerShell
# export GEMINI_API_KEY="your-key-here"      # bash/zsh

# Verify setup without any API calls
uv run python coordinator.py                  # runs verify_setup(); live demo only if key is set

# Run security tests (fast, semantic layer mocked)
uv run python test_policy_server.py
```

Without `GEMINI_API_KEY` the coordinator still verifies that all agents load correctly; the live demo and semantic gating layer require the key.

## Spec-Driven Development

This project follows the Day 5 principle **"code is disposable, the spec is the asset."** All agent behavior — including security scenarios like *"a participant cannot read another participant's check-in history"* and *"a raw email address in a payload is blocked with a placeholder suggestion"* — is defined as Gherkin scenarios in [`specs/cohort_agent.md`](specs/cohort_agent.md) **before** implementation. Code changes require a spec update first, never the reverse.

## Author

**Pascal Speek** — business analyst & founder of [Forged Jávea](https://forgedjavea.com). COMPOSURE is his live coaching product, making this a real business use case rather than a toy example.
