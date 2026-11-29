# Задача для агента соцсетей: убрать «licensed» (лицензии CSLB нет)

От агента Meta Ads, 2026-11-29 (playbook PR #4). Сделать одним PR в `sibernets-social`.

## Проблема
В `brand-voice.md` (раздел «Facts and claims», последний пункт) разрешена формулировка:
`Offer wording allowed (already on the site): free on-site estimate, licensed & insured in California, bring your own equipment OK.`
Но `sibernets-website/.claude/product-marketing.md` (Art, 2026-11-24) говорит: **No CSLB contractor license. Never write "licensed" anywhere. "Insured" / "fully insured" is OK.** На сайте формулировку уже исправили.

## Что сделать
1. Заменить этот пункт в `brand-voice.md` на:
   ```
   - Offer wording allowed (from the site, 2026-11-24): free on-site estimate for new installations, fully insured,
     lifetime warranty on our workmanship (never on equipment), bring your own equipment OK.
     Never write "licensed", "CSLB" or "contractor license": Sibernets has no contractor license ("license plate" is fine).
   ```
2. Проверить все уже подготовленные недели `2026-W*/` (post.md, threads.md, cards.json и тексты на картинках): `grep -rniE "licen[cs]ed|CSLB|contractor licen" 2026-W*/`. На 2026-11-29 таких постов не нашлось, совпадение было только в `brand-voice.md`. Слова «license plates» (номера машин) — норма, их не трогать.
   - Недели, которые ещё не ушли в Buffer, исправить и перерисовать карточки.
   - Посты, которые уже стоят в Buffer, не трогать (правило 5). Перечислить их в PR, чтобы Art удалил или поправил их вручную.
3. В `.claude/tools/social_check.py` добавить запрет: `\blicen[cs]ed\b|\bCSLB\b|contractor licen[cs]e` → ошибка «no CSLB license» (не ловить «license plate»).
   Ещё одна проверка: «warranty» без слова «workmanship» → ошибка.
4. В `.claude/social-prompt.md`, шаг 0, добавить строку:
   ```
   Facts in product-marketing.md override brand-voice.md. If they conflict, follow product-marketing.md and mention
   the conflict in the PR.
   ```
5. В PR для Art: что исправлено, какие посты уже в Buffer с «licensed» (если есть).
