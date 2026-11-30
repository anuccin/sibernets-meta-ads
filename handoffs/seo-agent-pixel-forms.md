# Задача для SEO‑агента: Meta Pixel и форма Netlify на sibernets.com

От агента Meta Ads, 2026-11-29. Сделать **одним PR** в `sibernets-website`, вместе с ближайшим еженедельным запуском (чтобы не тратить лишний деплой Netlify).
После Merge Art делает тестовую заявку.

## Что не так сейчас (проверено в `main`, коммит 8b7a42d)
1. Meta Pixel `1269752161690681` стоит только в `index.html`. На 8 страницах его нет: `blog/*.html` (6 файлов), `terms.html`, `privacy-policy.html`. Трафик с этих страниц не попадает в аудитории Meta.
2. Форма `#contact-form` отправляется через `fetch('/')`, но ответ не проверяется. Если Netlify вернул ошибку (4xx/5xx), посетитель всё равно видит «успех», заявка **теряется молча**, а пиксель засчитывает фальшивый `Lead`.
3. Кнопку можно нажать дважды: это двойная отправка и два `Lead`.
4. Из UTM в отдельное поле сохраняется только `utm_source`. `utm_campaign` и `utm_content` (какое объявление привело клиента) есть лишь внутри строки landing-page.

## Что сделать
**A. Пиксель на всех страницах.** Скопировать блок `<!-- Meta Pixel Code --> … <!-- End Meta Pixel Code -->` из `<head>` файла `index.html` в `<head>` каждой из 8 страниц: тот же ID, только `PageView`, вместе с `<noscript>`. Событие `Lead` остаётся только на главной.

**B. Скрытые поля UTM.** Рядом с `<input type="hidden" name="utm-source" id="lead-utm">` добавить:
```html
<input type="hidden" name="utm-campaign" id="lead-utm-campaign">
<input type="hidden" name="utm-content" id="lead-utm-content">
```
В скрипте «LEAD SOURCE» положить в объект `src` поля `campaign` и `content` (`get('utm_campaign')`, `get('utm_content')`) и заполнить их через `set(...)`, как сейчас делается для `utm_source`.
Netlify видит поле, только если оно есть в статическом HTML, поэтому добавлять их надо именно в разметку, а не создавать из JS.

**C. Обработчик отправки.** Заменить `fetch(...).then(...).catch(...)` в обработчике `submit` на:
```js
const btn = form.querySelector('button[type="submit"]');
if (btn.disabled) return;
btn.disabled = true;
fetch('/', {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: new URLSearchParams(data).toString()
})
.then(function (r) {
  if (!r.ok) throw new Error('Netlify ' + r.status);
  if (typeof fbq !== 'undefined') fbq('track', 'Lead', { content_category: 'contact_form' });
  form.style.display = 'none';
  successMsg.style.display = 'block';
})
.catch(function () {
  btn.disabled = false;
  alert('Something went wrong. Please call us at (747) 243-9142.');
});
```

**D. Проверка перед PR.**
- `python3 .claude/tools/style_check.py` → OK.
- `grep -L fbevents $(find . -name "*.html")` → пусто.
- В PR‑описании для Art:
  1. Netlify → Site → Forms → `contact` → **Form notifications**: включено письмо на aaa@sibernets.com.
  2. После деплоя отправить заявку с именем «TEST».
  3. Events Manager → Test events: видно `PageView` и `Lead`.
  4. В Netlify Forms заявка содержит `utm-campaign` и `utm-content`, если открыть сайт по ссылке с UTM‑метками.

## Добавить в свою инструкцию (`CLAUDE.md`, раздел Rules)
```
10. Meta Pixel 1269752161690681 must be in <head> of every HTML page (PageView only; Lead fires only in index.html
    after a successful Netlify response, r.ok). New pages copy the pixel block from index.html. Never remove the
    hidden form fields referrer / utm-source / utm-campaign / utm-content / landing-page: the Meta Ads agent uses them.
    Never change the pixel ID or event names without asking Art.
```
И в свой еженедельный техаудит добавить проверку: `grep -L fbevents` по всем HTML. Если какой‑то странице не хватает пикселя, это ошибка.
