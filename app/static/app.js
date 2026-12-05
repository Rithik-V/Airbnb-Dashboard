const startInput = document.querySelector("#start-date");
const endInput = document.querySelector("#end-date");
const superhostInput = document.querySelector("#superhost-only");
const guestFavoriteInput = document.querySelector("#guest-favorite-only");
const refreshButton = document.querySelector("#refresh-button");
const refreshButtonLabel = refreshButton.innerHTML;
const lastUpdatedLabel = document.querySelector("#last-updated");
const errorBanner = document.querySelector("#error-banner");
const listingDialog = document.querySelector("#listing-dialog");
const calendarGrid = document.querySelector("#calendar-grid");
let activeListing = null;
let displayedMonth = new Date();
let currentListingsByArea = { t_nagar: [], velachery: [] };
let activeArea = "t_nagar";
let refreshSequence = 0;
let calendarSequence = 0;
let monthlyOccupancyMonthKeys = [];
let pastOccupancyMonthKeys = [];
let upcomingOccupancyMonthKeys = [];

const dateString = (date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const formatCurrency = (amount) =>
  amount == null
    ? "—"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0,
      }).format(amount);

const formatInteger = (amount) =>
  amount == null ? "—" : new Intl.NumberFormat("en-IN").format(amount);

const parseJson = (value) => {
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
};

async function requestJson(path) {
  const response = await fetch(path);
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || `Request failed (${response.status})`);
  }
  return payload;
}

function queryString() {
  const params = new URLSearchParams({
    start_date: startInput.value,
    end_date: endInput.value,
    superhost_only: String(superhostInput.checked),
    guest_favorite_only: String(guestFavoriteInput.checked),
    area: activeArea,
  });
  return params.toString();
}

function formatMonthKey(monthKey) {
  const [year, month] = monthKey.split("-").map(Number);
  return new Intl.DateTimeFormat("en-IN", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, 15)));
}

function renderMonthlyOccupancyCell(monthKeys, monthlyOccupancy) {
  if (!monthKeys.length) return "—";
  return `<div class="monthly-occupancy-list">${monthKeys.map((monthKey) => `
    <span class="monthly-occupancy-row">
      <span class="monthly-occupancy-month">${escapeHtml(formatMonthKey(monthKey))}</span>
      <span class="monthly-occupancy-value">${formatPercent(monthlyOccupancy[monthKey])}</span>
    </span>`).join("")}
  </div>`;
}

function renderListings(listings, options = {}) {
  const area = options.area || "t_nagar";
  const body = document.querySelector(options.bodyId || "#listings-body");
  const countLabel = document.querySelector(options.countId || "#listing-count-label");
  body.setAttribute("aria-busy", "false");
  currentListingsByArea[area] = listings;
  countLabel.textContent =
    `${listings.length} ${listings.length === 1 ? "stay" : "stays"} shown`;

  if (!listings.length) {
    body.innerHTML = '<tr><td class="loading-cell" colspan="9">No listings found for this selection.</td></tr>';
    return;
  }

  const responseMonthKeys = Object.keys(listings[0].monthly_occupancy || {});
  if (responseMonthKeys.length) {
    monthlyOccupancyMonthKeys = responseMonthKeys;
    pastOccupancyMonthKeys = monthlyOccupancyMonthKeys.slice(0, 3);
    upcomingOccupancyMonthKeys = monthlyOccupancyMonthKeys.slice(3);
  }

  body.innerHTML = listings.map((listing, index) => {
    const rating = parseJson(listing.rating);
    const ratingValue = rating && typeof rating === "object"
      ? rating.rating ?? rating.value ?? rating.score
      : rating;
    const badges = parseJson(listing.badges);
    const badgeLabels = Array.isArray(badges)
      ? badges.map((badge) => {
          if (badge === "SUPERHOST") return "Superhost";
          if (String(badge).includes("GUEST_FAVORITE")) return "Guest favourite";
          return "";
        }).filter(Boolean)
      : [];
    const bedroomCount = listing.bedroom_count ?? "—";
    const propertyName = listing.name || `Listing ${listing.room_id}`;
    const propertyType = listing.type || listing.category || "Stay";
    const rawRoomId = String(listing.room_id);
    const roomId = escapeHtml(rawRoomId);
    const link = listing.airbnb_url || (/^\d+$/.test(rawRoomId)
      ? `https://www.airbnb.com/rooms/${encodeURIComponent(rawRoomId)}`
      : null);
    const monthlyOccupancy = listing.monthly_occupancy || {};
    const pastOccupancy = renderMonthlyOccupancyCell(pastOccupancyMonthKeys, monthlyOccupancy);
    const upcomingOccupancy = renderMonthlyOccupancyCell(upcomingOccupancyMonthKeys, monthlyOccupancy);

    return `<tr>
      <td><div class="property-cell">
        <span class="property-thumb" aria-hidden="true">${index + 1}</span>
        <span>
          <button class="listing-open" type="button" data-area="${area}" data-room-id="${roomId}">${escapeHtml(propertyName)}</button>
          <span class="property-subtitle">${escapeHtml(badgeLabels.join(" · ") || `Room ${roomId}`)}</span>
        </span>
      </div></td>
      <td><span class="type-pill">${escapeHtml(propertyType)}</span></td>
      <td>${escapeHtml(String(bedroomCount))}</td>
      <td class="rate-cell">${formatCurrency(listing.past_adr)}</td>
      <td class="rate-cell">${formatCurrency(listing.upcoming_adr)}</td>
      <td class="monthly-occupancy-cell">${pastOccupancy}</td>
      <td class="monthly-occupancy-cell">${upcomingOccupancy}</td>
      <td>${ratingValue == null ? "—" : `<span class="rating-star">★</span> ${escapeHtml(String(ratingValue))}`}</td>
      <td><div class="listing-actions">
        <button class="calendar-view-button" type="button" data-area="${area}" data-room-id="${roomId}" aria-label="View calendar for ${escapeHtml(propertyName)}">VIEW</button>
        ${link ? `<a class="view-link" href="${escapeAttribute(link)}" target="_blank" rel="noopener noreferrer">AIRBNB ↗</a>` : ""}
      </div></td>
    </tr>`;
  }).join("");
}

