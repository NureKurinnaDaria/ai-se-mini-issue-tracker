"""Оцінювання правил і пошуку карток на 20 контрольних заявках (ЛР4).

Запуск з кореня репозиторію:  python scripts/evaluate_triage.py [мітка_прогону]
Класифікатор отримує лише title і description; еталони бачить тільки цей скрипт.
"""

import csv
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.triage import advise, load_cards, select_cards  # noqa: E402

OUT = ROOT / "reports" / "lr4"
FIVE = ("TRI-03", "TRI-07", "TRI-13", "TRI-18", "TRI-19")
FIELDS = [
    "run_id", "id", "mode", "provider", "prompt_version", "source",
    "expected_category", "expected_priority", "category", "priority",
    "raw_valid", "fallback_used", "error_code", "provider_calls",
    "latency_ms", "selected_card_ids", "retrieved_card_ids", "summary",
]


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(run_id):
    cases = load_jsonl(ROOT / "data" / "triage-test.jsonl")
    cards = load_cards()
    rows = []
    for case in cases:
        started = perf_counter()
        result = advise(case["title"], case["description"], None, cards)
        latency = (perf_counter() - started) * 1000
        selected = select_cards(case["title"], case["description"], cards)
        s = result["suggestion"]
        rows.append({
            "run_id": run_id, "id": case["id"], "mode": "rules",
            "provider": "none", "prompt_version": "N/A",
            "source": result["source"],
            "expected_category": case["expected_category"],
            "expected_priority": case["expected_priority"],
            "category": s.category, "priority": s.priority,
            "raw_valid": "N/A", "fallback_used": result["fallback_used"],
            "error_code": result["error_code"],
            "provider_calls": result["provider_calls"],
            "latency_ms": round(latency, 3),
            "selected_card_ids": " ".join(c["id"] for c in selected),
            "retrieved_card_ids": " ".join(result["retrieved_card_ids"]),
            "summary": s.summary,
        })

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"results-{run_id}.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    n = len(rows)
    cat = sum(r["category"] == r["expected_category"] for r in rows)
    pri = sum(r["priority"] == r["expected_priority"] for r in rows)
    both = sum(
        r["category"] == r["expected_category"]
        and r["priority"] == r["expected_priority"]
        for r in rows
    )
    hit = sum(
        f"C-{r['expected_category'].upper()}" in r["selected_card_ids"].split()
        for r in rows
    )
    fb = sum(r["fallback_used"] for r in rows)
    lat = [r["latency_ms"] for r in rows]
    lines = [
        f"# Результати прогону {run_id} (правила, provider=disabled)",
        "",
        f"- Точність категорії: {cat}/{n} = {cat / n:.2f}",
        f"- Точність пріоритету: {pri}/{n} = {pri / n:.2f}",
        f"- Обидві мітки: {both}/{n} = {both / n:.2f}",
        f"- Hit@2 (пошук карток): {hit}/{n} = {hit / n:.2f}",
        "- Частка відповідей за схемою: N/A (спроб виклику провайдера 0)",
        f"- Частка fallback: {fb}/{n} = {fb / n:.2f} "
        "(у режимі disabled fallback за визначенням)",
        f"- Час, мс: медіана {statistics.median(lat):.3f}, "
        f"максимум {max(lat):.3f}, вимірів {n}",
        "",
        "## Помилки",
        "",
    ]
    for r in rows:
        if (r["category"], r["priority"]) != (
            r["expected_category"], r["expected_priority"]
        ):
            lines.append(
                f"- {r['id']}: еталон {r['expected_category']}/"
                f"{r['expected_priority']}, отримано {r['category']}/"
                f"{r['priority']}, картки {r['selected_card_ids']}"
            )
    lines += ["", "## П'ять підсумків для перевірки рецензентом", ""]
    for r in rows:
        if r["id"] in FIVE:
            lines.append(f"- {r['id']} ({r['source']}): {r['summary']}")
    (OUT / f"metrics-{run_id}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "rules-v1")
