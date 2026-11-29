import ast
import json
from calendar import monthrange
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ConfigurationError, get_databricks_settings
from app.databricks import DatabricksQueryError, fetch_all
from app.models import (
    CalendarDay,
    HealthResponse,
    Listing,
    ListingDetail,
    MarketSummary,
    MonthlyMetric,
)
from app.queries import (
    LISTING_CALENDAR,
    LISTING_DETAIL,
    LISTINGS,
    MARKET_SUMMARY,
    MONTHLY_METRICS,
    get_area_queries,
)

app = FastAPI(
    title="T. Nagar Airbnb Market",
    description="Market analytics for Airbnb listings in T. Nagar, Chennai.",
    version="1.0.0",
)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _run_query(statement: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    try:
        return fetch_all(statement, parameters)
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except DatabricksQueryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _validate_date_range(start_date: date, end_date: date) -> None:
    if end_date < start_date:
        raise HTTPException(status_code=422, detail="end_date must be on or after start_date.")


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return date(year, month, day)


def _extract_unit_price(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            try:
                value = ast.literal_eval(value)
            except (SyntaxError, ValueError):
                return None
    if isinstance(value, dict):
        unit = value.get("unit")
        if isinstance(unit, dict):
            amount = unit.get("amount")
            if isinstance(amount, (int, float)):
                return float(amount)
    return None


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health", response_model=HealthResponse)
def health() -> dict[str, str]:
    try:
        get_databricks_settings()
    except ConfigurationError as exc:
        return {"status": "not_configured", "detail": str(exc)}

    _run_query("SELECT 1 AS connected")
    return {"status": "connected", "detail": "Databricks SQL warehouse is reachable."}


@app.get("/api/listings", response_model=list[Listing])
def list_listings(
    premium_only: bool = False,
    superhost_only: bool = False,
    guest_favorite_only: bool = False,
    area: str = "t_nagar",
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, Any]]:
    try:
        listing_query = get_area_queries(area)["listings"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    rows = _run_query(
        listing_query,
        (
            today,
            _add_months(today, -3),
            _add_months(today, 3),
            premium_only,
            superhost_only or guest_favorite_only,
            superhost_only,
            guest_favorite_only,
            limit,
            offset,
        ),
    )
    for row in rows:
        row["room_id"] = str(row["room_id"])
        row["price"] = _extract_unit_price(row.get("price"))
        past_booked_days = row.pop("past_booked_or_blocked_days") or 0
        past_bookable_days = row.pop("past_bookable_days") or 0
        upcoming_booked_days = row.pop("upcoming_booked_or_blocked_days") or 0
        upcoming_bookable_days = row.pop("upcoming_bookable_days") or 0
        row["past_occupancy_rate"] = (
            past_booked_days / past_bookable_days if past_bookable_days else None
        )
        row["upcoming_occupancy_rate"] = (
            upcoming_booked_days / upcoming_bookable_days
            if upcoming_bookable_days
            else None
        )
    return rows


@app.get("/api/listings/{room_id}", response_model=ListingDetail)
def listing_detail(room_id: int, area: str = "t_nagar") -> dict[str, Any]:
    try:
        detail_query = get_area_queries(area)["detail"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = _run_query(detail_query, (room_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Listing not found.")
    detail = rows[0]
    detail["room_id"] = str(room_id)
    detail["price"] = _extract_unit_price(detail.get("price"))
    return detail


@app.get("/api/listings/{room_id}/calendar", response_model=list[CalendarDay])
def listing_calendar(
    room_id: int,
    start_date: date,
    end_date: date,
    area: str = "t_nagar",
) -> list[dict[str, Any]]:
    _validate_date_range(start_date, end_date)
    try:
        calendar_query = get_area_queries(area)["calendar"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = _run_query(
        calendar_query,
        (start_date, end_date, room_id, start_date, end_date, room_id),
    )
    for row in rows:
        row["room_id"] = str(row["room_id"])
    return rows


@app.get("/api/market/summary", response_model=MarketSummary)
def market_summary(
    start_date: date,
    end_date: date,
    premium_only: bool = False,
    superhost_only: bool = False,
    guest_favorite_only: bool = False,
    area: str = "t_nagar",
) -> dict[str, Any]:
    _validate_date_range(start_date, end_date)
    try:
        summary_query = get_area_queries(area)["summary"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = _run_query(
        summary_query,
        (
            start_date,
            end_date,
            premium_only,
            superhost_only or guest_favorite_only,
            superhost_only,
            guest_favorite_only,
        ),
    )
    result = rows[0] if rows else {}
    data_updated_at = result.get("data_updated_at")
    if isinstance(data_updated_at, datetime) and data_updated_at.tzinfo is None:
        data_updated_at = data_updated_at.replace(tzinfo=timezone.utc)
    tracked_days = result.get("tracked_days") or 0
    unavailable_days = result.get("unavailable_days") or 0
    booked_or_blocked_days = result.get("booked_or_blocked_days") or 0
    bookable_days = result.get("bookable_days") or 0
    return {
        **result,
        "data_updated_at": data_updated_at,
        "listing_count": result.get("listing_count") or 0,
        "tracked_days": tracked_days,
        "unavailable_days": unavailable_days,
        "booked_or_blocked_days": booked_or_blocked_days,
        "bookable_days": bookable_days,
        "min_stay_days": result.get("min_stay_days") or 0,
        "occupancy_rate": (
            booked_or_blocked_days / bookable_days if bookable_days else None
        ),
    }


@app.get("/api/market/monthly", response_model=list[MonthlyMetric])
def monthly_metrics(
    start_date: date,
    end_date: date,
    premium_only: bool = False,
    superhost_only: bool = False,
    guest_favorite_only: bool = False,
    area: str = "t_nagar",
) -> list[dict[str, Any]]:
    _validate_date_range(start_date, end_date)
    try:
        monthly_query = get_area_queries(area)["monthly"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = _run_query(
        monthly_query,
        (
            start_date,
            end_date,
            premium_only,
            superhost_only or guest_favorite_only,
            superhost_only,
            guest_favorite_only,
        ),
    )
    for row in rows:
        booked_or_blocked_days = row.get("booked_or_blocked_days") or 0
        bookable_days = row.get("bookable_days") or 0
        row["occupancy_rate"] = (
            booked_or_blocked_days / bookable_days if bookable_days else None
        )
    return rows