function formatPercent(value) {
  return value == null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function showListingsLoading(area) {
  const areaName = area === "velachery" ? "Velachery" : "T. Nagar";
  const body = document.querySelector("#listings-body");
  body.setAttribute("aria-busy", "true");
  body.innerHTML = `<tr><td class="loading-cell" colspan="9"><span class="loading-state"><span class="loading-spinner" aria-hidden="true"></span> Loading ${areaName} listings…</span></td></tr>`;
  document.querySelector("#listing-count-label").textContent = `Loading ${areaName} listings…`;
}

function dateOnly(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function currentDateInChennai() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: "Asia/Kolkata",
  }).formatToParts(new Date());
  const part = (type) => parts.find((item) => item.type === type).value;
  return `${part("year")}-${part("month")}-${part("day")}`;
}

function monthLabel(date) {
  return new Intl.DateTimeFormat("en-IN", { month: "long", year: "numeric" }).format(date);
}

function calendarStatus(day) {
  if (!day) return "untracked";
  if (day.is_available === true) return "available";
  if (day.is_available === false && day.unavailable_reason === "min_stay") return "min-stay";
  if (day.is_available === false) return "unavailable";
  return "untracked";
}

function renderCalendar(days) {
  const year = displayedMonth.getFullYear();
  const month = displayedMonth.getMonth();
  const firstDay = new Date(year, month, 1);
  const offset = (firstDay.getDay() + 6) % 7;
  const dayCount = new Date(year, month + 1, 0).getDate();
  const byDate = new Map(days.map((day) => [String(day.check_in_date).slice(0, 10), day]));
  const weekdayNames = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];
  const cells = weekdayNames.map((name) => `<div class="weekday">${name}</div>`);
  const today = currentDateInChennai();

  for (let empty = 0; empty < offset; empty += 1) {
    cells.push('<div class="calendar-day calendar-empty" aria-hidden="true"></div>');
  }

  for (let dayNumber = 1; dayNumber <= dayCount; dayNumber += 1) {
    const dayDate = new Date(year, month, dayNumber);
    const key = dateOnly(dayDate);
    const record = byDate.get(key);
    const status = calendarStatus(record);
    const isPastUnbooked = status === "available" && key < today;
    const displayStatus = isPastUnbooked ? "past-available" : status;
    const price = status === "unavailable"
      ? record?.last_displayed_price
      : record?.price_per_night ?? record?.last_displayed_price;
    const priceText = price == null ? "—" : formatCurrency(price);
    const stateLabel = isPastUnbooked
      ? "Past · not marked booked"
      : status === "available"
        ? "Available"
        : status === "min-stay"
          ? "Unavailable · minimum stay"
          : status === "unavailable"
            ? "Unavailable · booked or blocked"
            : "No data";
    const priceRecordedAt = record?.last_price_scraped_at
      ? `; rate recorded at ${new Date(record.last_price_scraped_at).toLocaleString("en-IN")}`
      : "";
    const title = record
      ? `${key}: ${stateLabel}; latest available rate ${priceText}${priceRecordedAt}`
      : `${key}: no data recorded`;
    cells.push(`<div class="calendar-day ${displayStatus}" title="${escapeHtml(title)}">
      <span class="calendar-date">${dayNumber}</span>
      <span class="calendar-price">${priceText}</span>
      <span class="calendar-state">${stateLabel}</span>
    </div>`);
  }
  calendarGrid.innerHTML = cells.join("");
  document.querySelector("#calendar-month").textContent = monthLabel(displayedMonth);
}

