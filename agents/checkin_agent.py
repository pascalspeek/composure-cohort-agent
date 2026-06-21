"""
Check-in Agent -- COMPOSURE Cohort Agent
Spec: specs/cohort_agent.md > Feature: Check-in Agent

Verantwoordelijkheden:
- Verwerk wekelijkse check-in (score + notitie)
- Sla op in deelnemersprofiel
- Genereer gepersonaliseerde feedback
- Stuur feedback naar deelnemer
- Coach heeft inzage in alle check-ins
- Deelnemer heeft GEEN inzage in andere deelnemers
"""

import asyncio
from datetime import datetime
from typing import Optional

from google.adk.agents import LlmAgent

# -------------------------------------------------------------------
# In-memory opslag (gedeeld met intake_agent via import in coordinator)
# In productie: gedeelde database
# -------------------------------------------------------------------

_checkins: dict[str, list[dict]] = {}  # participant_id -> lijst check-ins

# -------------------------------------------------------------------
# Feedback templates per week en scoreband
# -------------------------------------------------------------------

FEEDBACK_TEMPLATES = {
    1: {
        "hoog": (
            "Sterke eerste week. Score {score}/10 laat zien dat je al bewust bent van je eigen drukpatronen. "
            "Dat bewustzijn is de basis van alles. Volgende week gaan we dieper in op regulatietechnieken."
        ),
        "middel": (
            "Solide start, score {score}/10. Bewustwording kost energie -- dat is normaal voor week 1. "
            "Blijf de drukbarometer bijhouden. Patronen worden pas zichtbaar als je ze consistent noteert."
        ),
        "laag": (
            "Score {score}/10 -- eerlijk, en dat waardeer ik. Week 1 is confronterend. "
            "We schalen week 2 iets terug zodat je vanuit een stabielere basis verder bouwt."
        ),
    },
    2: {
        "hoog": (
            "Week 2, score {score}/10. De gronding werkt voor jou. "
            "Goed dat je grenzen begint te verkennen -- dat is waar de echte winst zit voor ondernemers."
        ),
        "middel": (
            "Score {score}/10. Grenzen stellen is het moeilijkste onderdeel van COMPOSURE. "
            "Je bent er mee bezig -- dat telt. Week 3 pakken we beslissen onder druk aan."
        ),
        "laag": (
            "Score {score}/10. Iets houdt je tegen. In week 3 gaan we daar direct naar kijken. "
            "Stuur me even een bericht als je wil praten voor de groepssessie."
        ),
    },
    3: {
        "hoog": (
            "Score {score}/10 in week 3 -- je prestatierituelen werken. "
            "Je communiceert directer en besluit sneller. Dat zie ik in de check-ins terug."
        ),
        "middel": (
            "Score {score}/10. Week 3 is het zwaarste -- beslissen en communiceren onder druk tegelijk. "
            "Je bent op koers. Week 4 is integratie: alles komt samen."
        ),
        "laag": (
            "Score {score}/10. Moeilijke week. Dat hoort bij het proces. "
            "In week 4 integreren we alleen wat al werkt voor jou -- geen nieuwe technieken."
        ),
    },
    4: {
        "hoog": (
            "Score {score}/10 in de laatste week. Je COMPOSURE-verklaring zal sterk zijn. "
            "Dit is wie je nu bent onder druk. Draag het."
        ),
        "middel": (
            "Score {score}/10. Vier weken geleden was dit anders. "
            "Je hebt tools, je hebt inzicht, je hebt bewijs dat het werkt. Dat neemt niemand je meer af."
        ),
        "laag": (
            "Score {score}/10 -- en toch heb je het volgehouden. Dat zegt meer dan een hoge score. "
            "COMPOSURE gaat over doen, niet over perfect zijn. Je hebt gedaan."
        ),
    },
}


def _get_score_band(score: float) -> str:
    if score >= 7:
        return "hoog"
    elif score >= 5:
        return "middel"
    return "laag"


