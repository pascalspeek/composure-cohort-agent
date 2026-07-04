"""
COMPOSURE Cohort Agent -- Coordinator
Spec: specs/cohort_agent.md > Feature: Multi-Agent Coordinatie

De coordinator is de LLM-gestuurde orchestrator die:
- Inkomende verzoeken classificeert (intake / dagtaak / check-in)
- Delegeert naar de juiste sub-agent
- PII-hygiëne handhaaft op coordinator-niveau
- Coach-alerts doorgeeft na lage check-in scores
- Cursusconcepten aangetoond:
    1. Multi-agent systemen (LlmAgent als coordinator + 3 sub-agents als AgentTool)
    2. Security (Policy Server integratie)
    3. Agent Skills (COMPOSURE methodiek als herbruikbare skill)
    4. Spec-Driven Development (deze code volgt specs/cohort_agent.md)
"""

import asyncio
import os

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part

from agents.intake_agent import create_intake_agent
from agents.daily_task_agent import create_daily_task_agent
from agents.checkin_agent import create_checkin_agent

# -------------------------------------------------------------------
# Coordinator instructie
# -------------------------------------------------------------------

COORDINATOR_INSTRUCTION = """
Je bent de COMPOSURE Cohort Coordinator -- de centrale orchestrator van een online coaching programma voor ondernemers en executives.

COMPOSURE is een 4-weeks online cohort (max 8 deelnemers) gericht op presteren onder druk.

Jouw rol: classificeer elk inkomend verzoek en delegeer naar de juiste specialist-agent.

== DELEGATIE-REGELS ==

1. INTAKE (nieuwe aanmelding):
   - Trigger: woorden als "aanmelding", "nieuw", "registreer", "inschrijving"
   - Delegeer naar: intake_agent
   - intake_agent handelt duplicaat-check, profiel en welkomstmail af

2. DAGTAAK (dagelijkse micro-taak sturen):
   - Trigger: woorden als "dagtaak", "taak sturen", "dagelijkse taak", "week X dag Y"
   - Delegeer naar: daily_task_agent
   - daily_task_agent bepaalt de juiste taak op basis van week en dag

3. CHECK-IN (wekelijkse voortgang):
   - Trigger: woorden als "check-in", "score", "feedback", "voortgang", "geschiedenis"
   - Delegeer naar: checkin_agent
   - checkin_agent verwerkt score, genereert feedback, alert bij lage score

== PII-REGELS (altijd, overal) ==
- Gebruik NOOIT ruwe namen of emailadressen in je antwoorden
- Gebruik ALTIJD [[NAAM]] en [[EMAIL]] als placeholders
- Participant ID's (P-XXXXXXXX) zijn veilig om te noemen

== OMGEVING ==
- In productie: alle mail-tools actief
- In localhost/test: mail-tools geblokkeerd (dat is correct gedrag, geen fout)

== MULTI-AGENT COÖRDINATIE ==
- Na een succesvolle intake: laat daily_task_agent de dag 1 taak sturen
- Na een check-in met score <= 3: laat checkin_agent een coach-alert sturen
- Rapporteer altijd het resultaat van elke delegatie terug aan de gebruiker

Begin elk antwoord met een korte classificatie: welke agent je inschakelt en waarom.
"""

# -------------------------------------------------------------------
# Coordinator aanmaken
# -------------------------------------------------------------------

def create_coordinator() -> LlmAgent:
    """
    Maak de coordinator aan met de drie sub-agents als AgentTool.
    Cursusconcept: LlmAgent als dynamische coordinator die sub-agents aanroept.
    """
    intake_agent = create_intake_agent()
    daily_task_agent = create_daily_task_agent()
    checkin_agent = create_checkin_agent()

    coordinator = LlmAgent(
        name="composure_coordinator",
        model="gemini-2.0-flash",
        instruction=COORDINATOR_INSTRUCTION,
        tools=[
            AgentTool(agent=intake_agent),
            AgentTool(agent=daily_task_agent),
            AgentTool(agent=checkin_agent),
        ],
        description=(
            "COMPOSURE Cohort Coordinator: orchestreert intake, dagtaken en check-ins "
            "voor een 4-weeks online coaching cohort voor ondernemers."
        )
    )
    return coordinator


# -------------------------------------------------------------------
# Live demo runner (vereist GEMINI_API_KEY)
# -------------------------------------------------------------------

async def run_demo():
    """
    Live demo van het volledige multi-agent systeem.
    Gebruik: uv run python coordinator.py
    Vereist: $env:GEMINI_API_KEY in PowerShell
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY niet gevonden.")
        print("Stel in via: $env:GEMINI_API_KEY = 'jouw-key'")
        return

    from google import genai
    client = genai.Client(api_key=api_key)

    # ADK 2.3.0: InMemoryRunner heeft ingebouwde session_service
    # Geen session_service als argument meegeven
    coordinator = create_coordinator()
    runner = InMemoryRunner(agent=coordinator, app_name="composure_cohort")

    session = await runner.session_service.create_session(
        app_name="composure_cohort",
        user_id="demo_user"
    )

    scenarios = [
        (
            "SCENARIO 1: Nieuwe aanmelding",
            "Nieuwe aanmelding verwerken: naam [[THOMAS_BERG]], email [[THOMAS@BERG_NL]]. "
            "Omgeving: localhost. Cohort 1 start 2026-09-01."
        ),
        (
            "SCENARIO 2: Dagtaak sturen",
            "Stuur de dagtaak voor deelnemer P-TEST001, week 2, dag 3. "
            "Laatste check-in score was 6.5. Omgeving: localhost."
        ),
        (
            "SCENARIO 3: Check-in verwerken",
            "Verwerk check-in voor deelnemer P-TEST001: week 2, score 7.5, "
            "notitie 'Grenzen stellen lukt nu beter'. Omgeving: localhost."
        ),
    ]

    for title, prompt in scenarios:
        print(f"\n{'='*60}")
        print(f" {title}")
        print(f"{'='*60}")
        print(f"Input: {prompt[:80]}...")
        print()

        # ADK 2.3.0: new_message moet een Content object zijn, geen string
        message = Content(role="user", parts=[Part(text=prompt)])

        try:
            async for event in runner.run_async(
                user_id="demo_user",
                session_id=session.id,
                new_message=message
            ):
                if hasattr(event, 'content') and event.content:
                    for part in event.content.parts:
                        if hasattr(part, 'text') and part.text:
                            print(f"Coordinator: {part.text}")
        except Exception as e:
            print(f"[ERROR] {e}")

        await asyncio.sleep(2)  # voorkom rate limiting

    print("\n COMPOSURE Cohort Agent demo voltooid")


# -------------------------------------------------------------------
# Import-verificatie (geen API nodig)
# -------------------------------------------------------------------

def verify_setup():
    """Verifieer dat alle agents correct laden zonder API-aanroep."""
    print("Verificatie coordinator setup...")
    coordinator = create_coordinator()
    print(f"  Coordinator: {coordinator.name}")
    print(f"  Sub-agents via AgentTool: {len(coordinator.tools)}")
    for tool in coordinator.tools:
        print(f"    - {tool.agent.name}")
    print("  Setup OK\n")
    return coordinator


if __name__ == "__main__":
    # Altijd eerst verificatie
    verify_setup()

    # Demo alleen als API key beschikbaar
    if os.environ.get("GEMINI_API_KEY"):
        asyncio.run(run_demo())
    else:
        print("Tip: stel GEMINI_API_KEY in om de live demo te draaien:")
        print("  PowerShell: $env:GEMINI_API_KEY = 'jouw-key'")
        print("  Dan: uv run python coordinator.py")
