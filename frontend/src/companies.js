export const COMPANIES = {
  'RELIANCE.NS': { name: 'Reliance Industries', short: 'Reliance', sector: 'Energy & telecom', aliases: ['Jio', 'RIL', 'Ambani'] },
  'TCS.NS': { name: 'Tata Consultancy Services', short: 'TCS', sector: 'IT services', aliases: ['Tata Consultancy'] },
  'HDFCBANK.NS': { name: 'HDFC Bank', short: 'HDFC Bank', sector: 'Banking', aliases: ['HDFC'] },
  'ICICIBANK.NS': { name: 'ICICI Bank', short: 'ICICI Bank', sector: 'Banking', aliases: ['ICICI'] },
  'INFY.NS': { name: 'Infosys', short: 'Infosys', sector: 'IT services', aliases: ['Infy'] },
  'BHARTIARTL.NS': { name: 'Bharti Airtel', short: 'Airtel', sector: 'Telecom', aliases: ['Airtel', 'Bharti'] },
  'SBIN.NS': { name: 'State Bank of India', short: 'SBI', sector: 'Banking', aliases: ['SBI', 'State Bank'] },
  'ITC.NS': { name: 'ITC', short: 'ITC', sector: 'Consumer goods', aliases: ['ITC Limited'] },
  'LT.NS': { name: 'Larsen & Toubro', short: 'L&T', sector: 'Engineering', aliases: ['L&T', 'Larsen'] },
  'HINDUNILVR.NS': { name: 'Hindustan Unilever', short: 'HUL', sector: 'Consumer goods', aliases: ['HUL'] },
  'BAJFINANCE.NS': { name: 'Bajaj Finance', short: 'Bajaj Finance', sector: 'Lending', aliases: ['BFL', 'Bajaj'] },
  'AXISBANK.NS': { name: 'Axis Bank', short: 'Axis Bank', sector: 'Banking', aliases: ['Axis'] },
  'KOTAKBANK.NS': { name: 'Kotak Mahindra Bank', short: 'Kotak', sector: 'Banking', aliases: ['Kotak'] },
  'MARUTI.NS': { name: 'Maruti Suzuki', short: 'Maruti', sector: 'Cars', aliases: ['Suzuki'] },
  'SUNPHARMA.NS': { name: 'Sun Pharmaceutical', short: 'Sun Pharma', sector: 'Medicines', aliases: ['Sun Pharma'] },
  'HCLTECH.NS': { name: 'HCL Technologies', short: 'HCLTech', sector: 'IT services', aliases: ['HCL'] },
  'TITAN.NS': { name: 'Titan Company', short: 'Titan', sector: 'Jewellery & watches', aliases: ['Tanishq'] },
  'NTPC.NS': { name: 'NTPC', short: 'NTPC', sector: 'Power', aliases: ['National Thermal Power'] },
  'M&M.NS': { name: 'Mahindra & Mahindra', short: 'Mahindra', sector: 'Cars & tractors', aliases: ['Mahindra', 'M&M'] },
  'WIPRO.NS': { name: 'Wipro', short: 'Wipro', sector: 'IT services', aliases: [] },
};

export const MARKET_GENERAL = 'MARKET_GENERAL';

export function companyName(ticker) {
  if (ticker === MARKET_GENERAL) return 'Whole market';
  return COMPANIES[ticker]?.name ?? displayCode(ticker);
}

export function shortName(ticker) {
  if (ticker === MARKET_GENERAL) return 'Market';
  return COMPANIES[ticker]?.short ?? displayCode(ticker);
}

export function sector(ticker) {
  return COMPANIES[ticker]?.sector ?? 'Nifty 20';
}

export function displayCode(ticker) {
  return String(ticker ?? '').replace(/\.NS$/, '');
}

export function matchesSearch(ticker, query) {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const info = COMPANIES[ticker];
  const haystack = [ticker, info?.name, info?.sector, ...(info?.aliases ?? [])];
  return haystack.some((text) => text && text.toLowerCase().includes(q));
}
