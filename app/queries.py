LATEST_DAILY_PRICES = """
    SELECT
        room_id,
        listing_name,
        check_in_date,
        check_out_date,
        price_per_night,
        currency,
        is_available,
        min_nights,
        unavailable_reason,
        scraped_at
    FROM (
        SELECT
            room_id,
            listing_name,
            check_in_date,
            check_out_date,
            price_per_night,
            currency,
            is_available,
            min_nights,
            unavailable_reason,
            scraped_at,
            ROW_NUMBER() OVER (
                PARTITION BY room_id, check_in_date
                ORDER BY scraped_at DESC
            ) AS row_num
        FROM workspace.default.tnagar_airbnb_daily_prices
        WHERE check_in_date BETWEEN ? AND ?
    )
    WHERE row_num = 1
"""

PAST_OCCUPANCY_MONTHS = 3
UPCOMING_OCCUPANCY_MONTHS = 3
MONTHLY_OCCUPANCY_MONTHS = PAST_OCCUPANCY_MONTHS + UPCOMING_OCCUPANCY_MONTHS

_MONTH_STARTS_SQL = ",\n            ".join(
    f"? AS month_{month}" for month in range(MONTHLY_OCCUPANCY_MONTHS)
)
_MONTHLY_METRICS_SQL = ",\n            ".join(
    metric
    for month in range(MONTHLY_OCCUPANCY_MONTHS)
    for metric in (
        f"""SUM(
                CASE
                    WHEN check_in_date >= month_starts.month_{month}
                     AND check_in_date < ADD_MONTHS(month_starts.month_{month}, 1)
                    THEN 1 ELSE 0
                END
            ) AS occupancy_month_{month}_tracked_days""",
        f"""SUM(
                CASE
                    WHEN check_in_date >= month_starts.month_{month}
                     AND check_in_date < ADD_MONTHS(month_starts.month_{month}, 1)
                     AND is_available = FALSE
                     AND unavailable_reason = 'booked_or_blocked'
                    THEN 1 ELSE 0
                END
            ) AS occupancy_month_{month}_booked_days""",
        f"""SUM(
                CASE
                    WHEN check_in_date >= month_starts.month_{month}
                     AND check_in_date < ADD_MONTHS(month_starts.month_{month}, 1)
                     AND (
                         is_available = TRUE
                         OR (
                             is_available = FALSE
                             AND unavailable_reason = 'booked_or_blocked'
                         )
                     )
                    THEN 1 ELSE 0
                END
            ) AS occupancy_month_{month}_bookable_days""",
    )
)
_MONTH_GROUP_BY_SQL = ", ".join(
    f"month_starts.month_{month}" for month in range(MONTHLY_OCCUPANCY_MONTHS)
)

LISTINGS = f"""
    WITH month_starts AS (
        SELECT
            {_MONTH_STARTS_SQL}
    ),
    latest_daily AS (
        SELECT
            room_id,
            check_in_date,
            price_per_night,
            is_available,
            unavailable_reason,
            check_in_date >= ? AND check_in_date < ? AS is_past_window,
            check_in_date >= ? AND check_in_date < ? AS is_upcoming_window
        FROM (
            SELECT
                room_id,
                check_in_date,
                price_per_night,
                is_available,
                unavailable_reason,
                ROW_NUMBER() OVER (
                    PARTITION BY room_id, check_in_date
                    ORDER BY scraped_at DESC
                ) AS row_num
            FROM workspace.default.tnagar_airbnb_daily_prices
                WHERE check_in_date >= ? AND check_in_date < ?
        )
        WHERE row_num = 1
    ),
    listing_metrics AS (
        SELECT
            room_id,
            AVG(CASE WHEN is_past_window THEN price_per_night END) AS past_adr,
            AVG(CASE WHEN is_upcoming_window THEN price_per_night END) AS upcoming_adr,
            {_MONTHLY_METRICS_SQL}
        FROM latest_daily
        CROSS JOIN month_starts
        GROUP BY room_id, {_MONTH_GROUP_BY_SQL}
    )
    SELECT
        l.room_id,
        l.name,
        l.type,
        l.category,
        l.price,
        l.rating,
        l.images,
        l.badges,
        l.airbnb_url,
        l.bedroom_info,
        l.bedroom_count,
        m.past_adr,
        m.upcoming_adr,
        {", ".join(
            f"m.occupancy_month_{month}_{metric}"
            for month in range(MONTHLY_OCCUPANCY_MONTHS)
            for metric in ("tracked_days", "booked_days", "bookable_days")
        )}
    FROM workspace.default.tnagar_airbnb_listings l
    LEFT JOIN listing_metrics m ON m.room_id = l.room_id
    WHERE (? = FALSE OR (l.badges IS NOT NULL AND l.badges <> '[]'))
      AND (
          ? = FALSE
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%SUPERHOST%')
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%GUEST_FAVORITE%')
      )
    ORDER BY l.name
    LIMIT ? OFFSET ?
"""

LISTING_DETAIL = """
    SELECT
        COALESCE(l.name, MAX(p.listing_name)) AS name,
        l.type,
        l.category,
        l.price,
        l.rating,
        l.images,
        l.badges,
        l.airbnb_url,
        l.bedroom_info,
        l.bedroom_count
    FROM workspace.default.tnagar_airbnb_daily_prices p
    LEFT JOIN workspace.default.tnagar_airbnb_listings l
        ON l.room_id = p.room_id
    WHERE p.room_id = ?
    GROUP BY
        l.name,
        l.type,
        l.category,
        l.price,
        l.rating,
        l.images,
        l.badges,
        l.airbnb_url,
        l.bedroom_info,
        l.bedroom_count
    LIMIT 1
"""

