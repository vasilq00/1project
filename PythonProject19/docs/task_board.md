# Practice Task Board

Статусы:

- `todo` - еще не начато.
- `in_progress` - делается сейчас.
- `blocked_manual` - требует аккаунта, ключа, Loginom/Amvera или действия студента.
- `done` - готово.

## Agent Work

| Поток | Ответственный | Статус | Результат |
| --- | --- | --- | --- |
| Backend Flask | Agent Laplace | done | `webapp/app.py`, `business_rules.py`, `cache.py`, env, requirements |
| Frontend UX | Agent Sagan | done | templates, static CSS/JS, prompt для AI-изображения |
| Отчет | Agent Locke | done | структура отчета, черновик, источники |
| Защита и README | Agent Cicero | done | план презентации, demo checklist, роли, README |
| Loginom specification | Main Codex | done | `docs/loginom_services.md` |

## Manual Work Required

| Задача | Статус | Кто делает | Что нужно получить |
| --- | --- | --- | --- |
| Скачать SQLite Instacart | blocked_manual | Аналитик | локальный файл БД или путь на сервере Loginom |
| Настроить пакет Loginom | blocked_manual | Аналитик | пакет `*.lgp` с подключением к БД |
| Опубликовать `CheckUserId` | blocked_manual | Аналитик | REST URL |
| Опубликовать `GetUserHistory` | blocked_manual | Аналитик | REST URL |
| Опубликовать `GetPurchaseRhythm` | blocked_manual | Аналитик | REST URL |
| Опубликовать `GetForgottenProducts` | blocked_manual | Аналитик | REST URL |
| Опубликовать `GetBestOrderTime` | blocked_manual | Аналитик | REST URL |
| Получить GigaChat API key | blocked_manual | Backend | значение `GIGA_KEY` для `.env`/Amvera |
| Создать GitVerse repo | blocked_manual | Команда | URL репозитория |
| Создать Amvera app | blocked_manual | Backend | публичный URL приложения |
| Сделать скриншоты | blocked_manual | Команда | Loginom, локальный Flask, Amvera, кэш, графики |

## Implementation Checklist

### Backend

- [ ] Flask app starts locally.
- [ ] `/health` returns ok.
- [ ] `/login` validates `user_id`.
- [ ] `/history` calls `CheckUserId`, `GetUserHistory`, GigaChat/cache.
- [ ] `/insights` calls additional services.
- [ ] `/api/history` returns JSON.
- [ ] `/api/insights` returns JSON.
- [ ] Missing env vars produce readable errors or demo fallback.
- [ ] SQLite cache works.

### Frontend

- [ ] Home page explains MVP and asks for `user_id`.
- [ ] Header navigation works.
- [ ] History page shows top products.
- [ ] Insights page shows three services.
- [ ] Chart.js renders at least one chart.
- [ ] Cache state is visible.
- [ ] Error and empty states are readable.

### Report

- [ ] Title page filled.
- [ ] Assignment page included or attached.
- [ ] Introduction 1-2 pages.
- [ ] Research section 5-10 pages.
- [ ] Analytical section 3-5 pages.
- [ ] Conclusion 1-2 pages.
- [ ] Sources included.
- [ ] Screenshots and code fragments included.
- [ ] Originality target: at least 50%.

### Defense

- [ ] Presentation has no more than 10 slides.
- [ ] Speech fits 7 minutes.
- [ ] Demo path rehearsed.
- [ ] Team roles and contributions are explicit.
- [ ] Cloud URL works before defense.

## Final Env Variables

```text
SECRET_KEY=
GIGA_KEY=
LOGINOM_URL_CHECK_USER=
LOGINOM_URL_HISTORY=
LOGINOM_URL_RHYTHM=
LOGINOM_URL_FORGOTTEN=
LOGINOM_URL_BEST_TIME=
CACHE_DB_PATH=llm_cache.sqlite3
PORT=8000
```


