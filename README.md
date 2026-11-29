# Airbnb-Dashboard

A dashboard for tracking Airbnb listings and understanding local market dynamics.

## Recent updates

- Added separate T. Nagar and Velachery area tabs.
- Replaced the starting price column with per-listing average nightly rates and
  occupancy proxies for the rolling past and coming three-month windows.
- Occupancy is booked-or-blocked days divided by available plus
  booked-or-blocked days. Minimum-stay dates are unavailable, but are not
  counted as booked or included in occupancy; the source cannot distinguish
  bookings from host blocks.
- Numbered listings in each table and clarified loading and occupancy labels.
- Shows the latest `scraped_at` timestamp stored in Databricks, converted from
  UTC to India Standard Time.
