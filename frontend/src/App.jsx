import { useCallback, useEffect, useState } from 'react';
import EodSummaryTable from './components/EodSummaryTable';
import Header from './components/Header';
import NewsFeed from './components/NewsFeed';
import PriceSentimentChart from './components/PriceSentimentChart';
import StockTable from './components/StockTable';
import {
  fetchEodSummary,
  fetchHealth,
  fetchNews,
  fetchStockHistory,
  fetchStocks,
} from './services/api';

const POLL_INTERVAL_MS = 10_000;

export default function App() {
  const [stocks, setStocks] = useState([]);
  const [selectedTicker, setSelectedTicker] = useState('RELIANCE.NS');
  const [history, setHistory] = useState({ ticker: 'RELIANCE.NS', prices: [], rollups: [] });
  const [news, setNews] = useState([]);
  const [eodRows, setEodRows] = useState([]);
  const [showAllNews, setShowAllNews] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [isMock, setIsMock] = useState(true);
  const [lastUpdatedUtc, setLastUpdatedUtc] = useState('');
  const [loading, setLoading] = useState(true);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    const [healthRes, stocksRes, historyRes, newsRes, eodRes] = await Promise.all([
      fetchHealth(),
      fetchStocks(),
      fetchStockHistory(selectedTicker, 60),
      fetchNews(showAllNews ? '' : selectedTicker, 20),
      fetchEodSummary(),
    ]);

    setStocks(Array.isArray(stocksRes.data) ? stocksRes.data : []);
    setHistory(historyRes.data || { ticker: selectedTicker, prices: [], rollups: [] });
    setNews(Array.isArray(newsRes.data) ? newsRes.data : []);
    setEodRows(Array.isArray(eodRes.data) ? eodRes.data : []);
    setIsMock(healthRes.isMock || stocksRes.isMock);
    setLastUpdatedUtc(stocksRes.fetchedAtUtc);
    setLoading(false);
  }, [selectedTicker, showAllNews]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(loadDashboard, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [autoRefresh, loadDashboard]);

  return (
    <div className="min-h-screen bg-slate-950 p-4 text-slate-100 md:p-6">
      <div className="mx-auto max-w-7xl space-y-4">
        <Header
          isMock={isMock}
          lastUpdatedUtc={lastUpdatedUtc}
          loading={loading}
          autoRefresh={autoRefresh}
          onToggleAutoRefresh={() => setAutoRefresh((prev) => !prev)}
          onRefresh={loadDashboard}
        />

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <StockTable
              stocks={stocks}
              selectedTicker={selectedTicker}
              onSelectTicker={setSelectedTicker}
            />
          </div>

          <div className="space-y-4 lg:col-span-7">
            <PriceSentimentChart
              ticker={selectedTicker}
              history={history}
              loading={loading}
            />
            <NewsFeed
              news={news}
              selectedTicker={selectedTicker}
              showAll={showAllNews}
              onToggleShowAll={() => setShowAllNews((prev) => !prev)}
            />
          </div>
        </div>

        <EodSummaryTable
          rows={eodRows}
          selectedTicker={selectedTicker}
          onSelectTicker={setSelectedTicker}
        />
      </div>
    </div>
  );
}