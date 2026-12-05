# T. Nagar Airbnb Market Pipeline

## Project overview

The source notebook scrapes approximately 99 Airbnb listings within the T. Nagar,
Chennai bounding box (northeast 13.0550, 80.2500; southwest 13.0280, 80.2250),
uses INR, and writes two Unity Catalog tables. The current listings snapshot has
`run_dt` 2026-11-23. The daily-price table covers 2026-08-01 through 2026-11-30
and includes a newer scrape window from 2026-11-25 through 2027-02-24.

## Databricks tables

### `workspace.default.tnagar_airbnb_listings`

Listing dimension, approximately one row per room:

- `room_id` (BIGINT), `name`, `type`, `category`, `price`
- `rating` (JSON string), `coordinates`, `images`, `badges` (JSON array string)
- `full_data`, `airbnb_url`, `bedroom_info`, `bedroom_count` (INT), `run_dt`

### `workspace.default.tnagar_airbnb_daily_prices`

Append-only listing-day change log, partitioned by `year_month`:

- `room_id`, `listing_name`, `check_in_date`, `check_out_date`
- `price_per_night` (DOUBLE), `currency` (`INR`), `is_available` (BOOL)
- `min_nights` (INT), `unavailable_reason`, `scraped_at` (TIMESTAMP)
- `run_dt`, `year_month`

## Query rules

- The fact table is a change log. Select the most recent row for each
  `(room_id, check_in_date)` using `ROW_NUMBER()` ordered by `scraped_at DESC`
  before calculating market metrics or displaying calendars.
- Booked dates may have null `listing_name` and `price_per_night`. Never filter
  those rows out based on `listing_name`; recover the property name with the
  dimension table where available.
- ADR is `AVG(price_per_night)`; SQL naturally excludes null prices.
- The dashboard is fixed to the full current calendar month. Its occupancy proxy
  is `booked_or_blocked` listing-days divided by bookable listing-days, where
  bookable days are available days plus `booked_or_blocked` days. `min_stay` and
  unknown-status days are excluded from the denominator. The source combines
  real bookings and blocks, so this is not confirmed booking occupancy.
- Badge values include `SUPERHOST`, `GUEST_FAVORITE`, and
  `TOP_X_GUEST_FAVORITE`. In the current snapshot there are 6 Superhosts and 10
  Guest favourites (including Top 1% guest favourites); 16 listings have any
  non-empty badge.
- For each calendar date, the latest row determines availability. Show its price
  for available and minimum-stay dates; for booked/blocked dates, show the most
  recent non-null price recorded while that room and date was available. Past
  dates that remain marked available are highlighted yellow rather than green.
- The listings dimension is overwritten on notebook runs and can be missing
  rooms that still exist in the fact table. Fact-to-dimension joins must be
  `LEFT JOIN`s.

## FastAPI application

Run locally with:

```bash
python3 --version  # Python 3.10+
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Configure `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH`, and `DATABRICKS_TOKEN` in
the process environment. The connector uses the operating-system certificate
store through `truststore`, so certificates trusted by macOS or Windows should
work without disabling TLS verification. If the network uses a CA that is not
registered in the operating-system store, set `DATABRICKS_CA_BUNDLE` to that
CA's PEM bundle. TLS verification remains enabled. Alternatively, the app
reads the existing local `Connection details.txt` format (a `hostname:` line,
then HTTP path, then PAT).
That file is excluded from version control. Do not put credentials in source
files or commit them.

## API endpoints

- `GET /api/health` — verifies Databricks settings and executes `SELECT 1`.
- `GET /api/listings?superhost_only=false&guest_favorite_only=false&limit=100&offset=0`
  — pages through the listing dimension; selecting both badge filters returns
  listings with either badge. Each listing includes average daily rates over
  the rolling three months before today and the rolling three months starting
  today, plus individual occupancy proxies for the previous three complete
  calendar months and the current calendar month and next two months. Metrics
  use the latest daily record per
  `(room_id, check_in_date)`; monthly occupancy is booked-or-blocked
  listing-days divided by bookable listing-days. Dates marked `min_stay` are
  unavailable but are excluded from both the booked-or-blocked numerator and
  bookable denominator; they are not treated as bookings.
- Room IDs are returned as decimal strings to preserve BIGINT precision in browsers.
- Listing API responses normalize stored rating objects to a numeric rating;
  unrated listings are returned as null.
- `GET /api/listings?premium_only=true` remains available for all listings with
  any badge.
- `GET /api/listings/{room_id}` — listing detail. It uses a left join from the
  daily-price table so a room missing from the current dimension can still be
  identified from the fact table.
- `GET /api/listings/{room_id}/calendar?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`
  — latest daily availability and prices for a listing and date window,
  including the last non-null nightly price recorded while each date was
  available for dates that are now booked or blocked.
- `GET /api/market/summary?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&superhost_only=false&guest_favorite_only=false`
  — ADR, `booked_or_blocked_days`, `bookable_days`, the occupancy proxy,
  unavailable/min-stay days, tracked listing count, and tracked days.
- `GET /api/market/monthly?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&superhost_only=false&guest_favorite_only=false`
  — monthly ADR and availability metrics.
- `GET /docs` — interactive OpenAPI documentation.

The dashboard is served at `/` and calls these API endpoints. Every listing row
has a `VIEW` action that opens its daily calendar; an external `AIRBNB` link uses
the stored listing URL or is built from the numeric Airbnb listing ID when the
stored URL is missing. The dashboard uses
the full current calendar month for market metrics and opens listing calendars
on that month; its displayed month dates are not editable. The listing table
shows past and upcoming rolling three-month average rates, alongside stacked
monthly occupancy for the previous three full calendar months and the current
month plus the next two months, instead of grouped occupancy averages. While
data is loading, the table
shows an area-specific loading indicator. The displayed latest DB scrape time
comes from `MAX(scraped_at)` in the area's daily-price table and is formatted in
India Standard Time.
