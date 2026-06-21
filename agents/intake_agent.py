"""
Intake Agent — COMPOSURE Cohort Agent
Spec: specs/cohort_agent.md > Feature: Intake Agent

Verantwoordelijkheden:
- Verwerk nieuwe aanmelding
- Check op duplicaten
- Maak deelnemersprofiel aan
- Stuur welkomstmail (via policy server)
- Gebruik [[PLACEHOLDER]] syntax voor PII-hygiëne
"""

import asyncio
import json
from datetime import datetime
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.adk.sessions import InMemorySessionService
from google import genai

# In-memory participantenopslag (in productie: database)
_participants: dict[str, dict] = {}

# -------------------------------------------------------------------
# Tools (worden aangeroepen via policy server in productie)
# -------------------------------------------------------------------

def get_participant_by_email(email_placeholder: str) -> dict:
    """
    Zoek deelnemer op email-placeholder.
    Spec: 'Dubbele aanmelding afwijzen'

    Args:
        email_placeholder: Gebruik [[EMAIL]] of een geanonimiseerde sleutel
    Returns:
        Deelnemersprofiel of {'found': False}
    """
    key = email_placeholder.lower().strip()
    if key in _participants:
        return {"found": True, "profile": _participants[key]}
    return {"found": False}


def create_participant_profile(
    name_placeholder: str,
    email_placeholder: str,
    cohort_start_date: str = "2026-09-01"
) -> dict:
    """
    Maak nieuw deelnemersprofiel aan.
    Spec: 'Succesvolle aanmelding verwerken'

    Args:
        name_placeholder: [[NAAM]] of geanonimiseerde naam
        email_placeholder: [[EMAIL]] of geanonimiseerde sleutel
        cohort_start_date: Startdatum cohort (ISO formaat)
    Returns:
        Nieuw profiel met participant_id
    """
    import uuid
    key = email_placeholder.lower().strip()

    if key in _participants:
        return {"success": False, "reason": "Deelnemer bestaat al"}

    participant_id = f"P-{str(uuid.uuid4())[:8].upper()}"
    profile = {
        "participant_id": participant_id,
        "name_ref": name_placeholder,
        "email_ref": email_placeholder,
        "week_nummer": 0,
        "cohort_start_date": cohort_start_date,
        "aangemeld_op": datetime.now().isoformat(),
        "check_ins": [],
        "status": "actief"
    }
    _participants[key] = profile
    return {"success": True, "profile": profile}


def send_welcome_email(
    email_placeholder: str,
    participant_id: str,
    cohort_start_date: str,
    environment: str = "localhost"
) -> dict:
    """
    Stuur welkomstmail naar deelnemer.
    Spec: 'Succesvolle aanmelding verwerken' + 'Taak geblokkeerd in localhost'

    Args:
        email_placeholder: [[EMAIL]] placeholder
        participant_id: ID van de deelnemer
        cohort_start_date: Startdatum voor in de mail
        environment: 'localhost' of 'production'
    Returns:
        Status van verzending
    """
    # Policy: geen mail vanuit localhost (Spec: 'Taak geblokkeerd in localhost')
    if environment == "localhost":
        return {
            "success": False,
            "blocked": True,
            "reason": "Tool geblokkeerd in localhost",
            "log": f"[POLICY] send_welcome_email geblokkeerd voor {email_placeholder} in localhost"
        }

    # In productie: hier MCP email-tool aanroepen
    # Voor nu: simuleer verzending
    print(f"[EMAIL] Welkomstmail → {email_placeholder} | Start: {cohort_start_date} | ID: {participant_id}")
    return {
        "success": True,
        "recipient": email_placeholder,
        "subject": "Welkom bij COMPOSURE — jouw cohort start op " + cohort_start_date,
        "participant_id": participant_id
    }


def get_all_participants() -> dict:
    """
    Geeft alle deelnemers terug (admin/coach only).
    Spec: Policy Server — rol coach mag get_all_profiles aanroepen
    """
    return {
        "count": len(_participants),
        "participants": [
            {"participant_id": p["participant_id"], "week_nummer": p["week_nummer"], "status": p["status"]}
            for p in _participants.values()
        ]
    }


# -------------------------------------------------------------------
# Intake Agent definitie
# -------------------------------------------------------------------

INTAKE_AGENT_INSTRUCTION = """
Je bent de Intake Agent van het COMPOSURE coaching cohort.

Jouw taak: verwerk nieuwe aanmeldingen veilig en correct.

REGELS (niet onderhandelbaar):
1. Gebruik ALTIJD [[NAAM]] en [[EMAIL]] als placeholder — stuur NOOIT ruwe persoonsgegevens door naar andere tools
2. Check EERST op duplicaten via get_participant_by_email voordat je een profiel aanmaakt
3. Maak profiel aan via create_participant_profile
4. Stuur welkomstmail via send_welcome_email
5. Meld duidelijk of de aanmelding geslaagd is of afgewezen werd

STARTDATUM COHORT 1: 2026-09-01

Bij een dubbele aanmelding: meld vriendelijk dat de deelnemer al aangemeld is.
Bij succes: bevestig het participant_id en de startdatum.
"""

def create_intake_agent() -> LlmAgent:
    """Maak de intake agent aan met tools."""
    return LlmAgent(
        name="intake_agent",
        model="gemini-2.0-flash",
        instruction=INTAKE_AGENT_INSTRUCTION,
        tools=[
            get_participant_by_email,
            create_participant_profile,
            send_welcome_email,
            get_all_participants,
        ],
        description="Verwerkt nieuwe COMPOSURE aanmeldingen: duplicaat-check, profiel aanmaken, welkomstmail sturen."
    )


# -------------------------------------------------------------------
# Test runner
# -------------------------------------------------------------------

async def run_intake_test():
    """Smoke test voor de intake agent."""
    import os

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("❌ GEMINI_API_KEY niet gevonden in environment")
        return

    client = genai.Client(api_key=api_key)

    session_service = InMemorySessionService()
    agent = create_intake_agent()
    runner = InMemoryRunner(agent=agent, session_service=session_service)

    session = await session_service.create_session(
        app_name="composure_intake",
        user_id="test_user"
    )

    print("\n=== TEST 1: Nieuwe aanmelding ===")
    test_input = (
        "Nieuwe aanmelding: naam [[JAN_DE_VRIES]], email [[JAN@EXAMPLE_COM]]. "
        "Verwerk de aanmelding voor Cohort 1 (start 2026-09-01). "
        "Omgeving: localhost."
    )

    async for event in runner.run_async(
        user_id="test_user",
        session_id=session.id,
        new_message=test_input
    ):
        if hasattr(event, 'content') and event.content:
            for part in event.content.parts:
                if hasattr(part, 'text') and part.text:
                    print(f"Agent: {part.text}")

    print("\n=== TEST 2: Dubbele aanmelding ===")
    test_input_2 = (
        "Nieuwe aanmelding: naam [[JAN_DE_VRIES]], email [[JAN@EXAMPLE_COM]]. "
        "Verwerk de aanmelding."
    )

    async for event in runner.run_async(
        user_id="test_user",
        session_id=session.id,
        new_message=test_input_2
    ):
        if hasattr(event, 'content') and event.content:
            for part in event.content.parts:
                if hasattr(part, 'text') and part.text:
                    print(f"Agent: {part.text}")

    print("\n✅ Intake agent tests klaar")
    print(f"Deelnemers in systeem: {len(_participants)}")


if __name__ == "__main__":
    asyncio.run(run_intake_test())
