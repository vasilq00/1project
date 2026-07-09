# Loginom Services Specification

Документ нужен для ручной части практики: аналитик команды должен собрать эти сценарии в Loginom, опубликовать их как REST-веб-сервисы и передать backend-разработчику URL каждого метода.

## Общие правила

- Входной параметр всех сервисов: `user_id`, целое число.
- Формат вызова из Flask: HTTP `POST` с JSON-телом:

```json
{
  "Variables": {
    "user_id": 1
  }
}
```

- Ожидаемый формат ответа Loginom: JSON с табличными строками в `DataSet.Rows`.
- После любого изменения пакета в Loginom нужно нажать `Обновить публикацию`, иначе Flask будет вызывать старую версию сервиса.
- Для отчета сохранить скриншоты: схема узлов, настройки входных/выходных портов, публикация веб-сервиса, пример REST-ответа.

## 1. CheckUserId

Назначение: проверить, существует ли пользователь с указанным `user_id`.

Рекомендуемый REST env:

```text
LOGINOM_URL_CHECK_USER=https://edu.loginom.dev/lgi/rest/<package_name>/CheckUserId
```

SQL:

```sql
SELECT
  CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END AS exists_flag,
  COUNT(*) AS orders_count
FROM orders
WHERE user_id = :user_id;
```

Ожидаемые поля:

| Поле | Тип | Значение |
| --- | --- | --- |
| `exists_flag` | integer | `1`, если пользователь найден, иначе `0` |
| `orders_count` | integer | количество заказов пользователя |

## 2. GetUserHistory

Назначение: показать топ-10 товаров, которые клиент чаще всего покупал раньше.

Рекомендуемый REST env:

```text
LOGINOM_URL_HISTORY=https://edu.loginom.dev/lgi/rest/<package_name>/GetUserHistory
```

SQL:

```sql
SELECT
  p.product_id,
  p.product_name,
  p.aisle,
  p.department,
  p.department_rus,
  COUNT(*) AS order_count
FROM orders AS o
JOIN orders_prior AS op ON op.order_id = o.order_id
JOIN products AS p ON p.product_id = op.product_id
WHERE o.user_id = :user_id
  AND o.eval_set = 'prior'
GROUP BY
  p.product_id,
  p.product_name,
  p.aisle,
  p.department,
  p.department_rus
ORDER BY order_count DESC, p.product_name ASC
LIMIT 10;
```

Ожидаемые поля:

| Поле | Назначение |
| --- | --- |
| `product_id` | идентификатор товара |
| `product_name` | название товара |
| `aisle` | категория |
| `department` | отдел на английском |
| `department_rus` | отдел на русском |
| `order_count` | сколько раз товар встречался в прошлых заказах |

## 3. GetPurchaseRhythm

Назначение: оценить, как часто клиент делает заказы.

Рекомендуемый REST env:

```text
LOGINOM_URL_RHYTHM=https://edu.loginom.dev/lgi/rest/<package_name>/GetPurchaseRhythm
```

SQL:

```sql
SELECT
  COUNT(*) AS orders_count,
  ROUND(AVG(days_since_prior_order), 1) AS avg_days_between_orders,
  MIN(days_since_prior_order) AS min_days_between_orders,
  MAX(days_since_prior_order) AS max_days_between_orders
FROM orders
WHERE user_id = :user_id
  AND eval_set = 'prior'
  AND days_since_prior_order IS NOT NULL;
```

Ожидаемый вывод для клиента:

- средний интервал между заказами;
- насколько регулярны покупки;
- когда примерно стоит сделать следующий заказ.

## 4. GetForgottenProducts

Назначение: найти товары, которые клиент часто покупал раньше, но не покупал в последних 3 заказах.

Рекомендуемый REST env:

```text
LOGINOM_URL_FORGOTTEN=https://edu.loginom.dev/lgi/rest/<package_name>/GetForgottenProducts
```

SQL:

```sql
WITH user_prior_orders AS (
  SELECT
    order_id,
    order_number
  FROM orders
  WHERE user_id = :user_id
    AND eval_set = 'prior'
),
last_orders AS (
  SELECT order_id
  FROM user_prior_orders
  ORDER BY order_number DESC
  LIMIT 3
),
frequent_products AS (
  SELECT
    op.product_id,
    COUNT(*) AS total_count
  FROM orders_prior AS op
  JOIN user_prior_orders AS uo ON uo.order_id = op.order_id
  GROUP BY op.product_id
  HAVING COUNT(*) >= 2
),
recent_products AS (
  SELECT DISTINCT op.product_id
  FROM orders_prior AS op
  JOIN last_orders AS lo ON lo.order_id = op.order_id
)
SELECT
  p.product_id,
  p.product_name,
  p.aisle,
  p.department_rus,
  fp.total_count
FROM frequent_products AS fp
JOIN products AS p ON p.product_id = fp.product_id
LEFT JOIN recent_products AS rp ON rp.product_id = fp.product_id
WHERE rp.product_id IS NULL
ORDER BY fp.total_count DESC, p.product_name ASC
LIMIT 10;
```

Ожидаемый вывод для клиента:

- список возможных забытых товаров;
- дружелюбное напоминание через GigaChat;
- без навязчивой формулировки.

## 5. GetBestOrderTime

Назначение: определить типичный день недели и час заказа.

Рекомендуемый REST env:

```text
LOGINOM_URL_BEST_TIME=https://edu.loginom.dev/lgi/rest/<package_name>/GetBestOrderTime
```

SQL:

```sql
SELECT
  order_dow,
  order_hour_of_day,
  COUNT(*) AS orders_count
FROM orders
WHERE user_id = :user_id
  AND eval_set = 'prior'
GROUP BY order_dow, order_hour_of_day
ORDER BY orders_count DESC, order_dow ASC, order_hour_of_day ASC
LIMIT 10;
```

Ожидаемый вывод для клиента:

- наиболее частое время заказа;
- график или список популярных временных интервалов;
- короткое объяснение от GigaChat.

## Проверка перед передачей backend

Для каждого сервиса нужно проверить:

1. Сервис опубликован в Loginom.
2. URL открывается в REST help.
3. POST-запрос с `user_id = 1` возвращает непустой результат.
4. POST-запрос с несуществующим `user_id` не ломает сервис.
5. Backend-разработчику переданы финальные URL.

## Что вставить в отчет

- Название каждого сервиса.
- Его назначение.
- SQL-запрос или скрин узлов Loginom.
- Входной параметр `user_id`.
- Пример результата.
- Как результат используется во Flask и GigaChat.