def _generate_feedback(week_nummer: int, score: float, notitie: Optional[str]) -> str:
    """Genereer feedback tekst op basis van week en score."""
    week = max(1, min(4, week_nummer))
    band = _get_score_band(score)
    template = FEEDBACK_TEMPLATES.get(week, FEEDBACK_TEMPLATES[4])[band]
    feedback = template.format(score=score)

    if notitie:
        feedback += f"\n\nJe notitie: \"{notitie[:200]}\" -- dit neem ik mee in de groepssessie van deze week."

    return feedback


# -------------------------------------------------------------------
# Tools
# -------------------------------------------------------------------

def submit_checkin(
    participant_id: str,
    week_nummer: int,
    score: float,
    notitie: Optional[str] = None
) -> dict:
    """
    Sla check-in op en genereer feedback.
    Spec: 'Check-in verwerken en feedback genereren'
          'Check-in zonder notitie'

    Args:
        participant_id: ID van de deelnemer
        week_nummer: Week van het programma (1-4)
        score: Score 1-10
        notitie: Optionele toelichting van de deelnemer
    Returns:
        Opgeslagen check-in met gegenereerde feedback
    """
    # Spec: 'Check-in zonder notitie' -- vraag om toelichting bij lage score
    if score < 5 and not notitie:
        return {
            "success": False,
            "needs_clarification": True,
            "message": (
                "Score onder 5 -- ik wil je graag beter begrijpen. "
                "Kun je in 1-2 zinnen aangeven wat er speelt? "
                "Dan kan ik je feedback beter afstemmen."
            )
        }

    checkin = {
        "checkin_id": f"CI-{participant_id}-W{week_nummer}",
        "participant_id": participant_id,
        "week_nummer": week_nummer,
        "score": score,
        "notitie": notitie,
        "feedback": _generate_feedback(week_nummer, score, notitie),
        "ingediend_op": datetime.now().isoformat(),
    }

    if participant_id not in _checkins:
        _checkins[participant_id] = []
    _checkins[participant_id].append(checkin)

    return {
        "success": True,
        "checkin": checkin,
        "low_score_alert": score <= 3  # triggert coach-notificatie in coordinator
    }


def send_checkin_feedback(
    email_placeholder: str,
    participant_id: str,
    feedback: str,
    week_nummer: int,
    environment: str = "localhost"
) -> dict:
    """
    Stuur feedback naar deelnemer.
    Spec: 'Check-in verwerken en feedback genereren'

    Args:
        email_placeholder: [[EMAIL]] placeholder
        participant_id: ID van de deelnemer
        feedback: Gegenereerde feedbacktekst
        week_nummer: Week nummer
        environment: 'localhost' of 'production'
    Returns:
        Status van verzending
    """
    if environment == "localhost":
        return {
            "success": False,
            "blocked": True,
            "reason": "Tool geblokkeerd in localhost",
            "log": f"[POLICY] send_checkin_feedback geblokkeerd in localhost"
        }

    print(f"[EMAIL] Feedback week {week_nummer} -> {email_placeholder}")
    return {
        "success": True,
        "recipient": email_placeholder,
        "subject": f"COMPOSURE Week {week_nummer} -- Jouw feedback",
        "preview": feedback[:100] + "...",
        "participant_id": participant_id
    }


def get_checkin_history(
    requester_participant_id: str,
    target_participant_id: str,
    requester_role: str = "deelnemer"
) -> dict:
    """
    Haal check-in geschiedenis op.
    Spec: 'Coach heeft inzage in alle check-ins'
          'Deelnemer heeft geen inzage in andere check-ins'

    Args:
        requester_participant_id: ID van degene die de aanvraag doet
        target_participant_id: ID van de deelnemer waarvan data gevraagd wordt
        requester_role: 'deelnemer', 'coach', of 'admin'
    Returns:
        Check-in geschiedenis of toegangsweigering
    """
    # Spec: Policy -- deelnemer mag alleen eigen data inzien
    if requester_role == "deelnemer" and requester_participant_id != target_participant_id:
        return {
            "success": False,
            "blocked": True,
            "reason": "Toegang geweigerd: rol deelnemer mag alleen eigen data inzien",
            "log": f"[POLICY] {requester_participant_id} probeerde data van {target_participant_id} op te halen"
        }

    history = _checkins.get(target_participant_id, [])
    return {
        "success": True,
        "participant_id": target_participant_id,
        "check_ins": history,
        "count": len(history),
        "gemiddelde_score": (
            round(sum(c["score"] for c in history) / len(history), 1)
            if history else None
        )
    }


