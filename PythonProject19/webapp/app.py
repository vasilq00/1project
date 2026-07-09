from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for


BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

import business_rules as rules  # noqa: E402
from cache import get_db_path  # noqa: E402


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.secret_key = os.getenv("SECRET_KEY", "change-me-for-local-dev-only")
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_AS_ASCII=False,
    )

    register_routes(app)
    return app


def register_routes(app: Flask) -> None:
    @app.get("/")
    def index():
        return render_template(
            "index.html",
            user_id=session.get("user_id"),
            error=None,
            products=None,
            recommendation=None,
            cache_hit=None,
        )

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return redirect(url_for("index"))

        try:
            user_id = _request_user_id(required=True)
            check_result = rules.check_user_id(user_id)
            if not check_result["exists"]:
                return (
                    render_template(
                        "index.html",
                        user_id=None,
                        error=f"Пользователь user_id={user_id} не найден в Loginom.",
                        products=None,
                        recommendation=None,
                        cache_hit=None,
                    ),
                    404,
                )

            session["user_id"] = check_result["user_id"]
            return redirect(url_for("index"))
        except rules.BusinessRulesError as exc:
            return (
                render_template(
                    "index.html",
                    user_id=session.get("user_id"),
                    error=str(exc),
                    products=None,
                    recommendation=None,
                    cache_hit=None,
                ),
                _status_for_error(exc),
            )

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        session.clear()
        return redirect(url_for("index"))

    @app.route("/history", methods=["GET", "POST"])
    def history():
        user_id = session.get("user_id")
        if not user_id:
            return render_template(
                "history.html",
                user_id=None,
                error=None,
                products=None,
                recommendation=None,
                cache_hit=None,
            )

        if request.method == "GET":
            return render_template(
                "history.html",
                user_id=user_id,
                error=None,
                products=None,
                recommendation=None,
                cache_hit=None,
            )

        try:
            result = _build_history_result(user_id)
            return render_template(
                "history.html",
                user_id=user_id,
                error=result.get("warning"),
                products=result["rows"],
                recommendation=result["recommendation"],
                cache_hit=result["cache_hit"],
            )
        except rules.BusinessRulesError as exc:
            return (
                render_template(
                    "history.html",
                    user_id=user_id,
                    products=None,
                    recommendation=None,
                    cache_hit=None,
                    error=str(exc),
                ),
                _status_for_error(exc),
            )

    @app.route("/insights", methods=["GET", "POST"])
    def insights():
        user_id = session.get("user_id")
        if not user_id:
            return render_template(
                "insights.html",
                user_id=None,
                error=None,
                insights=None,
                chart_data={},
                recommendation=None,
                cache_hit=None,
            )

        if request.method == "GET":
            return render_template(
                "insights.html",
                user_id=user_id,
                error=None,
                insights=None,
                chart_data={},
                recommendation=None,
                cache_hit=None,
            )

        try:
            insight_items = _build_insight_results(user_id)
            return render_template(
                "insights.html",
                user_id=user_id,
                error=None,
                insights=_insights_for_template(insight_items),
                chart_data=_chart_data_from_insights(insight_items),
                recommendation=_combined_recommendation(insight_items),
                cache_hit=_cache_hit_for_items(insight_items),
            )
        except rules.BusinessRulesError as exc:
            return (
                render_template(
                    "insights.html",
                    user_id=user_id,
                    error=str(exc),
                    insights=None,
                    chart_data={},
                    recommendation=None,
                    cache_hit=None,
                ),
                _status_for_error(exc),
            )

    @app.route("/api/history", methods=["GET", "POST"])
    def api_history():
        try:
            user_id = _request_user_id(required=False) or _session_user_id()
            result = _build_history_result(user_id)
            return jsonify({"ok": True, "user_id": user_id, **result})
        except rules.BusinessRulesError as exc:
            return jsonify({"ok": False, "error": str(exc)}), _status_for_error(exc)

    @app.route("/api/insights", methods=["GET", "POST"])
    def api_insights():
        try:
            user_id = _request_user_id(required=False) or _session_user_id()
            service = request.args.get("service") or _json_body().get("service") or "all"
            items = _build_insight_results(user_id, service=service)
            return jsonify(
                {
                    "ok": True,
                    "user_id": user_id,
                    "insights": items,
                    "chart_data": _chart_data_from_insights(items),
                }
            )
        except rules.BusinessRulesError as exc:
            return jsonify({"ok": False, "error": str(exc)}), _status_for_error(exc)

    @app.get("/health")
    def health():
        env_status = {
            name: bool(os.getenv(name, "").strip())
            for name in (
                "LOGINOM_URL_CHECK_USER",
                "LOGINOM_URL_HISTORY",
                "LOGINOM_URL_RHYTHM",
                "LOGINOM_URL_FORGOTTEN",
                "LOGINOM_URL_BEST_TIME",
                "GIGA_KEY",
                "SECRET_KEY",
            )
        }
        return jsonify(
            {
                "ok": True,
                "service": "instacart-flask-mvp",
                "cache_db": str(get_db_path()),
                "env": env_status,
            }
        )


