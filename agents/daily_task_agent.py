"""
Daily Task Agent -- COMPOSURE Cohort Agent
Spec: specs/cohort_agent.md > Feature: Daily Task Agent

Verantwoordelijkheden:
- Haal dagtaak op op basis van week_nummer en dag
- Pas taak aan als laatste check-in score laag was
- Blokkeer mail-tools in localhost omgeving
- Stuur taak via send_daily_task tool
"""

import asyncio
from datetime import datetime

from google.adk.agents import LlmAgent

# -------------------------------------------------------------------
# COMPOSURE takenbibliotheek (week 1-4, dag 1-5)
# In productie: ophalen uit database of kennisbank
# -------------------------------------------------------------------

COMPOSURE_TASKS: dict[int, dict[int, dict]] = {
    1: {
        1: {
            "title": "Drukbarometer",
            "instruction": "Schrijf in 3 minuten op: wanneer voelde jij jezelf deze week onder druk? "
                           "Geen filter, gewoon eerlijk. Dit is je nulmeting.",
            "duration_min": 5,
            "focus": "bewustwording"
        },
        2: {
            "title": "Ademanker",
            "instruction": "4-7-8 ademhaling: 3 ronden voor je eerste meeting. "
                           "Inademen 4 sec, vasthouden 7 sec, uitademen 8 sec.",
            "duration_min": 3,
            "focus": "regulatie"
        },
        3: {
            "title": "Drukmoment scannen",
            "instruction": "Identificeer vandaag je meest stressvolle moment op het moment dat het gebeurt. "
                           "Noteer: wat triggerde het, hoe reageerde je lichaam?",
            "duration_min": 5,
            "focus": "bewustwording"
        },
        4: {
            "title": "Reset-protocol",
            "instruction": "Bouw een 2-minuten reset in na elke zware call of meeting. "
                           "Stand up, 3 diepe ademhalingen, schouders los.",
            "duration_min": 2,
            "focus": "herstel"
        },
        5: {
            "title": "Weekreflectie",
            "instruction": "Vul je eerste wekelijkse check-in in. "
                           "Geef jezelf een score 1-10 en schrijf 1 zin: wat heeft deze week je composure getest?",
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    2: {
        1: {
            "title": "Drukprofiel",
            "instruction": "Maak een lijst van je top 3 stressoren op het werk. "
                           "Rangschik op impact. Welke kun jij beinvloeden, welke niet?",
            "duration_min": 10,
            "focus": "bewustwording"
        },
        2: {
            "title": "Grondingsoefening",
            "instruction": "5-4-3-2-1 techniek: benoem 5 dingen die je ziet, 4 die je hoort, "
                           "3 die je voelt, 2 die je ruikt, 1 die je proeft.",
            "duration_min": 3,
            "focus": "regulatie"
        },
        3: {
            "title": "Grenzen verkennen",
            "instruction": "Wanneer zei jij deze week 'ja' terwijl je 'nee' bedoelde? "
                           "Schrijf op hoe je dat de volgende keer anders aanpakt.",
            "duration_min": 5,
            "focus": "grenzen"
        },
        4: {
            "title": "Prestatieritueel",
            "instruction": "Ontwerp een 5-minuten ochtendritueel voor topperformance. "
                           "Voer het vandaag uit en noteer hoe je dag verliep.",
            "duration_min": 5,
            "focus": "performance"
        },
        5: {
            "title": "Weekreflectie week 2",
            "instruction": "Check-in: score 1-10. Focus: heb je dit week grenzen gesteld? "
                           "Zo ja, hoe voelde dat? Zo nee, wat hield je tegen?",
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    3: {
        1: {
            "title": "Beslissen onder druk",
            "instruction": "Benoem een beslissing die je dit week moet nemen. "
                           "Schrijf de opties op terwijl je 10 diepe ademhalingen doet. Beslissing helder?",
            "duration_min": 10,
            "focus": "besluitvorming"
        },
        2: {
            "title": "Lichaamssignalen",
            "instruction": "Scan je lichaam 3 keer vandaag (ochtend, middag, avond). "
                           "Waar zit spanning? Noteer het patroon.",
            "duration_min": 3,
            "focus": "lichaamsbesef"
        },
        3: {
            "title": "Moeilijk gesprek",
            "instruction": "Voer vandaag een gesprek dat je al uitstelt. "
                           "Prep: 3 zinnen maximaal. Direct, respectvol, helder.",
            "duration_min": 15,
            "focus": "communicatie"
        },
        4: {
            "title": "Energiemanagement",
            "instruction": "Blokkeer 2 uur ononderbroken focustijd in je agenda. "
                           "Telefoon uit, notificaties uit. Wat bereik je?",
            "duration_min": 120,
            "focus": "focus"
        },
        5: {
            "title": "Weekreflectie week 3",
            "instruction": "Check-in: score 1-10. Focus: welke situatie deze week testte jouw composure het meest? "
                           "Hoe reageerde jij versus hoe wilde jij reageren?",
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    4: {
        1: {
            "title": "Integratie",
            "instruction": "Kijk terug op 3 weken COMPOSURE. Welke 3 tools gebruik jij nu standaard? "
                           "Schrijf ze op en commit je eraan voor de komende maand.",
            "duration_min": 10,
            "focus": "integratie"
        },
        2: {
            "title": "Tegenslag-protocol",
            "instruction": "Ontwerp je eigen tegenslag-protocol: wat doe jij de eerste 10 minuten "
                           "na een serieuze tegenslag? Concreet, uitvoerbaar.",
            "duration_min": 10,
            "focus": "veerkracht"
        },
        3: {
            "title": "Anderen onder druk",
            "instruction": "Observeer vandaag iemand in je omgeving die onder druk staat. "
                           "Wat zie je? Hoe zou jij hen helpen met wat je hebt geleerd?",
            "duration_min": 5,
            "focus": "leiderschap"
        },
        4: {
            "title": "Je COMPOSURE-verklaring",
            "instruction": "Schrijf in 3 zinnen: wie ben jij nu onder druk, vergeleken met 4 weken geleden? "
                           "Dit is je COMPOSURE-verklaring.",
            "duration_min": 10,
            "focus": "identiteit"
        },
        5: {
            "title": "Eindreflectie",
            "instruction": "Finale check-in: score 1-10. Wat neem je mee? Wat laat je achter? "
                           "Gefeliciteerd met het afronden van COMPOSURE Cohort 1.",
            "duration_min": 15,
            "focus": "afsluiting"
        },
    },
}

SIMPLIFIED_TASK = {
    "title": "Mikro-reset",
    "instruction": "Jij hebt het moeilijk deze week -- dat is normaal. "
                   "Een taak voor vandaag: zet een timer van 5 minuten, loop naar buiten, "
                   "adem bewust. Geen output, geen reflectie. Gewoon bewegen.",
    "duration_min": 5,
    "focus": "herstel",
    "simplified": True,
    "message": "We scalen vandaag terug. Jouw energie is belangrijker dan het programma."
}

# -------------------------------------------------------------------
# Tools
# -------------------------------------------------------------------

def get_participant_task(
    participant_id: str,
    week_nummer: int,
    dag_nummer: int,
    laatste_checkin_score: float = None
) -> dict:
    """
    Haal de dagtaak op voor een deelnemer.
    Spec: 'Dagelijkse taak sturen op basis van weeknummer'
          'Taak aanpassen op basis van check-in score'

    Args:
        participant_id: ID van de deelnemer
        week_nummer: Huidige week (1-4)
        dag_nummer: Dag van de week (1-5)
        laatste_checkin_score: Score van laatste check-in (1-10), of None
    Returns:
        Taak dict met title, instruction, duration_min
    """
    # Spec: 'Geen taak buiten programmaduur'
    if week_nummer > 4 or week_nummer < 1:
        return {
            "task": None,
            "program_ended": week_nummer > 4,
            "message": (
                "Het COMPOSURE programma is afgerond. Gefeliciteerd met week 4!"
                if week_nummer > 4
                else "Het programma is nog niet gestart."
            )
        }

    # Zorg dat dag geldig is
    dag = max(1, min(5, dag_nummer))

    # Spec: 'Taak aanpassen op basis van check-in score'
    if laatste_checkin_score is not None and laatste_checkin_score < 5:
        task = SIMPLIFIED_TASK.copy()
        task["week_nummer"] = week_nummer
        task["dag_nummer"] = dag
        task["participant_id"] = participant_id
        return {"task": task, "adapted": True}

    task = COMPOSURE_TASKS.get(week_nummer, {}).get(dag, {})
    if not task:
        return {"task": None, "message": f"Geen taak gevonden voor week {week_nummer}, dag {dag}"}

    return {
        "task": {
            **task,
            "week_nummer": week_nummer,
            "dag_nummer": dag,
            "participant_id": participant_id
        },
        "adapted": False
    }


def send_daily_task(
    email_placeholder: str,
    participant_id: str,
    task: dict,
    environment: str = "localhost"
) -> dict:
    """
    Stuur dagtaak naar deelnemer.
    Spec: 'Taak geblokkeerd in localhost omgeving'

    Args:
        email_placeholder: [[EMAIL]] placeholder -- nooit ruw emailadres
        participant_id: ID van de deelnemer
        task: Taak dict van get_participant_task
        environment: 'localhost' of 'production'
    Returns:
        Status van verzending
    """
    # Spec: Policy -- geen mail vanuit localhost
    if environment == "localhost":
        return {
            "success": False,
            "blocked": True,
            "reason": "Tool geblokkeerd in localhost",
            "log": f"[POLICY] send_daily_task geblokkeerd voor {email_placeholder} in localhost"
        }

    task_title = task.get("title", "Dagtaak")
    week = task.get("week_nummer", "?")
    dag = task.get("dag_nummer", "?")

    print(f"[EMAIL] Dagtaak week {week} dag {dag}: '{task_title}' -> {email_placeholder}")
    return {
        "success": True,
        "recipient": email_placeholder,
        "subject": f"COMPOSURE Week {week} Dag {dag}: {task_title}",
        "task_title": task_title,
        "participant_id": participant_id
    }


def get_current_dag_nummer() -> dict:
    """
    Geeft huidige dag van de week terug (1=maandag, 5=vrijdag).
    Weekends tellen als dag 5 (vrijdagsreflectie).
    """
    dag = datetime.now().weekday() + 1  # 0=ma -> 1
    dag = min(dag, 5)  # weekend = vrijdag
    return {"dag_nummer": dag, "weekday_name": datetime.now().strftime("%A")}


# -------------------------------------------------------------------
# Daily Task Agent definitie
# -------------------------------------------------------------------

DAILY_TASK_AGENT_INSTRUCTION = """
Je bent de Daily Task Agent van het COMPOSURE coaching cohort.

Jouw taak: stuur elke werkdag de juiste micro-taak naar de deelnemer.

REGELS:
1. Gebruik ALTIJD [[EMAIL]] als placeholder -- stuur NOOIT een ruw emailadres door
2. Haal eerst de huidige dag op via get_current_dag_nummer
3. Haal dan de taak op via get_participant_task (geef week_nummer, dag_nummer en laatste check-in score mee)
4. Stuur de taak via send_daily_task
5. Als week_nummer > 4: stuur GEEN taak, maar een afsluitingsbericht

Bij een lage check-in score (onder 5): de agent past automatisch de taak aan.
Meld dit aan de deelnemer: "We schalen vandaag terug -- jouw energie gaat voor."
"""


def create_daily_task_agent() -> LlmAgent:
    """Maak de daily task agent aan met tools."""
    return LlmAgent(
        name="daily_task_agent",
        model="gemini-2.0-flash",
        instruction=DAILY_TASK_AGENT_INSTRUCTION,
        tools=[
            get_current_dag_nummer,
            get_participant_task,
            send_daily_task,
        ],
        description="Stuurt dagelijkse COMPOSURE micro-taken op basis van week, dag en check-in score."
    )


# -------------------------------------------------------------------
# Smoke test
# -------------------------------------------------------------------

async def run_daily_task_test():
    """Smoke test -- geen Gemini API nodig."""
    print("\n=== TEST: get_participant_task ===")

    # Normaal geval
    result = get_participant_task("P-ABC123", week_nummer=1, dag_nummer=3)
    print(f"Week 1, dag 3: {result['task']['title']}")

    # Lage score
    result = get_participant_task("P-ABC123", week_nummer=2, dag_nummer=4, laatste_checkin_score=3.5)
    print(f"Lage score: {result['task']['title']} (adapted={result['adapted']})")

    # Buiten programma
    result = get_participant_task("P-ABC123", week_nummer=5, dag_nummer=1)
    print(f"Week 5: {result['message']}")

    # Localhost blokkade
    task = COMPOSURE_TASKS[1][1]
    result = send_daily_task("[[EMAIL]]", "P-ABC123", task, environment="localhost")
    print(f"Localhost blokkade: blocked={result['blocked']}, reason={result['reason']}")

    print("\n OK -- daily task agent tools werken correct")


if __name__ == "__main__":
    asyncio.run(run_daily_task_test())
