# StocXView frontend

React + Vite + Tailwind CSS + Recharts. A small multi-page site that shows Nifty 20 share prices, news mood and the daily recap from the FastAPI backend. Inter is the only font and is bundled locally.

## Run

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # production build into dist/
npm run lint
```

The API address comes from `VITE_API_BASE_URL` (defaults to `http://localhost:8000`). To change it, create `frontend/.env.local`:

```
VITE_API_BASE_URL=http://localhost:8000
```

## Pages

| Address | Page | Data it loads |
| --- | --- | --- |
| `/` | Home: plain-English market summary, biggest moves, links to each feature, how it works, system status | `/api/status`, `/api/tickers` |
| `/companies` | All 20 companies with search (names and nicknames) and sorting | `/api/tickers` |
| `/companies/RELIANCE.NS` | One company: summary sentence, key numbers, price and news chart, headlines, recent recaps | `/api/tickers`, `/api/company/{ticker}/chart`, `/api/news/feed?ticker=`, `/api/summaries/daily?ticker=` |
| `/news` | Headline feed with company and mood filters, including whole-market news | `/api/news/feed` |
| `/recap` | End-of-day recap written by Airflow, grouped by day | `/api/summaries/daily` |

Filters and chart windows live in the address (for example `/news?company=M%26M.NS&mood=NEGATIVE` or `/companies/M%26M.NS?range=1H`), so back, forward, refresh and shared links all keep them.

Each page polls only its own endpoints every 10 seconds (the recap every 60 seconds), pauses while the browser tab is hidden, and retries every 10 seconds after a failure. If the server goes away, the page keeps the last data it received and shows a banner until the server is back.

## Files

| File | What it does |
| --- | --- |
| `src/main.jsx` | Starts React and wraps the whole app in an error boundary. |
| `src/App.jsx` | Picks the page for the current address and draws the nav bar, offline banner and footer around it. |
| `src/router.js` | Tiny router on top of the browser History API: read the address, go to a new one, build company links, set the tab title. |
| `src/api.js` | The only file that talks to the backend. Fetches the 5 endpoints, cleans up their data, and remembers whether the server is reachable and which mode it is in. |
| `src/usePoll.js` | One hook that loads data for a page, refreshes it on a timer, and keeps the last good copy. |
| `src/companies.js` | Company names, sectors and nicknames for the 20 tickers, plus search. |
| `src/format.js` | IST time, rupees, percentages, news-mood labels and the replay/live explanations. |
| `src/index.css` | Inter font, colour palette and base styles. |
| `src/pages/HomePage.jsx` | The home page. |
| `src/pages/CompaniesPage.jsx` | The list of 20 companies. |
| `src/pages/CompanyPage.jsx` | One company's detail page. |
| `src/pages/NewsPage.jsx` | The news feed. |
| `src/pages/RecapPage.jsx` | The daily recap. |
| `src/components/NavBar.jsx` | Top navigation, connection status and the offline banner. |
| `src/components/Link.jsx` | A link that changes pages without reloading the site. |
| `src/components/PriceChart.jsx` | Price line with news headlines plotted by mood. |
| `src/components/NewsList.jsx` | The list of headlines used on the news and company pages. |
| `src/components/Pills.jsx` | Small coloured tags for price moves and news mood. |
| `src/components/Notice.jsx` | The dashed box used for loading, empty and error messages. |
| `src/components/ErrorBoundary.jsx` | Catches a crash in one page so the rest of the site keeps working. |