async function loadCalendarMonth() {
  if (!activeListing) return;
  const sequence = ++calendarSequence;
  calendarGrid.innerHTML = '<p class="calendar-loading">Loading daily availability…</p>';
  const start = new Date(displayedMonth.getFullYear(), displayedMonth.getMonth(), 1);
  const end = new Date(displayedMonth.getFullYear(), displayedMonth.getMonth() + 1, 0);
  const params = new URLSearchParams({
    start_date: dateOnly(start),
    end_date: dateOnly(end),
    area: activeArea,
  });
  try {
    const days = await requestJson(
      `/api/listings/${encodeURIComponent(activeListing.room_id)}/calendar?${params}`,
    );
    if (sequence !== calendarSequence) return;
    renderCalendar(days);
  } catch (error) {
    if (sequence !== calendarSequence) return;
    calendarGrid.innerHTML = `<p class="calendar-loading">${escapeHtml(error.message)}</p>`;
  }
}

async function openListingCalendar(listing, area) {
  activeListing = listing;
  activeArea = area;
  displayedMonth = new Date(
    Number(startInput.value.slice(0, 4)),
    Number(startInput.value.slice(5, 7)) - 1,
    1,
  );
  document.querySelector("#dialog-title").textContent = listing.name || `Listing ${listing.room_id}`;
  document.querySelector("#dialog-subtitle").textContent = [
    listing.type || listing.category || "Stay",
    listing.bedroom_count == null ? null : `${listing.bedroom_count} bedrooms`,
  ].filter(Boolean).join(" · ");
  if (!listingDialog.open) listingDialog.showModal();
  await loadCalendarMonth();
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function escapeAttribute(value) {
  const safe = String(value).trim();
  return /^https?:\/\//i.test(safe) ? escapeHtml(safe) : "#";
}

function renderSummary(summary) {
  document.querySelector("#metric-adr").textContent = formatCurrency(summary.adr);
  document.querySelector("#metric-occupancy").textContent =
    summary.occupancy_rate == null ? "—" : `${(summary.occupancy_rate * 100).toFixed(1)}%`;
  document.querySelector("#metric-listings").textContent = formatInteger(summary.listing_count);
  document.querySelector("#metric-days").textContent = formatInteger(summary.tracked_days);
  document.querySelector("#metric-occupancy-note").textContent =
    `${formatInteger(summary.booked_or_blocked_days)} booked / blocked · ${formatInteger(summary.bookable_days)} bookable`;
}

function markDashboardUpdated(updatedAtValue) {
  if (!updatedAtValue) {
    lastUpdatedLabel.removeAttribute("datetime");
    lastUpdatedLabel.textContent = "Data as of: unavailable";
    return;
  }
  const updatedAt = new Date(updatedAtValue);
  lastUpdatedLabel.dateTime = updatedAt.toISOString();
  const formattedTime = new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(updatedAt);
  lastUpdatedLabel.textContent = `Data as of: ${formattedTime} IST`;
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.hidden = false;
}

async function refreshDashboard() {
  const sequence = ++refreshSequence;
  const requestedArea = activeArea;
  const requestedParams = new URLSearchParams({
    start_date: startInput.value,
    end_date: endInput.value,
    superhost_only: String(superhostInput.checked),
    guest_favorite_only: String(guestFavoriteInput.checked),
    area: requestedArea,
  });
  errorBanner.hidden = true;
  refreshButton.disabled = true;
  refreshButton.setAttribute("aria-busy", "true");
  refreshButton.innerHTML =
    '<span class="loading-spinner" aria-hidden="true"></span> Loading data…';
  showListingsLoading(requestedArea);
  try {
    const [summary, listings] = await Promise.all([
      requestJson(`/api/market/summary?${requestedParams}`),
      requestJson(
        `/api/listings?area=${requestedArea}&superhost_only=${superhostInput.checked}` +
        `&guest_favorite_only=${guestFavoriteInput.checked}&limit=100`,
      ),
    ]);
    if (sequence !== refreshSequence || requestedArea !== activeArea) return;
    renderSummary(summary);
    renderListings(listings, { area: requestedArea });
    markDashboardUpdated(summary.data_updated_at);
  } catch (error) {
    if (sequence !== refreshSequence) return;
    showError(error.message);
    document.querySelector("#listings-body").setAttribute("aria-busy", "false");
    document.querySelector("#listing-count-label").textContent = "Listings unavailable";
    document.querySelector("#listings-body").innerHTML =
      `<tr><td class="loading-cell" colspan="9">${escapeHtml(error.message)}</td></tr>`;
  } finally {
    if (sequence === refreshSequence) {
      refreshButton.disabled = false;
      refreshButton.removeAttribute("aria-busy");
      refreshButton.innerHTML = refreshButtonLabel;
    }
  }
}

async function checkConnection() {
  const label = document.querySelector("#connection-label");
  const dot = document.querySelector(".live-dot");
  try {
    const health = await requestJson("/api/health");
    label.textContent = health.status === "connected" ? "Live data connected" : health.detail;
    dot.style.background = health.status === "connected" ? "#6d9662" : "#d7a348";
  } catch (error) {
    label.textContent = "Databricks unavailable";
    dot.style.background = "#c46d56";
    showError(error.message);
  }
}

const today = new Date();
const monthStart = new Date(today.getFullYear(), today.getMonth(), 1);
const monthEnd = new Date(today.getFullYear(), today.getMonth() + 1, 0);
startInput.value = dateString(monthStart);
endInput.value = dateString(monthEnd);
document.querySelector("#snapshot-date").textContent = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  year: "numeric",
}).format(today);

