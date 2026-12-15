"""Парне порівняння базового й агентного режимів на TRI-03 і TRI-13 (MockLLM).

Запуск з кореня репозиторію:  python scripts/compare_agent.py
Відповіді двійника задано сценарієм: це перевірка виконання дій застосунком,
а не якості вибору дій самою моделлю (N/A).
"""

import csv
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.providers import MockLLM  # noqa: E402
from app.triage import advise, card_text, load_cards  # noqa: E402

OUT = ROOT / "reports" / "lr4"
TITLE = "Навчальна заявка"


def _sug(category, priority, summary):
    return {"category": category, "priority": priority, "summary": summary}


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False)


CASES = {
    "TRI-03": {
        "description": "Колір рамки кнопки відрізняється від макета. "
        "Кнопка та всі інші функції працюють.",
        "base": [_dump(_sug("frontend", "low", "Колір рамки відрізняється від макета."))],
        "agent": [_dump({"action": "finish", "suggestion": _sug(
            "frontend", "low", "Колір рамки відрізняється від макета.")})],
    },
    "TRI-13": {
        "description": "Після входу користувач бачить чужі приватні заявки. "
        "Порушення розмежування доступу підтверджено.",
        "base": [_dump(_sug("account", "high", "Користувач бачить чужі приватні заявки."))],
        "agent": [
            _dump({"action": "lookup_card", "card_id": "C-ACCOUNT"}),
            _dump({"action": "finish", "suggestion": _sug(
                "account", "high", "Користувач бачить чужі приватні заявки.")}),
        ],
    },
}
FIELDS = ["id", "mode", "source", "category", "priority", "fallback_used",
          "actions", "retrieved_card_ids", "provider_calls", "latency_ms"]


def main():
    cards = load_cards()
    rows = []
    for tid, case in CASES.items():
        for mode in ("base", "agent"):
            mock = MockLLM(*case[mode])
            started = perf_counter()
            r = advise(TITLE, case["description"], mock, cards, agent=(mode == "agent"))
            ms = round((perf_counter() - started) * 1000, 3)
            rows.append({
                "id": tid, "mode": mode, "source": r["source"],
                "category": r["suggestion"].category,
                "priority": r["suggestion"].priority,
                "fallback_used": r["fallback_used"],
                "actions": " ".join(r["actions"]) or "-",
                "retrieved_card_ids": " ".join(r["retrieved_card_ids"]) or "-",
                "provider_calls": r["provider_calls"], "latency_ms": ms,
            })
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "agent-comparison.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    rule = next(c for c in cards if c["id"] == "C-ACCOUNT")["rule"]
    lines = ["# Порівняння базового й агентного режимів (provider=mock, синтетично)", "",
             "| " + " | ".join(FIELDS) + " |", "|" + "---|" * len(FIELDS)]
    lines += ["| " + " | ".join(str(r[k]) for k in FIELDS) + " |" for r in rows]
    lines += ["", "Текст картки C-ACCOUNT, переданий у другому запиті агента (TRI-13):", "",
              f"> {card_text(next(c for c in cards if c['id'] == 'C-ACCOUNT'))}", "",
              f"Фраза, що пояснює вибір категорії: «{rule.split('. ')[1]}»", "",
              "Якість самостійного вибору дії моделлю: N/A (відповіді двійника задано сценарієм)."]
    (OUT / "agent-comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