def _build_history_result(user_id: int) -> dict[str, Any]:
    rows = rules.get_user_history(user_id)
    prompt_text = rules.build_history_prompt(rows)
    llm_result = rules.ask_gigachat(user_id, "history", prompt_text)

    return {
        "title": "Топ покупок клиента",
        "rows": rows,
        "columns": _columns_for_rows(rows),
        "prompt_text": llm_result["prompt_text"],
        "recommendation": llm_result["recommendation"],
        "cache_hit": llm_result["cache_hit"],
        "input_hash": llm_result["input_hash"],
        "warning": llm_result["warning"],
    }


def _build_insight_results(user_id: int, service: str = "all") -> list[dict[str, Any]]:
    service_builders: dict[str, tuple[str, Callable[[int], list[dict[str, Any]]], Callable[[list[dict[str, Any]]], str]]] = {
        "purchase_rhythm": (
            "Ритм покупок",
            rules.get_purchase_rhythm,
            rules.build_purchase_rhythm_prompt,
        ),
        "forgotten_products": (
            "Товары, которые клиент мог забыть",
            rules.get_forgotten_products,
            rules.build_forgotten_products_prompt,
        ),
        "best_order_time": (
            "Лучшее время для заказа",
            rules.get_best_order_time,
            rules.build_best_order_time_prompt,
        ),
    }

    if service != "all" and service not in service_builders:
        raise rules.UserValidationError(
            "service должен быть одним из: all, purchase_rhythm, forgotten_products, best_order_time."
        )

    selected = service_builders.items() if service == "all" else [(service, service_builders[service])]
    results: list[dict[str, Any]] = []
    for service_name, (title, data_loader, prompt_builder) in selected:
        rows = data_loader(user_id)
        prompt_text = prompt_builder(rows)
        llm_result = rules.ask_gigachat(user_id, service_name, prompt_text)
        results.append(
            {
                "service_name": service_name,
                "title": title,
                "rows": rows,
                "columns": _columns_for_rows(rows),
                "prompt_text": llm_result["prompt_text"],
                "recommendation": llm_result["recommendation"],
                "cache_hit": llm_result["cache_hit"],
                "input_hash": llm_result["input_hash"],
                "warning": llm_result["warning"],
            }
        )
    return results


def _insights_for_template(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        item["service_name"]: {
            "text": _service_summary(item),
            "summary": _service_summary(item),
            "message": item.get("recommendation", ""),
            "rows": item.get("rows", []),
            "cache_hit": item.get("cache_hit"),
        }
        for item in items
    }


def _service_summary(item: dict[str, Any]) -> str:
    recommendation = str(item.get("recommendation") or "").strip()
    if recommendation:
        return recommendation

    rows = item.get("rows") or []
    if not rows:
        return "Loginom не вернул данных для этого сервиса."
    return f"Получено строк из Loginom: {len(rows)}."


def _chart_data_from_insights(items: list[dict[str, Any]]) -> dict[str, Any]:
    chart_data: dict[str, Any] = {}
    for item in items:
        service_name = item["service_name"]
        rows = item.get("rows", [])
        if service_name == "purchase_rhythm":
            chart_data[service_name] = _purchase_rhythm_chart(rows)
        else:
            chart_data[service_name] = rows
    return chart_data


def _purchase_rhythm_chart(rows: list[dict[str, Any]]) -> dict[str, Any] | list[dict[str, Any]]:
    if not rows:
        return []

    row = rows[0]
    metrics = [
        ("Средний интервал", _first_existing_value(row, "avg_days_between_orders", "avg_days", "average")),
        ("Минимум", _first_existing_value(row, "min_days_between_orders", "min_days", "min")),
        ("Максимум", _first_existing_value(row, "max_days_between_orders", "max_days", "max")),
    ]
    labels = [label for label, value in metrics if value is not None]
    data = [value for _label, value in metrics if value is not None]
    if not data:
        return rows
    return {"labels": labels, "data": data}


def _first_existing_value(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def _combined_recommendation(items: list[dict[str, Any]]) -> str | None:
    parts = []
    for item in items:
        recommendation = str(item.get("recommendation") or "").strip()
        if recommendation:
            parts.append(f"{item['title']}: {recommendation}")
    return "\n\n".join(parts) if parts else None


def _cache_hit_for_items(items: list[dict[str, Any]]) -> bool | None:
    if not items:
        return None
    return all(bool(item.get("cache_hit")) for item in items)


def _request_user_id(required: bool) -> int | None:
    body = _json_body()
    raw_user_id = body.get("user_id") or request.form.get("user_id") or request.args.get("user_id")
    if raw_user_id in (None, ""):
        if required:
            raise rules.UserValidationError("Передайте user_id.")
        return None
    return rules.normalize_user_id(raw_user_id)


def _session_user_id() -> int:
    user_id = session.get("user_id")
    if not user_id:
        raise rules.UserValidationError("Сначала авторизуйтесь по user_id.")
    return rules.normalize_user_id(user_id)


def _json_body() -> dict[str, Any]:
    if not request.is_json:
        return {}
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _columns_for_rows(rows: list[dict[str, Any]]) -> list[str]:
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    return columns


def _status_for_error(error: Exception) -> int:
    if isinstance(error, rules.UserValidationError):
        return 400
    if isinstance(error, rules.ConfigurationError):
        return 503
    if isinstance(error, rules.ExternalServiceError):
        return 502
    return 500


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    debug = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes", "on"}
    app.run(host="0.0.0.0", port=port, debug=debug)



