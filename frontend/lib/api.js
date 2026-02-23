const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/api";

async function call(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "API error");
  }
  return res.json();
}

export async function fetchRegions() {
  return call("/regions");
}

export async function fetchDemographics(regionCode) {
  return call(`/regions/${regionCode}/demographics`);
}

export async function fetchNews(regionCode, fromDate, toDate, options = {}) {
  const q = new URLSearchParams({ from: fromDate, to: toDate });
  if (options.source) q.set("source", options.source);
  if (options.includeQuality) q.set("include_quality", "true");
  return call(`/regions/${regionCode}/news?${q.toString()}`);
}

export async function fetchSalesSummary(regionCode, fromDate, toDate) {
  const q = new URLSearchParams({ region_code: regionCode, from: fromDate, to: toDate });
  return call(`/sales/summary?${q.toString()}`);
}

export async function fetchSalesDimensions(regionCode, fromDate, toDate) {
  const q = new URLSearchParams({ region_code: regionCode, from: fromDate, to: toDate });
  return call(`/sales/summary/dimensions?${q.toString()}`);
}

export async function syncNews(fromDate, toDate, regionCode) {
  const q = new URLSearchParams({ from: fromDate, to: toDate });
  if (regionCode) q.set("region_code", regionCode);
  return call(`/news/collect?${q.toString()}`, {
    method: "POST",
  });
}

export async function generateReport(payload) {
  return call("/reports/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function uploadSalesCsv(file) {
  const formData = new FormData();
  formData.append("file", file);
  return call("/sales/upload", {
    method: "POST",
    body: formData,
  });
}
