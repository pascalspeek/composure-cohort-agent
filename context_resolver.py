"""
context_resolver.py — Context Hygiene voor de Shopping Assistant
Dag 5: Spec-Driven Production Grade Development (whitepaper p.32-35)

Probleem: agents vullen ontbrekende data aan met wat er in hun context staat —
inclusief hardcoded e-mailadressen, API-keys, en interne URLs.

Oplossing: gebruik [[PLACEHOLDER]] syntax in specs en prompts.
Deze utility vervangt placeholders met veilige waarden uit:
  1. Runtime state (meegegeven als dict)
  2. Environment variables (fallback)
  3. Onopgelost laten als niets matcht (voorkomt silent failures)

Gherkin spec: specs/shopping_assistant.md → Scenario "Prompt injection via product name"
"""

import os
import re
from typing import Any


def resolve(template: str, state: dict[str, Any] | None = None) -> str:
    """
    Vervang [[VARIABLE_NAME]] placeholders in een string.

    Prioriteit:
      1. state dict (runtime waarden — hoogste prioriteit)
      2. os.environ (environment variables)
      3. Onopgelost laten als [[VARIABLE_NAME]] (geen silent failure)

    Args:
        template: string met optionele [[PLACEHOLDER]] syntax
        state:    dict met runtime-waarden die env vars overschrijven

    Returns:
        String met opgeloste placeholders.

    Voorbeeld:
        >>> os.environ["USER_EMAIL"] = "koper@winkel.nl"
        >>> resolve("Bevestig bestelling voor [[USER_EMAIL]]")
        'Bevestig bestelling voor koper@winkel.nl'
    """
    if not template:
        return ""

    runtime = state or {}

    def _replace(match: re.Match) -> str:
        key = match.group(1).strip()

        if key in runtime and runtime[key] is not None:
            return str(runtime[key])

        if key in os.environ and os.environ[key]:
            return os.environ[key]

        # Onopgelost laten — dit is een bewuste keuze:
        # een lege string zou PII kunnen verbergen achter stilte
        return match.group(0)

    return re.sub(r"\[\[([^\]]+)\]\]", _replace, template)


def resolve_args(arguments: dict[str, Any], state: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Doorzoek alle string-waarden in een tool-arguments dict recursief
    en los placeholders op.

    Gebruik dit als middleware vóór elke tool-aanroep (zie tool_policy_engine pattern).

    Args:
        arguments: dict met tool-argumenten (zoals doorgegeven door ADK)
        state:     optioneel dict met runtime-waarden

    Returns:
        Nieuw dict met opgeloste waarden (origineel wordt niet gemuteerd).
    """
    result = {}
    for key, value in arguments.items():
        if isinstance(value, str):
            result[key] = resolve(value, state)
        elif isinstance(value, list):
            result[key] = [
                resolve(item, state) if isinstance(item, str) else item
                for item in value
            ]
        elif isinstance(value, dict):
            result[key] = resolve_args(value, state)  # recursief
        else:
            result[key] = value
    return result


# ---------------------------------------------------------------------------
# Demo (python context_resolver.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("Context Resolver — Demo")
    print("=" * 60)

    # Simuleer environment variables (normaal al gezet in je shell)
    os.environ.setdefault("USER_EMAIL", "pascal@forgedjavea.com")
    os.environ.setdefault("SHOP_BASE_URL", "https://shop.localhost:8080")
    os.environ.setdefault("DEFAULT_CURRENCY", "EUR")

    # Runtime state die env vars overschrijft
    session_state = {
        "USER_EMAIL": "koper@winkel.nl",   # overschrijft de env var
        "CART_ID": "cart-abc-123",
    }

    print("\n📌 Scenario 1: E-mailadres via runtime state")
    raw = "Bevestigingsmail voor [[USER_EMAIL]] (cart: [[CART_ID]])"
    resolved = resolve(raw, session_state)
    print(f"  Invoer  : {raw}")
    print(f"  Uitvoer : {resolved}")

    print("\n📌 Scenario 2: URL via environment variable")
    raw = "Verbinding met [[SHOP_BASE_URL]]/api/checkout"
    resolved = resolve(raw)   # geen state — valt terug op env var
    print(f"  Invoer  : {raw}")
    print(f"  Uitvoer : {resolved}")

    print("\n📌 Scenario 3: Onopgeloste placeholder (geen match)")
    raw = "Lever bij [[DELIVERY_ADDRESS]]"
    resolved = resolve(raw)
    print(f"  Invoer  : {raw}")
    print(f"  Uitvoer : {resolved}  ← blijft zichtbaar, geen silent failure")

    print("\n📌 Scenario 4: resolve_args() op tool-argumenten")
    tool_args = {
        "to":      "[[USER_EMAIL]]",
        "subject": "Bestelling bevestigd",
        "body":    "Hoi, je bestelling [[ORDER_ID]] is verzonden naar [[SHOP_BASE_URL]]",
        "tags":    ["[[DEFAULT_CURRENCY]]", "nieuw"],
    }
    resolved_args = resolve_args(tool_args, {"ORDER_ID": "ORD-9981"})
    print("  Invoer:")
    for k, v in tool_args.items():
        print(f"    {k}: {v}")
    print("  Uitvoer:")
    for k, v in resolved_args.items():
        print(f"    {k}: {v}")

    print("\n📌 Scenario 5: Integratie met Policy Server (PII-preventie)")
    print("  Zonder resolver:")
    raw_args = {"to": "echtemail@voorbeeld.nl", "body": "test"}
    print(f"    {raw_args}  ← wordt geblokkeerd door structural_pii laag")
    print("  Met resolver (spec gebruikt [[USER_EMAIL]]):")
    safe_args = resolve_args({"to": "[[USER_EMAIL]]", "body": "test"}, session_state)
    print(f"    {safe_args}  ← passeert PII-check, waarde komt uit veilige bron")

    print("\n" + "=" * 60)
    print("Demo klaar. Importeer resolve() en resolve_args() in je agent.")
    print("=" * 60)
