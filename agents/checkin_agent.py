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
    # Week 1 — SCAN: patroonherkenning, tripwire, daglogboek
    1: {
        "hoog": (
            "Week 1 SCAN, score {score}/10. "
            "Je ziet je patroon al scherp -- freeze, force of chaos. Dat bewustzijn is geen kleine stap. "
            "De meeste mensen reageren hun hele leven op druk zonder ooit precies te zien wat er gebeurt. "
            "Jij hebt je tripwire gevonden. Week 2 geeft je een tool om er iets mee te doen: de RESET."
        ),
        "middel": (
            "Week 1 SCAN, score {score}/10. "
            "Bewustwording kost energie -- zeker in de eerste week. "
            "Blijf het daglogboek bijhouden. Patronen worden pas zichtbaar als je ze consistent noteert. "
            "Eén notitie per avond. Meer hoeft niet. Week 2: het R·E·S·E·T Framework."
        ),
        "laag": (
            "Week 1 SCAN, score {score}/10 -- eerlijk, en dat waardeer ik. "
            "Week 1 is confronterend: je ziet dingen die je liever niet zag. Dat is precies de bedoeling. "
            "We schalen week 2 iets terug zodat je vanuit een stabielere basis verder bouwt. "
            "Stuur me even een bericht voor de groepssessie als je wil praten."
        ),
    },
    # Week 2 — RESET: R·E·S·E·T Framework, fysiologie, beweging
    2: {
        "hoog": (
            "Week 2 RESET, score {score}/10. "
            "De R·E·S·E·T werkt voor jou. Je herkent je tripwire en je gebruikt hem als startpunt. "
            "Dat is precies wat het framework bedoelt: niet kalmte, maar controle terwijl de druk aanwezig is. "
            "Week 3 bouwt hierop: beslissen vanuit reset-toestand met het D·E·C·I·D·E Framework."
        ),
        "middel": (
            "Week 2 RESET, score {score}/10. "
            "De RESET is een vaardigheid -- je bouwt hem. Dat kost herhaling, niet perfectie. "
            "Je bent ermee bezig -- dat telt. Week 3 pakken we beslissen onder druk aan: "
            "RESET is de voorbereiding, DECIDE is wat erop volgt."
        ),
        "laag": (
            "Week 2 RESET, score {score}/10. "
            "Iets houdt je tegen. De RESET werkt alleen als je hem ook werkelijk inzet -- "
            "niet pas nadat de situatie voorbij is. Dat is de moeilijkste stap. "
            "In week 3 kijken we daar direct naar. Stuur me een bericht als je wil praten voor de sessie."
        ),
    },
    # Week 3 — DECIDE: D·E·C·I·D·E Framework, beslissen onder druk
    3: {
        "hoog": (
            "Week 3 DECIDE, score {score}/10. "
            "Je besluit vanuit controletoestand -- dat is het doel. "
            "Detect, Exhale, Clarify, Identify, Decide, Execute: je hebt het schema en je gebruikt het. "
            "Week 4 is transfer: het protocol bouwen voor jouw specifieke hoogrisicosituaties."
        ),
        "middel": (
            "Week 3 DECIDE, score {score}/10. "
            "Week 3 is het zwaarste -- beslissen en communiceren onder druk tegelijk. "
            "Je bent op koers. Het D·E·C·I·D·E Framework wordt scherper met elke toepassing. "
            "Week 4 is integratie: alles komt samen in jouw persoonlijk COMPOSURE Protocol."
        ),
        "laag": (
            "Week 3 DECIDE, score {score}/10. "
            "Moeilijke week. Dat hoort bij het proces. "
            "In week 4 integreren we alleen wat al werkt voor jou -- geen nieuwe technieken. "
            "Je Protocol Builder bouwen we op jouw sterke punten, niet op wat nog ontbreekt."
        ),
    },
    # Week 4 — TRANSFER: persoonlijk COMPOSURE Protocol, Protocol Builder
    4: {
        "hoog": (
            "Week 4 TRANSFER, score {score}/10. "
            "Je COMPOSURE Protocol staat. SCAN, RESET, DECIDE, TRANSFER -- "
            "je hebt ze alle vier getest onder echte condities. "
            "Dit is wie je nu bent onder druk. Niet wie je wil worden. Wie je nu al bent. Draag het."
        ),
        "middel": (
            "Week 4 TRANSFER, score {score}/10. "
            "Vier weken geleden was dit anders. "
            "Je hebt je tripwire, je hebt R·E·S·E·T, je hebt D·E·C·I·D·E, je hebt je protocol. "
            "Dat neemt niemand je meer af. Transfer is geen eindpunt -- het is hoe je nu opereert."
        ),
        "laag": (
            "Week 4 TRANSFER, score {score}/10 -- en toch heb je het volgehouden. "
            "Dat zegt meer dan een hoge score. "
            "COMPOSURE gaat over doen, niet over perfect zijn. "
            "Je hebt de tools. Je weet wanneer ze nodig zijn. Dat is het begin, niet het einde."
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
        instruction=CHECKIN_A