LISTING_CALENDAR = f"""
    WITH latest AS ({LATEST_DAILY_PRICES}),
    last_price AS (
        SELECT
            room_id,
            check_in_date,
            price_per_night AS last_displayed_price,
            scraped_at AS last_price_scraped_at
        FROM workspace.default.tnagar_airbnb_daily_prices
        WHERE room_id = ?
          AND check_in_date BETWEEN ? AND ?
          AND is_available = TRUE
          AND price_per_night IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY room_id, check_in_date
            ORDER BY scraped_at DESC
        ) = 1
    )
    SELECT
        p.room_id,
        COALESCE(l.name, p.listing_name) AS listing_name,
        p.check_in_date,
        p.check_out_date,
        p.price_per_night,
        p.currency,
        p.is_available,
        p.min_nights,
        p.unavailable_reason,
        p.scraped_at,
        lp.last_displayed_price,
        lp.last_price_scraped_at
    FROM latest p
    LEFT JOIN workspace.default.tnagar_airbnb_listings l
        ON l.room_id = p.room_id
    LEFT JOIN last_price lp
        ON lp.room_id = p.room_id AND lp.check_in_date = p.check_in_date
    WHERE p.room_id = ?
    ORDER BY p.check_in_date
"""

MARKET_SUMMARY = f"""
    WITH latest AS ({LATEST_DAILY_PRICES})
    SELECT
        (SELECT MAX(scraped_at)
         FROM workspace.default.tnagar_airbnb_daily_prices) AS data_updated_at,
        COUNT(DISTINCT p.room_id) AS listing_count,
        COUNT(*) AS tracked_days,
        AVG(p.price_per_night) AS adr,
        SUM(CASE WHEN p.is_available = FALSE THEN 1 ELSE 0 END) AS unavailable_days,
        SUM(
            CASE
                WHEN p.is_available = FALSE
                 AND p.unavailable_reason = 'booked_or_blocked'
                THEN 1 ELSE 0
            END
        ) AS booked_or_blocked_days,
        SUM(
            CASE
                WHEN p.is_available = TRUE
                  OR (
                      p.is_available = FALSE
                      AND p.unavailable_reason = 'booked_or_blocked'
                  )
                THEN 1 ELSE 0
            END
        ) AS bookable_days,
        SUM(CASE WHEN p.unavailable_reason = 'min_stay' THEN 1 ELSE 0 END) AS min_stay_days
    FROM latest p
    LEFT JOIN workspace.default.tnagar_airbnb_listings l
        ON l.room_id = p.room_id
    WHERE (? = FALSE OR (l.badges IS NOT NULL AND l.badges <> '[]'))
      AND (
          ? = FALSE
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%SUPERHOST%')
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%GUEST_FAVORITE%')
      )
"""

MONTHLY_METRICS = f"""
    WITH latest AS ({LATEST_DAILY_PRICES})
    SELECT
        DATE_TRUNC('MONTH', p.check_in_date) AS month,
        AVG(p.price_per_night) AS adr,
        COUNT(*) AS tracked_days,
        SUM(CASE WHEN p.is_available = FALSE THEN 1 ELSE 0 END) AS unavailable_days,
        SUM(
            CASE
                WHEN p.is_available = FALSE
                 AND p.unavailable_reason = 'booked_or_blocked'
                THEN 1 ELSE 0
            END
        ) AS booked_or_blocked_days,
        SUM(
            CASE
                WHEN p.is_available = TRUE
                  OR (
                      p.is_available = FALSE
                      AND p.unavailable_reason = 'booked_or_blocked'
                  )
                THEN 1 ELSE 0
            END
        ) AS bookable_days
    FROM latest p
    LEFT JOIN workspace.default.tnagar_airbnb_listings l
        ON l.room_id = p.room_id
    WHERE (? = FALSE OR (l.badges IS NOT NULL AND l.badges <> '[]'))
      AND (
          ? = FALSE
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%SUPERHOST%')
          OR (? = TRUE AND COALESCE(l.badges, '') LIKE '%GUEST_FAVORITE%')
      )
    GROUP BY DATE_TRUNC('MONTH', p.check_in_date)
    ORDER BY month
"""

AREA_TABLES = {
    "t_nagar": {
        "listings": "workspace.default.tnagar_airbnb_listings",
        "daily_prices": "workspace.default.tnagar_airbnb_daily_prices",
    },
    "velachery": {
        "listings": "workspace.default.velachery_airbnb_listings",
        "daily_prices": "workspace.default.velachery_airbnb_daily_prices",
    },
}


def get_area_queries(area: str) -> dict[str, str]:
    if area not in AREA_TABLES:
        raise ValueError("Unknown area.")

    if area == "t_nagar":
        return {
            "listings": LISTINGS,
            "detail": LISTING_DETAIL,
            "calendar": LISTING_CALENDAR,
            "summary": MARKET_SUMMARY,
            "monthly": MONTHLY_METRICS,
        }

    tables = AREA_TABLES[area]
    replacements = {
        "workspace.default.tnagar_airbnb_listings": tables["listings"],
        "workspace.default.tnagar_airbnb_daily_prices": tables["daily_prices"],
    }

    def replace_tables(statement: str) -> str:
        for old, new in replacements.items():
            statement = statement.replace(old, new)
        return statement

    return {
        "listings": replace_tables(LISTINGS),
        "detail": replace_tables(LISTING_DETAIL),
        "calendar": replace_tables(LISTING_CALENDAR),
        "summary": replace_tables(MARKET_SUMMARY),
        "monthly": replace_tables(MONTHLY_METRICS),
    }

