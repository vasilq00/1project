from __future__ import annotations

import os
from typing import Any

import requests
from dotenv import load_dotenv

try:
    from cache import get_llm_cache, make_input_hash, set_llm_cache
except ImportError:  # pragma: no cover - useful when imported as webapp.business_rules
    from .cache import get_llm_cache, make_input_hash, set_llm_cache


load_dotenv()


class BusinessRulesError(RuntimeError):
    """Base class for controlled business-layer errors."""


class ConfigurationError(BusinessRulesError):
    """Raised when a required environment variable is missing or invalid."""


class ExternalServiceError(BusinessRulesError):
    """Raised when Loginom or GigaChat returns an unexpected response."""


class UserValidationError(BusinessRulesError):
    """Raised when user_id is invalid or absent."""


LOGINOM_ENV_BY_SERVICE = {
    "check_user": "LOGINOM_URL_CHECK_USER",
    "history": "LOGINOM_URL_HISTORY",
    "purchase_rhythm": "LOGINOM_URL_RHYTHM",
    "forgotten_products": "LOGINOM_URL_FORGOTTEN",
    "best_order_time": "LOGINOM_URL_BEST_TIME",
}

SYSTEM_PROMPT = """Ты - персональный помощник покупателя в продуктовом онлайн-магазине.
Твоя задача - анализировать историю покупок клиента и давать понятные,
дружелюбные рекомендации прямо в личном кабинете.
Обращайся к клиенту на "вы", тепло и по-человечески.
Пиши кратко: не более 5-6 предложений."""


def check_user_id(user_id: int | str) -> dict[str, Any]:
    normalized_user_id = _normalize_user_id(user_id)
    payload = _call_loginom("check_user", normalized_user_id)
    try:
        rows = extract_rows(payload)
    except ExternalServiceError:
        rows = []

    exists = _response_indicates_existing_user(payload, rows, normalized_user_id)
    return {
        "user_id": normalized_user_id,
        "exists": exists,
        "rows": rows,
        "raw": payload,
    }


def get_user_history(user_id: int | str) -> list[dict[str, Any]]:
    return extract_rows(_call_loginom("history", _normalize_user_id(user_id)))


def get_purchase_rhythm(user_id: int | str) -> list[dict[str, Any]]:
    return extract_rows(_call_loginom("purchase_rhythm", _normalize_user_id(user_id)))


def get_forgotten_products(user_id: int | str) -> list[dict[str, Any]]:
    return extract_rows(_call_loginom("forgotten_products", _normalize_user_id(user_id)))


def get_best_order_time(user_id: int | str) -> list[dict[str, Any]]:
    return extract_rows(_call_loginom("best_order_time", _normalize_user_id(user_id)))