refreshButton.addEventListener("click", refreshDashboard);
superhostInput.addEventListener("change", refreshDashboard);
guestFavoriteInput.addEventListener("change", refreshDashboard);
document.querySelectorAll(".area-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    activeArea = tab.dataset.area;
    document.querySelectorAll(".area-tab").forEach((item) => {
      const selected = item === tab;
      item.classList.toggle("active", selected);
      item.setAttribute("aria-selected", String(selected));
    });

    const isVelachery = activeArea === "velachery";
    document.querySelector("#area-title").innerHTML = isVelachery
      ? "A closer look at<br /><span>Velachery stays.</span>"
      : "A closer look at<br /><span>T. Nagar stays.</span>";
    document.querySelector("#area-description").textContent =
      "Daily pricing and availability across the neighbourhood's Airbnb market.";
    document.querySelector("#area-stamp").setAttribute(
      "aria-label",
      isVelachery ? "Velachery, Chennai" : "T. Nagar, Chennai",
    );
    document.querySelector("#table-title").innerHTML = isVelachery
      ? 'Stays in Velachery<span class="heading-period">.</span>'
      : 'Stays in T. Nagar<span class="heading-period">.</span>';
    refreshDashboard();
  });
});
function handleListingClick(event) {
  const button = event.target.closest("button[data-room-id]");
  if (!button) return;
  const area = button.dataset.area || "t_nagar";
  const listing = currentListingsByArea[area].find(
    (item) => String(item.room_id) === button.dataset.roomId,
  );
  if (listing) openListingCalendar(listing, area);
}
document.querySelector("#listings-body").addEventListener("click", handleListingClick);
document.querySelector("#dialog-close").addEventListener("click", () => listingDialog.close());
document.querySelector("#calendar-previous").addEventListener("click", () => {
  displayedMonth = new Date(displayedMonth.getFullYear(), displayedMonth.getMonth() - 1, 1);
  loadCalendarMonth();
});
document.querySelector("#calendar-next").addEventListener("click", () => {
  displayedMonth = new Date(displayedMonth.getFullYear(), displayedMonth.getMonth() + 1, 1);
  loadCalendarMonth();
});
listingDialog.addEventListener("click", (event) => {
  if (event.target === listingDialog) listingDialog.close();
});

checkConnection();
refreshDashboard();

