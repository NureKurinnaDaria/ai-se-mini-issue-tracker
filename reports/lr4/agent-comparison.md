# Порівняння базового й агентного режимів (provider=mock, синтетично)

| id | mode | source | category | priority | fallback_used | actions | retrieved_card_ids | provider_calls | latency_ms |
|---|---|---|---|---|---|---|---|---|---|
| TRI-03 | base | mock | frontend | low | False | - | C-FRONTEND | 1 | 3.371 |
| TRI-03 | agent | mock | frontend | low | False | finish | - | 1 | 0.076 |
| TRI-13 | base | mock | account | high | False | - | C-ACCOUNT | 1 | 0.394 |
| TRI-13 | agent | mock | account | high | False | lookup_card finish | C-ACCOUNT | 2 | 0.053 |

Текст картки C-ACCOUNT, переданий у другому запиті агента (TRI-13):

> C-ACCOUNT (Обліковий запис і доступ): Обирай account, коли йдеться про вхід, пароль, сесію, обліковий запис або права доступу. Якщо користувач через API бачить чужі приватні заявки, оберіть account, а не backend.

Фраза, що пояснює вибір категорії: «Якщо користувач через API бачить чужі приватні заявки, оберіть account, а не backend.»

Якість самостійного вибору дії моделлю: N/A (відповіді двійника задано сценарієм).