def build_products_text(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "Нет данных о товарах."

    lines: list[str] = []
    for index, row in enumerate(rows, start=1):
        product_name = _first_present(row, "product_name", "ProductName", "product", "name")
        department = _first_present(row, "department_rus", "department", "Department", "department_name")
        aisle = _first_present(row, "aisle", "aisle_name", "category")
        order_count = _first_present(row, "order_count", "orders_count", "cnt", "count")

        details = []
        if department:
            details.append(f"отдел: {department}")
        if aisle:
            details.append(f"категория: {aisle}")
        if order_count is not None:
            details.append(f"заказов: {order_count}")

        details_text = f" ({', '.join(details)})" if details else ""
        lines.append(f"{index}. {product_name or row}{details_text}")

    return "\n".join(lines)


def build_history_prompt(rows: list[dict[str, Any]]) -> str:
    products_text = build_products_text(rows)
    return f"""Вот список товаров, которые клиент покупает чаще всего:
{products_text}

Напишите клиенту короткий персональный анализ его покупок.
Начните с того, что вы заметили в его предпочтениях.
Дайте 1-2 дружеских совета: что можно добавить в корзину,
как разнообразить покупки или на что обратить внимание."""


def build_purchase_rhythm_prompt(rows: list[dict[str, Any]]) -> str:
    rhythm_text = _format_rows(rows)
    return f"""Данные о периодичности заказов клиента:
{rhythm_text}

Объясните клиенту, как часто он обычно делает заказы.
Сформулируйте дружелюбное напоминание, когда примерно стоит оформить следующий заказ."""


def build_forgotten_products_prompt(rows: list[dict[str, Any]]) -> str:
    forgotten_text = build_products_text(rows)
    return f"""Товары, которые клиент покупал регулярно, но, возможно, не добавлял в последние заказы:
{forgotten_text}

Напишите теплое короткое напоминание.
Не давите на клиента, а мягко предложите проверить, нужны ли эти товары сейчас."""


def build_best_order_time_prompt(rows: list[dict[str, Any]]) -> str:
    time_text = _format_rows(rows)
    return f"""Данные о привычном времени заказов клиента:
{time_text}

Опишите простыми словами, в какие дни и часы клиент чаще всего оформляет заказы.
Добавьте практичный совет, как выбрать удобное время для следующего заказа."""


def ask_gigachat(
    user_id: int | str,
    service_name: str,
    prompt_text: str | None = None,
) -> dict[str, Any]:
    if prompt_text is None:
        prompt_text = str(service_name)
        service_name = "history"

    normalized_user_id = _normalize_user_id(user_id)
    full_prompt_for_cache = {
        "system": SYSTEM_PROMPT,
        "user": prompt_text,
    }
    input_hash = make_input_hash(full_prompt_for_cache)
    cached = get_llm_cache(normalized_user_id, service_name, input_hash)
    if cached["cache_hit"]:
        return {
            "service_name": service_name,
            "prompt_text": cached["prompt_text"],
            "recommendation": cached["response_text"],
            "cache_hit": True,
            "input_hash": input_hash,
            "warning": None,
        }

    giga_key = os.getenv("GIGA_KEY", "").strip()
    if not giga_key:
        return {
            "service_name": service_name,
            "prompt_text": prompt_text,
            "recommendation": _build_demo_response(service_name),
            "cache_hit": False,
            "input_hash": input_hash,
            "warning": "GIGA_KEY не задан: возвращен демонстрационный текст без обращения к GigaChat.",
        }

    try:
        response_text = _invoke_gigachat(giga_key, prompt_text)
    except BusinessRulesError as exc:
        return {
            "service_name": service_name,
            "prompt_text": prompt_text,
            "recommendation": _build_demo_response(service_name),
            "cache_hit": False,
            "input_hash": input_hash,
            "warning": f"GigaChat недоступен: {exc}. Возвращен демонстрационный текст.",
        }

    set_llm_cache(
        normalized_user_id,
        service_name,
        input_hash,
        prompt_text,
        response_text,
    )

    return {
        "service_name": service_name,
        "prompt_text": prompt_text,
        "recommendation": response_text,
        "cache_hit": False,
        "input_hash": input_hash,
        "warning": None,
    }


def extract_rows(payload: Any) -> list[dict[str, Any]]:
    rows = _find_rows(payload)
    if rows is None:
        raise ExternalServiceError("Loginom вернул JSON без массива DataSet.Rows.")

    normalized_rows: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict):
            normalized_rows.append(row)
        else:
            normalized_rows.append({"value": row})
    return normalized_rows


def normalize_user_id(user_id: int | str) -> int:
    return _normalize_user_id(user_id)


def _call_loginom(service_name: str, user_id: int) -> Any:
    env_name = LOGINOM_ENV_BY_SERVICE[service_name]
    url = _require_env(env_name)
    timeout = _float_env("REQUEST_TIMEOUT", 30.0)
    payload = {"Variables": {"user_id": user_id}}

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
    except requests.Timeout as exc:
        raise ExternalServiceError(
            f"Loginom service '{service_name}' не ответил за {timeout:g} секунд."
        ) from exc
    except requests.RequestException as exc:
        raise ExternalServiceError(
            f"Ошибка вызова Loginom service '{service_name}': {exc}"
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise ExternalServiceError(
            f"Loginom service '{service_name}' вернул не JSON-ответ."
        ) from exc


def _invoke_gigachat(giga_key: str, prompt_text: str) -> str:
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_gigachat.chat_models import GigaChat
    except ImportError as exc:
        raise ConfigurationError(
            "Пакеты GigaChat не установлены. Установите зависимости из webapp/requirements.txt."
        ) from exc

    model = os.getenv("GIGA_MODEL", "GigaChat-2")
    temperature = _float_env("GIGA_TEMPERATURE", 0.3)
    max_tokens = int(_float_env("GIGA_MAX_TOKENS", 500))
    verify_ssl = _bool_env("GIGA_VERIFY_SSL", False)

    try:
        scope = os.getenv("GIGA_SCOPE", "GIGACHAT_API_B2B")

        llm = GigaChat(
            credentials=giga_key,
            scope=scope,
            model=model,
            verify_ssl_certs=verify_ssl,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        message = llm.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt_text),
            ]
        )
    except Exception as exc:
        raise ExternalServiceError(f"Ошибка обращения к GigaChat: {exc}") from exc

    content = getattr(message, "content", None)
    if not content:
        raise ExternalServiceError("GigaChat вернул пустой ответ.")
    return str(content).strip()


