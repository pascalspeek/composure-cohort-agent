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
    # -------------------------------------------------------------------
    # Week 1 — SCAN: "See your pattern before it runs you"
    # Kernthema: drie drukresponsen (freeze/force/chaos), tripwire, daglogboek
    # Dagelijks 2 min: noteer het moment van druk en wat je deed.
    # -------------------------------------------------------------------
    1: {
        1: {
            "title": "Herken je drukrespons",
            "instruction": (
                "COMPOSURE begint met zien. Drie drukresponsen: FREEZE (vertragen, uitstellen, niet beslissen), "
                "FORCE (doorduwen, domineren, overreageren) of CHAOS (overzicht kwijt, reactief, springen van de hak op de tak). "
                "Denk aan een situatie van de afgelopen week onder druk. "
                "Welk patroon herkende jij? Schrijf het op — geen filter, gewoon eerlijk. Dit is je nulmeting."
            ),
            "duration_min": 5,
            "focus": "patroonherkenning"
        },
        2: {
            "title": "Drukprofiel — 3 situaties",
            "instruction": (
                "Roep drie situaties op uit de afgelopen 30 dagen waarin je druk voelde. "
                "Schrijf voor elke situatie in 1 zin: wat gebeurde er, wat deed je lichaam, "
                "was het freeze/force/chaos? Dit is je persoonlijk drukprofiel — de basis van alles wat volgt."
            ),
            "duration_min": 10,
            "focus": "zelfdiagnose"
        },
        3: {
            "title": "Tripwire identificeren",
            "instruction": (
                "Jouw tripwire is het eerste signaal dat je systeem in drukrespons gaat — "
                "voordat je het bewust merkt. Fysiek (spanning in schouders, snellere ademhaling, hitte) "
                "of mentaal (versneld denken, leegte, tunnelvisie). "
                "Wat is jouw eerste signaal? Schrijf het exact op. "
                "Dit is je persoonlijk alarm. We bouwen hier de komende weken op."
            ),
            "duration_min": 5,
            "focus": "tripwire"
        },
        4: {
            "title": "Daglogboek — avondprotocol",
            "instruction": (
                "Vanavond: zet 2 minuten apart en beantwoord drie vragen in je notitieboek of telefoon: "
                "1. Was er vandaag een moment van druk? Wanneer? "
                "2. Wat deed mijn systeem? (freeze / force / chaos) "
                "3. Wat was mijn eerste fysieke signaal? "
                "Niet analyseren. Niet beoordelen. Gewoon zien. Doe dit elke avond tot dag 5."
            ),
            "duration_min": 2,
            "focus": "daglogboek"
        },
        5: {
            "title": "Week 1 check-in + livesessie prep",
            "instruction": (
                "Check-in: geef jezelf een score 1-10 voor deze week en schrijf 1 zin: "
                "wat heeft deze week jouw composure getest? "
                "Kies ook welke situatie je wil bespreken in de live Zoom sessie — "
                "niet de veiligste, maar de situatie waarvan je het meest wil leren."
            ),
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    # -------------------------------------------------------------------
    # Week 2 — RESET: "Return to control while the pressure is still on"
    # Kernframework: R·E·S·E·T
    #   R — Recognise (tripwire)
    #   E — Exhale (4 in, 6 uit)
    #   S — Scan (feit vs. dreigingssignaal)
    #   E — Elect (kies bewust je volgende actie)
    #   T — Take Action (voer uit vanuit controle)
    # Dagelijks: 1 geplande RESET vóór moeilijk gesprek, meeting of beslissing
    # -------------------------------------------------------------------
    2: {
        1: {
            "title": "Het R·E·S·E·T Framework leren",
            "instruction": (
                "Week 2 geeft je een tool, geen theorie. Het R·E·S·E·T Framework: "
                "R — RECOGNISE: merk je tripwire op (je persoonlijke alarmsignaal uit week 1). "
                "E — EXHALE: adem 4 tellen in, 6 tellen uit. Één keer is genoeg — dit activeert je parasympatisch zenuwstelsel. "
                "S — SCAN: wat gebeurt er werkelijk? Scheid feiten van dreigingssignalen. "
                "E — ELECT: kies je volgende actie bewust — niet reactief. "
                "T — TAKE ACTION: voer uit. Spreek, beslis, of pauzeer — maar kies het. "
                "Doe de RESET nu, op dit moment. Noteer hoe het voelde in 1 zin."
            ),
            "duration_min": 5,
            "focus": "RESET-framework"
        },
        2: {
            "title": "RESET vóór een moeilijk gesprek",
            "instruction": (
                "Kies vandaag één meeting, call of gesprek waarbij je vooraf spanning voelt. "
                "Voer de volledige R·E·S·E·T uit 5 minuten voor het begint — niet erna, niet tijdens. Ervoor. "
                "Na afloop: zat je anders in de situatie? Eén woord is genoeg als notitie."
            ),
            "duration_min": 5,
            "focus": "RESET-toepassing"
        },
        3: {
            "title": "Beweging als regulatie-instrument",
            "instruction": (
                "Het RESET Framework werkt omdat het je fysiologie verandert — niet je gedachten. "
                "Beweging versterkt dat effect. Bouw vandaag een fysieke onderbreking in na een zware periode: "
                "10 minuten lopen, traplopen, buiten staan. Geen sport nodig. Gewoon bewegen. "
                "Noteer het verschil in je staat daarna in 1 zin."
            ),
            "duration_min": 10,
            "focus": "fysiologie"
        },
        4: {
            "title": "RESET vóór een beslissing",
            "instruction": (
                "Gebruik R·E·S·E·T vandaag vóór een beslissing die je moet nemen — klein of groot. "
                "Niet achteraf. Ervoor. "
                "Noteer: hoe helder voelde de beslissing na de RESET vergeleken met jouw normale manier? "
                "Een beslissing vanuit controletoestand is altijd beter dan een reactie vanuit drukrespons."
            ),
            "duration_min": 5,
            "focus": "RESET-beslissing"
        },
        5: {
            "title": "Week 2 check-in",
            "instruction": (
                "Check-in: score 1-10. "
                "Schrijf 2 zinnen: wanneer heb je R·E·S·E·T gebruikt deze week, en wat merkte je? "
                "Als je hem niet hebt gebruikt — wat hield je tegen? Dat is ook waardevolle data. "
                "Volgende week: beslissen terwijl het systeem actief is."
            ),
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    # -------------------------------------------------------------------
    # Week 3 — DECIDE: "Make clear decisions under real pressure"
    # Kernframework: D·E·C·I·D·E
    #   D — Detect (urgent of voelt urgent?)
    #   E — Exhale (RESET eerst — altijd)
    #   C — Clarify (beslissing in 1 zin)
    #   I — Identify (min. 3 opties)
    #   D — Decide (commit)
    #   E — Execute
    # Dagelijks: 1 beslissing nemen met D·E·C·I·D·E structuur
    # -------------------------------------------------------------------
    3: {
        1: {
            "title": "Het D·E·C·I·D·E Framework leren",
            "instruction": (
                "Slechte beslissingen onder druk worden niet gemaakt door domme mensen. "
                "Ze worden gemaakt door slimme mensen wier beslissingsproces is gekaapt door drukrespons. "
                "Het D·E·C·I·D·E Framework: "
                "D — DETECT: is dit echt urgent, of voelt het urgent? Vraag: wat gebeurt er als ik 30 seconden wacht? "
                "E — EXHALE: RESET eerst. Altijd. Een beslissing vanuit drukrespons is een reactie, geen beslissing. "
                "C — CLARIFY: wat is de werkelijke vraag? Formuleer de beslissing in 1 zin. "
                "I — IDENTIFY: benoem minimaal 3 opties — ook imperfecte. De derde optie is vaak de beste. "
                "D — DECIDE: kies. Commit. Een beslissing is altijd beter dan verlamming. "
                "E — EXECUTE: voer uit. "
                "Pas D·E·C·I·D·E nu toe op één beslissing die je vandaag hebt."
            ),
            "duration_min": 10,
            "focus": "DECIDE-framework"
        },
        2: {
            "title": "90-seconden beslissing",
            "instruction": (
                "Kies een beslissing die je al uitstelt. Geef jezelf exact 90 seconden. "
                "Doorloop D·E·C·I·D·E. Beslis. "
                "Schrijf daarna op: bij welke stap liep je vast? "
                "Tijdsdruk verbetert beslissingen niet — maar het onthult precies waar je stopt."
            ),
            "duration_min": 5,
            "focus": "beslissingsdiscipline"
        },
        3: {
            "title": "Moeilijk gesprek — voer het vandaag",
            "instruction": (
                "Er is een gesprek dat je uitstelt. Vandaag doe je het. "
                "Prep: schrijf max 3 zinnen op — wat je wil zeggen, direct, respectvol, helder. "
                "Doe R·E·S·E·T vlak voor het gesprek. "
                "Daarna: wat merkte je in je lichaam? Was dit een freeze-, force- of chaos-situatie?"
            ),
            "duration_min": 10,
            "focus": "communicatie-onder-druk"
        },
        4: {
            "title": "Beslislog — real-time scenario-analyse",
            "instruction": (
                "Houd vandaag een beslislog bij. Noteer voor elke beslissing: "
                "1. Was het echt urgent of voelde het urgent? "
                "2. Hoeveel opties had je? "
                "3. Welk drukpatroon (freeze/force/chaos) voelde je? "
                "Aan het einde van de dag zie je patronen die je normaal nooit opmerkt."
            ),
            "duration_min": 5,
            "focus": "scenario-analyse"
        },
        5: {
            "title": "Week 3 check-in",
            "instruction": (
                "Check-in: score 1-10. "
                "Schrijf 2 zinnen: welke situatie testte jouw composure het meest? "
                "Hoe reageerde jij versus hoe wilde jij reageren? "
                "Het verschil tussen reactie en respons — dat is precies wat week 3 over gaat."
            ),
            "duration_min": 10,
            "focus": "reflectie"
        },
    },
    # -------------------------------------------------------------------
    # Week 4 — TRANSFER: "Your COMPOSURE Protocol meets your real world"
    # Kernthema: persoonlijk COMPOSURE Protocol, Protocol Builder, terugvalherkenning
    # Volledig protocol: SCAN + RESET + DECIDE + TRANSFER
    # Protocol Builder — 4 vragen per situatie:
    #   1. Wat is de situatie? (precies benoemen)
    #   2. Hoe voelt mijn tripwire hier?
    #   3. Welke RESET gebruik ik? (volledig of R+E verkorte versie)
    #   4. Wat is mijn beslisval? (waar ga ik de mist in?)
    # Dagelijks: protocol toepassen en 1 situatie documenteren
    # -------------------------------------------------------------------
    4: {
        1: {
            "title": "Jouw 3 meest kritische situaties",
            "instruction": (
                "Week 4 gaat niet over nieuwe tools. Het gaat over transfer — "
                "alles wat je hebt gebouwd toepassen in de situaties die er het meest toe doen. "
                "Benoem je 3 hoogrisicosituaties: niet 'onder druk', maar precies: "
                "'De maandagse partnermeeting waar mijn autoriteit in twijfel wordt getrokken.' "
                "'Het gesprek met mijn CFO als cijfers tegenvallen.' "
                "Vaag is geen doel. Precies is het doel."
            ),
            "duration_min": 10,
            "focus": "situatie-identificatie"
        },
        2: {
            "title": "Protocol Builder — situatie 1",
            "instruction": (
                "Bouw vandaag het COMPOSURE Protocol voor je eerste kritische situatie. "
                "4 vragen: "
                "1. Wat is de situatie precies? (1 zin) "
                "2. Hoe voelt mijn tripwire in deze situatie? (kan anders zijn dan normaal) "
                "3. Welke RESET gebruik ik? Volledige R·E·S·E·T of verkorte R+E? (ken de versie van tevoren) "
                "4. Wat is mijn beslisval hier? (waar ga ik de mist in in deze specifieke context?) "
                "Dit document presenteer je in de livesessie."
            ),
            "duration_min": 15,
            "focus": "protocol-builder"
        },
        3: {
            "title": 