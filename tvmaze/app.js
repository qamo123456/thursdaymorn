const searchForm = document.querySelector("#search-form");
const searchInput = document.querySelector("#show-query");
const searchButton = document.querySelector("#search-button");
const statusMessage = document.querySelector("#status");
const resultsContainer = document.querySelector("#results");
const showDetails = document.querySelector("#show-details");

let activeRequest;

searchForm.addEventListener("submit", searchShows);

async function searchShows(event) {
  event.preventDefault();
  const query = searchInput.value.trim();
  if (!query) {
    setStatus("Enter a show name to search.");
    searchInput.focus();
    return;
  }

  activeRequest?.abort();
  const request = new AbortController();
  activeRequest = request;
  searchButton.disabled = true;
  resultsContainer.replaceChildren();
  showDetails.replaceChildren();
  showDetails.hidden = true;
  setStatus(`Searching TVmaze for "${query}"...`);

  try {
    const url = new URL("https://api.tvmaze.com/search/shows");
    url.searchParams.set("q", query);
    const response = await fetch(url, { signal: request.signal });
    if (!response.ok) {
      throw new Error(
        response.status === 429
          ? "TVmaze is receiving too many requests. Wait a moment and try again."
          : `TVmaze search failed (HTTP ${response.status}).`
      );
    }

    const matches = await response.json();
    if (!Array.isArray(matches)) {
      throw new Error("TVmaze returned an unexpected response.");
    }

    const shows = matches.map((match) => match?.show).filter(Boolean);
    if (!shows.length) {
      setStatus("No shows found. Try another title.");
      return;
    }

    renderResults(shows);
    setStatus(`Found ${shows.length} show${shows.length === 1 ? "" : "s"}. Select one for details.`);
  } catch (error) {
    if (request.signal.aborted) return;
    setStatus(error instanceof Error ? error.message : "Could not reach TVmaze.", true);
  } finally {
    if (activeRequest === request) {
      activeRequest = undefined;
      searchButton.disabled = false;
    }
  }
}

function renderResults(shows) {
  const fragment = document.createDocumentFragment();
  for (const show of shows) {
    const button = document.createElement("button");
    button.className = "result-card";
    button.type = "button";
    button.setAttribute("aria-controls", "show-details");
    button.setAttribute("aria-pressed", "false");

    const title = document.createElement("strong");
    title.textContent = show.name || "Untitled show";
    const description = document.createElement("span");
    description.textContent = [
      show.type,
      show.premiered ? `Premiered ${show.premiered}` : "",
      formatRating(show.rating?.average),
    ].filter(Boolean).join(" · ");

    button.append(title, description);
    button.addEventListener("click", () => {
      resultsContainer.querySelectorAll(".result-card").forEach((result) => {
        result.setAttribute("aria-pressed", String(result === button));
      });
      renderDetails(show);
    });
    fragment.append(button);
  }
  resultsContainer.replaceChildren(fragment);
}

function renderDetails(show) {
  const heading = document.createElement("h2");
  heading.textContent = show.name || "Untitled show";

  const header = document.createElement("div");
  header.className = "details-header";
  const imageUrl = show.image?.medium;
  if (typeof imageUrl === "string" && imageUrl.startsWith("https://static.tvmaze.com/")) {
    const poster = document.createElement("img");
    poster.className = "poster";
    poster.src = imageUrl;
    poster.alt = `Poster for ${show.name || "this show"}`;
    poster.loading = "lazy";
    poster.addEventListener("error", () => poster.remove(), { once: true });
    header.append(poster);
  }

  const titleGroup = document.createElement("div");
  titleGroup.append(heading);
  const type = document.createElement("p");
  type.className = "muted";
  type.textContent = [show.type, show.language, show.status].filter(Boolean).join(" · ");
  titleGroup.append(type);
  header.append(titleGroup);

  const detailsList = document.createElement("dl");
  const runtime = show.averageRuntime ?? show.runtime;
  const channel = show.network?.name || show.webChannel?.name || "Not listed";
  addDetail(detailsList, "Rating", formatRating(show.rating?.average));
  addDetail(detailsList, "Airtime", formatSchedule(show));
  addDetail(detailsList, "Episode runtime", runtime ? `${runtime} minutes` : "Not listed");
  addDetail(detailsList, "Network / platform", channel);
  addDetail(detailsList, "Genres", show.genres?.join(", ") || "Not listed");
  addDetail(detailsList, "Premiered", show.premiered || "Not listed");
  if (show.ended) addDetail(detailsList, "Ended", show.ended);

  const summary = document.createElement("p");
  summary.className = "summary";
  summary.textContent = getSummaryText(show.summary);

  const link = document.createElement("a");
  link.className = "tvmaze-link";
  link.href = `https://www.tvmaze.com/shows/${encodeURIComponent(String(show.id))}`;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "View this show on TVmaze";

  showDetails.append(header, detailsList, summary, link);
  showDetails.hidden = false;
}

function addDetail(list, label, value) {
  const item = document.createElement("div");
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.textContent = value;
  item.append(term, description);
  list.append(item);
}

function formatRating(rating) {
  return typeof rating === "number" ? `${rating.toFixed(1)} / 10` : "Not rated";
}

function formatSchedule(show) {
  const days = show.schedule?.days;
  const time = show.schedule?.time;
  if ((!Array.isArray(days) || !days.length) && !time) return "Not listed";

  const schedule = [Array.isArray(days) && days.length ? days.join(", ") : "", time ? `at ${time}` : ""]
    .filter(Boolean)
    .join(" ");
  const timezone = show.network?.country?.timezone || show.webChannel?.country?.timezone;
  return timezone ? `${schedule} (${timezone})` : schedule;
}

function getSummaryText(summary) {
  if (typeof summary !== "string" || !summary) return "No summary available.";
  const parsedSummary = new DOMParser().parseFromString(summary, "text/html");
  return parsedSummary.body.textContent?.trim() || "No summary available.";
}

function setStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("error", isError);
}