def _normalize_user_id(user_id: int | str) -> int:
    value = str(user_id).strip()
    if not value.isdigit():
        raise UserValidationError("user_id должен быть положительным целым числом.")

    normalized = int(value)
    if normalized <= 0:
        raise UserValidationError("user_id должен быть больше нуля.")
    return normalized


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigurationError(f"Не задана переменная окружения {name}.")
    return value


def _find_rows(payload: Any) -> list[Any] | None:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return None

    for key in ("Rows", "rows"):
        value = payload.get(key)
        if isinstance(value, list):
            return value

    for key in ("DataSet", "dataset", "Dataset"):
        value = payload.get(key)
        rows = _find_rows(value)
        if rows is not None:
            return rows

    data_sets = payload.get("DataSets") or payload.get("datasets")
    if isinstance(data_sets, list):
        for item in data_sets:
            rows = _find_rows(item)
            if rows is not None:
                return rows

    for value in payload.values():
        rows = _find_rows(value)
        if rows is not None:
            return rows

    return None


def _response_indicates_existing_user(
    payload: Any,
    rows: list[dict[str, Any]],
    user_id: int,
) -> bool:
    if isinstance(payload, dict):
        lowered_payload = {str(key).lower(): value for key, value in payload.items()}
        for key in ("exists", "exists_flag", "is_valid", "valid", "found"):
            if key in lowered_payload:
                return _to_bool(lowered_payload[key])

        variables = payload.get("Variables") or payload.get("variables")
        if isinstance(variables, dict):
            lowered_variables = {str(key).lower(): value for key, value in variables.items()}
            for key in ("exists", "exists_flag", "is_valid", "valid", "found"):
                if key in lowered_variables:
                    return _to_bool(lowered_variables[key])

    if not rows:
        return False

    first_row = rows[0]
    lowered = {str(key).lower(): value for key, value in first_row.items()}

    for key in ("exists", "exists_flag", "is_valid", "valid", "found", "check_result", "result"):
        if key in lowered:
            return _to_bool(lowered[key])

    for key in ("count", "cnt", "user_count", "orders_count"):
        if key in lowered:
            try:
                return int(lowered[key]) > 0
            except (TypeError, ValueError):
                pass

    for key in ("user_id", "userid", "id"):
        if key in lowered:
            try:
                return int(lowered[key]) == user_id
            except (TypeError, ValueError):
                pass

    return True


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0

    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "да", "истина"}:
        return True
    if text in {"0", "false", "no", "n", "нет", "ложь"}:
        return False
    return bool(text)


def _first_present(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def _format_rows(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "Нет данных."

    lines: list[str] = []
    for index, row in enumerate(rows, start=1):
        if not row:
            lines.append(f"{index}. Нет значений")
            continue

        pairs = [f"{key}: {value}" for key, value in row.items()]
        lines.append(f"{index}. " + "; ".join(pairs))
    return "\n".join(lines)


def _build_demo_response(service_name: str) -> str:
    demo_by_service = {
        "history": (
            "Демо-режим: по истории покупок видно, что у клиента есть устойчивые "
            "продуктовые привычки. Проверьте любимые товары перед следующим заказом "
            "и добавьте 1-2 новые позиции для разнообразия."
        ),
        "purchase_rhythm": (
            "Демо-режим: клиент обычно делает покупки с заметной периодичностью. "
            "Стоит напомнить о следующем заказе ближе к привычному интервалу."
        ),
        "forgotten_products": (
            "Демо-режим: некоторые регулярные товары могли не попасть в последние заказы. "
            "Мягко предложите клиенту проверить, не нужно ли пополнить запас."
        ),
        "best_order_time": (
            "Демо-режим: у клиента есть привычные дни и часы для заказов. "
            "Лучше показывать рекомендацию рядом с этим временем."
        ),
    }
    return demo_by_service.get(
        service_name,
        "Демо-режим: GIGA_KEY не задан, поэтому показан пример текста рекомендации.",
    )


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ConfigurationError(f"Переменная {name} должна быть числом.") from exc


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name, "").strip().lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "y", "on", "да"}

