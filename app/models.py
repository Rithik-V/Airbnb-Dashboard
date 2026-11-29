from datetime import date, datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    detail: str


class Listing(BaseModel):
    room_id: str
    name: str | None = None
    type: str | None = None
    category: str | None = None
    price: float | None = None
    rating: str | None = None
    images: str | None = None
    badges: str | None = None
    airbnb_url: str | None = None
    bedroom_info: str | None = None
    bedroom_count: int | None = None
    past_adr: float | None = None
    past_occupancy_rate: float | None = None
    upcoming_adr: float | None = None
    upcoming_occupancy_rate: float | None = None


class ListingDetail(Listing):
    pass


class CalendarDay(BaseModel):
    room_id: str
    listing_name: str | None = None
    check_in_date: date
    check_out_date: date | None = None
    price_per_night: float | None = None
    currency: str | None = None
    is_available: bool | None = None
    min_nights: int | None = None
    unavailable_reason: str | None = None
    scraped_at: datetime | None = None
    last_displayed_price: float | None = None
    last_price_scraped_at: datetime | None = None


class MarketSummary(BaseModel):
    data_updated_at: datetime | None = None
    listing_count: int = 0
    tracked_days: int = 0
    adr: float | None = None
    unavailable_days: int = 0
    booked_or_blocked_days: int = 0
    bookable_days: int = 0
    min_stay_days: int = 0
    occupancy_rate: float | None = None


class MonthlyMetric(BaseModel):
    month: date | datetime
    adr: float | None = None
    tracked_days: int = 0
    unavailable_days: int = 0
    booked_or_blocked_days: int = 0
    bookable_days: int = 0
    occupancy_rate: float | None = None
