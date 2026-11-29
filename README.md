# Sibernets — агент Meta Ads

Каждую среду агент делает четыре вещи:
1. применяет то, что ты влил;
2. снимает цифры кабинета;
3. по правилам решает, что оставить, что поставить на паузу и что заменить;
4. открывает PR с отчётом и, если нужно, с файлом изменений `changes/…json`.

**Merge = твоё одобрение.** Без Merge агент в кабинете ничего не меняет. Лимиты в `config.json` меняешь только ты: $300 в месяц, $10 в день, шаг ±20%, 7 дней обучения, не больше 3 объявлений.

---

## Часть 1. Ads Manager: подготовка кабинета (≈10 мин)
1. **Бизнес‑портфолио.** Открой business.facebook.com → Settings. В разделе Accounts должны лежать в одном бизнесе:
   - страница Sibernets (Pages);
   - Instagram `sibernets.la` (Instagram accounts);
   - рекламный кабинет (Ad accounts);
   - пиксель `1269752161690681` (Data sources → Datasets).
   Если чего‑то нет, нажми Add.
2. **Кабинет.** Ads Manager → ⚙ Settings. Проверь три настройки:
   - валюта USD, часовой пояс America/Los_Angeles;
   - карта в Billing;
   - **Account spending limit** — главная страховка, больше этой суммы кабинет не потратит. Лимит общий за всё время: поставь, например, $300 и поднимай раз в месяц.
3. **ID кабинета** возьми из адреса Ads Manager: `act=1234567890` → `1234567890`.
4. **Пиксель.** Events Manager → датасет `1269752161690681` → Overview. Событие **Lead** должно появиться после тестовой заявки с сайта, имя заявки «TEST». Сначала пусть SEO‑агент починит пиксель (задача в `handoffs/seo-agent-pixel-forms.md`).
5. **Домен (желательно).** Settings → Brand safety → Domains → Add `sibernets.com` → способ «DNS TXT». TXT‑запись добавь у регистратора домена (Squarespace). Сайт при этом не меняется, кредиты Netlify не тратятся.

## Часть 2. Доступ для агента: приложение и токен (≈10 мин)
1. **Приложение.** developers.facebook.com → My Apps → **Create app**:
   - тип **Other → Business**, имя `Sibernets Ads Agent`, бизнес‑портфолио Sibernets;
   - в приложении: Add product → **Marketing API**.
2. **Системный пользователь.** business.facebook.com → Settings → Users → **System users** → Add:
   - имя `sibernets-agent`, роль **Admin**.
3. **Assign assets** для этого пользователя:
   - Ad account → **Manage campaigns**;
   - Page Sibernets → **Create ads** (или Full control);
   - Dataset/pixel → **Manage**;
   - App `Sibernets Ads Agent` → **Manage app**.
4. **Токен.** Generate new token → приложение `Sibernets Ads Agent` → Expiration **Never** → права:
   `ads_management`, `ads_read`, `business_management`, `pages_show_list`, `pages_read_engagement`.
   Скопируй токен сразу (его показывают один раз) и никому не пересылай, даже в чат Claude.
5. **ID.** Нужны два, третий по желанию:
   - Page ID: Settings → Accounts → Pages → Sibernets;
   - Instagram ID (по желанию): Settings → Accounts → Instagram accounts;
   - ID кабинета у тебя уже есть из части 1.

## Часть 3. Облачная среда Claude Code (≈5 мин)
claude.ai/code → Environments. Можно взять ту же среду, что у SEO‑агента, или создать новую.
- **Environment variables:**
  ```
  META_ACCESS_TOKEN=<токен из части 2>
  META_AD_ACCOUNT_ID=<цифры кабинета>
  META_PAGE_ID=<ID страницы>
  META_IG_ACTOR_ID=<ID Instagram, можно пусто>
  ```
- **Network access → Custom:** добавь `graph.facebook.com`. Без него агент получит «NETWORK ERROR» и честно об этом скажет.
- Переменные видят только **новые** сессии (урок playbook №6).

## Часть 4. Задача по расписанию (≈3 мин)
claude.ai/code/routines → **New task**:
- Name: `Sibernets Meta Ads` (имя должно быть уникальным);
- Repositories: `sibernets-meta-ads`, `sibernets-website`, `sibernets-ai-agent`;
- Environment: среда из части 3;
- Schedule: по средам, 10:20 (America/Los_Angeles);
- Prompt: `Прочитай .claude/meta-ads-prompt.md и выполни все шаги.`

## Часть 5. Пробный запуск
Первая кампания (`changes/2026-12-cameras-test-01.json`) лежит в PR #1. **Merge PR #1 = одобрение этой кампании.**
1. Сначала сделай части 1–4 и влей PR #1.
2. Нажми **Run now**. Агент проверит доступ, создаст кампанию `SIB | Cameras | Leads | Test 01` и откроет PR с отчётом. Если в отчёте `MISSING` или `NETWORK ERROR`, кампания не создана: исправь среду и запусти снова.
3. Проверь в Ads Manager:
   - в каждом объявлении → Advantage+ creative все улучшения выключены;
   - объявления прошли модерацию.
   Если что‑то не так, поставь кампанию на паузу вручную и напиши агенту в отчёте.

Если Meta отклонит объявления из‑за категории **Housing**, скажи агенту. Он предложит пересоздать кампанию с этой категорией: радиус от 15 миль, без ограничений по возрасту.

---

## Твоя часть каждую неделю (~2 минуты)
- Прочитать PR в GitHub Mobile, проверить блок «Проверьте факты», нажать Merge или закрыть.
- В `feedback.md` одной строкой записать, сколько заявок с рекламы были реальными клиентами. Заявки с рекламы видно в Netlify Forms: в поле landing‑page будет `utm_source=meta`.
- Реальные фото с объектов класть в `creatives/inbox/`.

## Что где
`config.json` — лимиты. `changes/` — изменения на одобрение. `applied/` — что сделано в кабинете.
`reports/` — отчёты. `creatives/` — картинки. `handoffs/` — задачи для других агентов.
