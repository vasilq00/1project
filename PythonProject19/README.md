# Instacart Client Analytics MVP

Учебный MVP клиентского аналитического сервиса по данным Instacart. Приложение объединяет Loginom REST services, Flask, GigaChat, SQLite cache, Chart.js и деплой в Amvera.

Пользовательский сценарий: клиент вводит `user_id`, Flask проверяет его через Loginom, запускает аналитические сервисы, показывает таблицы/графики и формирует короткие рекомендации через GigaChat. Повторные LLM-ответы сохраняются в SQLite.

## Структура

```text
.
├── app.py                  # root entrypoint для деплоя из корня
├── Procfile                # gunicorn --chdir webapp app:app
├── requirements.txt        # зависимости для деплоя из корня
├── runtime.txt             # Python runtime hint
├── README.md
├── docs/
│   ├── loginom_services.md
│   ├── task_board.md
│   ├── report_outline.md
│   ├── report_draft.md
│   ├── sources.md
│   ├── presentation_plan.md
│   ├── demo_checklist.md
│   └── team_tasks.md
└── webapp/
    ├── app.py              # основной Flask backend
    ├── business_rules.py
    ├── cache.py
    ├── requirements.txt    # зависимости, если деплоится только webapp/
    ├── .env.example
    ├── templates/
    └── static/
```

## Переменные окружения

Скопируйте `webapp/.env.example` в `webapp/.env` для локального запуска или задайте эти переменные в Amvera:

```env
SECRET_KEY=replace_with_random_secret
PORT=8000
FLASK_DEBUG=0

LOGINOM_URL_CHECK_USER=https://edu.loginom.dev/lgi/rest/<package>/CheckUserId
LOGINOM_URL_HISTORY=https://edu.loginom.dev/lgi/rest/<package>/GetUserHistory
LOGINOM_URL_RHYTHM=https://edu.loginom.dev/lgi/rest/<package>/GetPurchaseRhythm
LOGINOM_URL_FORGOTTEN=https://edu.loginom.dev/lgi/rest/<package>/GetForgottenProducts
LOGINOM_URL_BEST_TIME=https://edu.loginom.dev/lgi/rest/<package>/GetBestOrderTime
REQUEST_TIMEOUT=30

GIGA_KEY=your_gigachat_api_key
GIGA_MODEL=GigaChat-2
GIGA_VERIFY_SSL=false
GIGA_TEMPERATURE=0.3
GIGA_MAX_TOKENS=500

CACHE_DB_PATH=llm_cache.sqlite3
```

Если `GIGA_KEY` пустой, backend вернет демонстрационный текст. Loginom URL нужны для реального анализа.

## Локальный запуск из корня

```powershell
cd C:\Users\a1420\Downloads\t
py -3 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Открыть:

```text
http://127.0.0.1:8000
```

## Локальный запуск из webapp

```powershell
cd C:\Users\a1420\Downloads\t\webapp
py -3 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## Маршруты

- `/` - главная страница.
- `/login` - ввод `user_id`.
- `/history` - топ покупок и рекомендация.
- `/insights` - ритм покупок, забытые товары, лучшее время заказа, Chart.js графики.
- `/api/history` - JSON API истории.
- `/api/insights` - JSON API аналитики.
- `/health` - проверка env без раскрытия секретов.

## Loginom

Сервисы и SQL описаны в `docs/loginom_services.md`. Минимально нужны:

- `CheckUserId`;
- `GetUserHistory`;
- `GetPurchaseRhythm`;
- `GetForgottenProducts`;
- `GetBestOrderTime`.

Типовой POST payload:

```json
{
  "Variables": {
    "user_id": 1
  }
}
```

После изменения пакета в Loginom обязательно обновить публикацию веб-сервиса.

## Кэш GigaChat

`cache.py` хранит ответы в SQLite по ключу `user_id + service_name + input_hash`. Для защиты покажите:

1. первый запуск сервиса;
2. повторный запуск того же запроса;
3. индикатор `Ответ из кэша` в интерфейсе или `cache_hit=true` в JSON.

## Деплой на Amvera

Вариант A - деплой всего репозитория из корня:

1. Подключить GitVerse-репозиторий или загрузить корневую папку проекта.
2. Убедиться, что в корне есть `requirements.txt`, `Procfile`, `app.py`.
3. В Amvera задать env vars из `.env.example`; `.env` с секретами в репозиторий не добавлять.
4. Установить `containerPort=8000`.
5. Запустить сборку и приложение.
6. Проверить `/`, `/health`, `/history`, `/insights`.

Вариант B - деплой только папки `webapp/`:

1. Загрузить содержимое `webapp/` как приложение.
2. Использовать `webapp/requirements.txt`.
3. Стартовая команда: `python app.py` или аналогичная команда Amvera для Python-приложения.
4. Env vars такие же, как в `webapp/.env.example`.

`app.py` читает порт из `PORT` и слушает `0.0.0.0`, поэтому подходит для облачного запуска.

## Что остается вручную

- Опубликовать Loginom REST-сервисы и вставить реальные URL.
- Получить `GIGA_KEY`.
- Создать GitVerse-репозиторий и загрузить код без секретов.
- Создать Amvera app и проверить облачный URL.
- Заполнить placeholders в `docs/report_draft.md`.
- Добавить скриншоты в отчет и презентацию.

## Материалы для сдачи

- `docs/report_draft.md` - черновик отчета.
- `docs/report_outline.md` - структура отчета.
- `docs/sources.md` - источники.
- `docs/presentation_plan.md` - план презентации до 10 слайдов.
- `docs/demo_checklist.md` - сценарий демо.
- `docs/team_tasks.md` - распределение ролей.
- `docs/task_board.md` - общий чеклист работ.