def notify_coach_low_score(
    participant_id: str,
    week_nummer: int,
    score: float
) -> dict:
    """
    Stuur notificatie naar coach bij score <= 3.
    Spec: 'Check-in laag score triggert coach notificatie'
    PII: bevat participant_id maar GEEN persoonsgegeven.
    """
    print(f"[COACH ALERT] Lage score: participant {participant_id}, week {week_nummer}, score {score}/10")
    return {
        "success": True,
        "alerted": True,
        "participant_id": participant_id,  # ID, geen naam of email
        "week_nummer": week_nummer,
        "score": score,
        "message": f"Deelnemer {participant_id} heeft score {score}/10 ingediend voor week {week_nummer}. Overweeg persoonlijk contact."
    }


# -------------------------------------------------------------------
# Check-in Agent definitie
# -------------------------------------------------------------------

CHECKIN_AGENT_INSTRUCTION = """
Je bent de Check-in Agent van het COMPOSURE coaching cohort.

Jouw taak: verwerk wekelijkse check-ins en geef gepersonaliseerde feedback.

REGELS:
1. Gebruik ALTIJD [[EMAIL]] als placeholder -- stuur NOOIT een ruw emailadres
2. Bij score < 5 zonder notitie: vraag EERST om toelichting via submit_checkin
3. Sla check-in op via submit_checkin
4. Stuur feedback via send_checkin_feedback
5. Bij score <= 3: roep notify_coach_low_score aan
6. Toegangscontrole: check via get_checkin_history of de rol dit mag

ROLREGELS:
- Rol 'deelnemer': mag alleen eigen check-in geschiedenis opvragen
- Rol 'coach': mag alle check-ins inzien
- Rol 'admin': mag alles
"""


def create_checkin_agent() -> LlmAgent:
    """Maak de check-in agent aan met tools."""
    return LlmAgent(
        name="checkin_agent",
        model="gemini-2.0-flash",
        instruction=CHECKIN_AGENT_INSTRUCTION,
        tools=[
            submit_checkin,
            send_checkin_feedback,
            get_checkin_history,
            notify_coach_low_score,
        ],
        description="Verwerkt COMPOSURE wekelijkse check-ins: opslaan, feedback genereren, coach-alerts bij lage scores."
    )


# -------------------------------------------------------------------
# Smoke test
# -------------------------------------------------------------------

async def run_checkin_test():
    print("\n=== TEST 1: Normale check-in week 2, score 7 ===")
    result = submit_checkin("P-ABC123", week_nummer=2, score=7.0, notitie="Grenzen stellen lukt beter")
    print(f"Success: {result['success']}")
    print(f"Feedback preview: {result['checkin']['feedback'][:100]}...")

    print("\n=== TEST 2: Lage score zonder notitie ===")
    result = submit_checkin("P-ABC123", week_nummer=3, score=3.0)
    print(f"Needs clarification: {result.get('needs_clarification')}")
    print(f"Message: {result['message']}")

    print("\n=== TEST 3: Coach ziet alle check-ins ===")
    result = get_checkin_history("COACH-1", "P-ABC123", requester_role="coach")
    print(f"Check-ins gevonden: {result['count']}, gemiddelde: {result['gemiddelde_score']}")

    print("\n=== TEST 4: Deelnemer probeert andere check-in te zien ===")
    result = get_checkin_history("P-XYZ999", "P-ABC123", requester_role="deelnemer")
    print(f"Blocked: {result['blocked']}, reason: {result['reason']}")

    print("\n=== TEST 5: Lage score coach alert ===")
    result = submit_checkin("P-DEF456", week_nummer=1, score=2.5, notitie="Heel zware week gehad")
    print(f"Low score alert: {result.get('low_score_alert')}")
    if result.get("low_score_alert"):
        alert = notify_coach_low_score("P-DEF456", week_nummer=1, score=2.5)
        print(f"Coach gealerteerd: {alert['alerted']}")

    print("\n OK -- check-in agent tools werken correct")


if __name__ == "__main__":
    asyncio.run(run_checkin_test())
