"use client";

import { useEffect, useMemo, useState } from "react";
import {
  fetchDemographics,
  fetchNews,
  fetchRegions,
  fetchSalesDimensions,
  fetchSalesSummary,
  generateReport,
  syncNews,
  uploadSalesCsv,
} from "../lib/api";

const NEWS_PAGE_SIZE = 10;
const REPORT_HERO_IMAGE = "/market-report-hero.svg";
const REGION_ORDER = ["seoul", "gyeonggi", "incheon", "busan", "daegu", "ulsan", "daejeon", "gwangju"];

const FALLBACK_REGIONS = [
  { code: "seoul", name_ko: "서울", sido_code: "11" },
  { code: "gyeonggi", name_ko: "경기", sido_code: "41" },
  { code: "incheon", name_ko: "인천", sido_code: "28" },
  { code: "busan", name_ko: "부산", sido_code: "26" },
  { code: "daegu", name_ko: "대구", sido_code: "27" },
  { code: "ulsan", name_ko: "울산", sido_code: "31" },
  { code: "daejeon", name_ko: "대전", sido_code: "30" },
  { code: "gwangju", name_ko: "광주", sido_code: "29" },
];

const FALLBACK_DEMOGRAPHICS = {
  seoul: { population: 9334953, households: 4475726, age_0_19: 14.2, age_20_39: 31.7, age_40_59: 30.9, age_60_plus: 23.2 },
  gyeonggi: { population: 13626196, households: 5610470, age_0_19: 18.1, age_20_39: 30.3, age_40_59: 31.2, age_60_plus: 20.4 },
  incheon: { population: 2999127, households: 1265710, age_0_19: 16.8, age_20_39: 29.4, age_40_59: 31.1, age_60_plus: 22.7 },
  busan: { population: 3300121, households: 1498321, age_0_19: 12.8, age_20_39: 26.2, age_40_59: 32.4, age_60_plus: 28.6 },
  daegu: { population: 2369872, households: 1032222, age_0_19: 14.1, age_20_39: 27.8, age_40_59: 32.8, age_60_plus: 25.3 },
  ulsan: { population: 1101000, households: 480000, age_0_19: 15.0, age_20_39: 28.9, age_40_59: 33.4, age_60_plus: 22.7 },
  daejeon: { population: 1452368, households: 659210, age_0_19: 15.5, age_20_39: 30.6, age_40_59: 31.5, age_60_plus: 22.4 },
  gwangju: { population: 1431255, households: 634501, age_0_19: 15.2, age_20_39: 28.7, age_40_59: 31.7, age_60_plus: 24.4 },
};

function sortRegionsByOrder(rows) {
  const rank = Object.fromEntries(REGION_ORDER.map((code, idx) => [code, idx]));
  return [...rows].sort((a, b) => (rank[a.code] ?? 999) - (rank[b.code] ?? 999));
}

function dateDaysAgo(days) {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function BarChart({ title, rows, unit = "" }) {
  const max = rows.reduce((acc, row) => Math.max(acc, row.sales), 0);
  return (
    <div className="panel">
      <h4 className="card-title">{title}</h4>
      {rows.length === 0 ? (
        <p>데이터 없음</p>
      ) : (
        <div className="chart-wrap">
          {rows.map((row) => {
            const width = max > 0 ? Math.max(6, Math.round((row.sales / max) * 100)) : 0;
            return (
              <div key={row.key} className="bar-row">
                <span className="bar-key">{row.key}</span>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${width}%` }} />
                </div>
                <span className="bar-value">{row.sales.toLocaleString()}{unit}</span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function CitationLinks({ links }) {
  if (!links || links.length === 0) {
    return <span className="muted">근거 링크 없음</span>;
  }
  return (
    <div className="citations">
      {links.map((url, idx) => (
        <a key={`${url}-${idx}`} href={url} target="_blank" rel="noreferrer">
          근거 {idx + 1}
        </a>
      ))}
    </div>
  );
}

function fallbackDemographics(regionCode) {
  const row = FALLBACK_DEMOGRAPHICS[regionCode] || FALLBACK_DEMOGRAPHICS.seoul;
  return {
    region_code: regionCode,
    as_of: new Date().toISOString().slice(0, 10),
    ...row,
  };
}

function topicKoreanLabel(topic) {
  if (topic === "living") return "리빙/가구";
  if (topic === "real_estate") return "부동산/주거";
  if (topic === "housing_development") return "주거개발";
  if (topic === "regional_economy") return "지역경제";
  return "기타";
}

function createExecutiveHighlights({ region, demographics, sales, news }) {
  const regionName = region?.name_ko || "선택 지역";
  const newsCount = Array.isArray(news) ? news.length : 0;
  const totalSales = sales?.total_sales || 0;
  const population = demographics?.population || 0;
  const households = demographics?.households || 0;
  return [
    `${regionName}의 인구(${population.toLocaleString()}명)·세대(${households.toLocaleString()}세대) 기반 수요가 확인됩니다.`,
    `분석 기간 내 뉴스 ${newsCount}건과 매출 ${totalSales.toLocaleString()}원을 기준으로 시장 신호를 종합했습니다.`,
    "데이터 기반으로 단기 실행안(캠페인/SKU)과 중기 실행안(채널/포트폴리오)을 분리해 제시합니다.",
  ];
}

function createSwotMatrix({ demographics, sales, news, salesDims }) {
  const newsCount = Array.isArray(news) ? news.length : 0;
  const totalSales = sales?.total_sales || 0;
  const population = demographics?.population || 0;
  const topCategory = salesDims?.by_product_category?.[0]?.key || "핵심 제품군";
  const economyHits = (news || []).filter((n) => n.topic === "regional_economy").length;
  const devHits = (news || []).filter((n) => n.topic === "housing_development").length;

  return {
    strengths: [
      `인구 ${population.toLocaleString()}명 규모의 잠재 수요 기반`,
      `누적 매출 ${totalSales.toLocaleString()}원으로 검증된 구매 신호`,
      `${topCategory} 중심의 제품군 집중도가 높음`,
    ],
    weaknesses: [
      "뉴스·매출 데이터가 특정 시점에 편중될 가능성",
      "지역별 채널/고객 세분 데이터가 아직 제한적",
      "외부 거시지표(금리/물가) 반영 수준이 낮을 수 있음",
    ],
    opportunities: [
      `지역경제 관련 이슈 ${economyHits}건으로 상권 변화 탐지 가능`,
      `주거개발/입주 관련 이슈 ${devHits}건으로 신규 수요 선점 기회`,
      "뉴스 기반 타이밍 마케팅으로 전환율 개선 여지",
    ],
    threats: [
      "경기 둔화 또는 소비심리 위축 시 수요 감소 위험",
      "원가·물류비 상승에 따른 마진 압박 가능성",
      `근거 뉴스가 ${newsCount}건 이하로 감소 시 판단 신뢰도 하락 가능`,
    ],
  };
}

export default function Dashboard() {
  const [regions, setRegions] = useState(FALLBACK_REGIONS);
  const [regionCode, setRegionCode] = useState("seoul");
  const [fromDate, setFromDate] = useState(dateDaysAgo(1825)); // 5년
  const [toDate, setToDate] = useState(dateDaysAgo(0));
  const [demographics, setDemographics] = useState(null);
  const [news, setNews] = useState([]);
  const [sales, setSales] = useState(null);
  const [salesDims, setSalesDims] = useState({ by_year: [], by_product_category: [] });
  const [report, setReport] = useState(null);
  const [syncStats, setSyncStats] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [newsPage, setNewsPage] = useState(1);
  const [newsSearchInput, setNewsSearchInput] = useState("");
  const [newsSearchQuery, setNewsSearchQuery] = useState("");

  useEffect(() => {
    fetchRegions()
      .then((res) => {
        const nextRegions = sortRegionsByOrder(Array.isArray(res) && res.length > 0 ? res : FALLBACK_REGIONS);
        setRegions(nextRegions);
        if (!nextRegions.find((r) => r.code === regionCode)) {
          setRegionCode(nextRegions[0].code);
        }
        if (!Array.isArray(res) || res.length === 0) {
          setMessage("지역 목록 API 응답이 비어 기본 8개 지역 목록으로 표시합니다.");
        }
      })
      .catch(() => {
        const sortedFallback = sortRegionsByOrder(FALLBACK_REGIONS);
        setRegions(sortedFallback);
        if (!sortedFallback.find((r) => r.code === regionCode)) {
          setRegionCode(sortedFallback[0].code);
        }
        setMessage("지역 목록 API 연결에 실패해 기본 8개 지역 목록으로 표시합니다.");
      });
  }, []);

  async function refresh() {
    if (!regionCode) return;
    setLoading(true);
    setMessage("");
    setDemographics(fallbackDemographics(regionCode));
    try {
      const [dRes, nRes, sRes, dimsRes] = await Promise.allSettled([
        fetchDemographics(regionCode),
        fetchNews(regionCode, fromDate, toDate, { includeQuality: true }),
        fetchSalesSummary(regionCode, fromDate, toDate),
        fetchSalesDimensions(regionCode, fromDate, toDate),
      ]);
      const errors = [];

      if (dRes.status === "fulfilled" && dRes.value) {
        setDemographics(dRes.value);
      } else {
        setDemographics(fallbackDemographics(regionCode));
        errors.push("기본 정보는 fallback 데이터로 표시했습니다.");
      }

      if (nRes.status === "fulfilled") {
        setNews(nRes.value);
        setNewsPage(1);
      } else {
        setNews([]);
        setNewsPage(1);
        errors.push("뉴스 조회에 실패했습니다.");
      }

      if (sRes.status === "fulfilled") {
        setSales(sRes.value);
      } else {
        setSales({
          region_code: regionCode,
          total_sales: 0,
          tx_count: 0,
          period_from: fromDate,
          period_to: toDate,
        });
        errors.push("데스커 요약 조회에 실패했습니다.");
      }

      if (dimsRes.status === "fulfilled") {
        setSalesDims(dimsRes.value);
      } else {
        setSalesDims({ by_year: [], by_product_category: [] });
      }

      if (errors.length > 0) {
        setMessage(errors.join(" "));
      }
    } catch (err) {
      setMessage(String(err.message || err));
    } finally {
      setLoading(false);
    }
  }

  async function onGenerateReport() {
    setLoading(true);
    setMessage("");
    try {
      const r = await generateReport({
        region_code: regionCode,
        period_from: fromDate,
        period_to: toDate,
        report_template_version: "v2",
        min_evidence_count: 0,
      });
      setReport(r);
    } catch (err) {
      setMessage(String(err.message || err));
    } finally {
      setLoading(false);
    }
  }

  async function onSyncNews() {
    setLoading(true);
    setMessage("");
    try {
      const res = await syncNews(fromDate, toDate, regionCode);
      setSyncStats(res);
      setMessage(
        `뉴스 수집 완료: 수집 ${res.scanned}건 / 신규 ${res.inserted}건 / 중복 ${res.duplicate_skipped}건 / 품질제외 ${res.quality_rejected}건`
      );
      await refresh();
    } catch (err) {
      setMessage(String(err.message || err));
    } finally {
      setLoading(false);
    }
  }

  async function onUploadCsv(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setMessage("");
    try {
      const res = await uploadSalesCsv(file);
      setUploadResult(res);
      setMessage(
        `업로드 완료: 성공 ${res.uploaded}건 / 실패 ${res.rejected}건, batch=${res.batch_id.slice(0, 8)}...`
      );
      await refresh();
    } catch (err) {
      setMessage(String(err.message || err));
    } finally {
      setLoading(false);
      e.target.value = "";
    }
  }

  const region = useMemo(() => regions.find((r) => r.code === regionCode), [regions, regionCode]);
  const filteredNews = useMemo(() => {
    const q = newsSearchQuery.trim().toLowerCase();
    if (!q) return news;
    return news.filter((item) => (item.title || "").toLowerCase().includes(q));
  }, [news, newsSearchQuery]);
  const totalNewsPages = useMemo(
    () => Math.max(1, Math.ceil(filteredNews.length / NEWS_PAGE_SIZE)),
    [filteredNews]
  );
  const pagedNews = useMemo(() => {
    const start = (newsPage - 1) * NEWS_PAGE_SIZE;
    return filteredNews.slice(start, start + NEWS_PAGE_SIZE);
  }, [filteredNews, newsPage]);
  const reportTopicRows = useMemo(() => {
    const total = news.length || 1;
    const countMap = news.reduce((acc, row) => {
      const key = row.topic || "etc";
      acc[key] = (acc[key] || 0) + 1;
      return acc;
    }, {});
    return Object.entries(countMap)
      .map(([topic, count]) => ({
        topic,
        label: topicKoreanLabel(topic),
        count,
        ratio: Math.round((count / total) * 100),
      }))
      .sort((a, b) => b.count - a.count);
  }, [news]);
  const executiveHighlights = useMemo(
    () => createExecutiveHighlights({ region, demographics, sales, news }),
    [region, demographics, sales, news]
  );
  const swot = useMemo(
    () => createSwotMatrix({ demographics, sales, news, salesDims }),
    [demographics, sales, news, salesDims]
  );

  return (
    <main>
      <h1>가구 상권 및 시장 분석 대시보드</h1>

      <section className="panel grid">
        <div>
          <label>지역 (시/도)</label>
          <select value={regionCode} onChange={(e) => setRegionCode(e.target.value)}>
            {regions.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name_ko} ({r.sido_code})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label>시작일 (최대 5년)</label>
          <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
        </div>
        <div>
          <label>종료일</label>
          <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
        </div>
        <div>
          <label>데스커 CSV 업로드</label>
          <input type="file" accept=".csv" onChange={onUploadCsv} />
          <small className="muted">권장 컬럼: region,year,quarter,sales,product_category,store_count</small>
        </div>
      </section>

      <section className="panel grid actions">
        <button onClick={refresh} disabled={loading}>데이터 조회</button>
        <button onClick={onSyncNews} disabled={loading}>뉴스 수집</button>
        <button onClick={onGenerateReport} disabled={loading}>보고서 생성</button>
      </section>

      {message && (
        <section className="panel">
          <code>{message}</code>
        </section>
      )}

      <section className="panel grid two-col">
        <div>
          <h3 className="card-title">지역 개요 {region ? `(${region.name_ko})` : ""}</h3>
          {demographics ? (
            <div className="table-wrap">
              <table className="data-table region-overview-table">
                <thead>
                  <tr>
                    <th>항목</th>
                    <th>값</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td>시도코드</td><td>{region?.sido_code || "-"}</td></tr>
                  <tr><td>인구수</td><td>{demographics.population.toLocaleString()}명</td></tr>
                  <tr><td>세대수</td><td>{demographics.households.toLocaleString()}세대</td></tr>
                  <tr><td>연령비율 (0-19세)</td><td>{demographics.age_0_19}%</td></tr>
                  <tr><td>연령비율 (20-39세)</td><td>{demographics.age_20_39}%</td></tr>
                  <tr><td>연령비율 (40-59세)</td><td>{demographics.age_40_59}%</td></tr>
                  <tr><td>연령비율 (60세 이상)</td><td>{demographics.age_60_plus}%</td></tr>
                </tbody>
              </table>
            </div>
          ) : (
            <p>조회 결과가 없습니다.</p>
          )}
        </div>

        <div>
          <h3 className="card-title">데스커 실적 요약</h3>
          {sales ? (
            <ul>
              <li>총 매출: {sales.total_sales.toLocaleString()}원</li>
              <li>거래 건수: {sales.tx_count}건</li>
              <li>기간: {sales.period_from} ~ {sales.period_to}</li>
            </ul>
          ) : (
            <p>조회 결과가 없습니다.</p>
          )}
        </div>
      </section>

      <section className="grid two-col">
        <BarChart title="연도별 매출" rows={salesDims.by_year || []} unit="원" />
        <BarChart title="제품군별 매출" rows={salesDims.by_product_category || []} unit="원" />
      </section>

      <section className="panel">
        <h3 className="card-title">뉴스 목록 (5년 이내)</h3>
        <div className="news-search-row">
          <input
            type="text"
            placeholder="뉴스 제목 검색어 입력"
            value={newsSearchInput}
            onChange={(e) => setNewsSearchInput(e.target.value)}
          />
          <button
            type="button"
            onClick={() => {
              setNewsSearchQuery(newsSearchInput);
              setNewsPage(1);
            }}
          >
            검색
          </button>
          <button
            type="button"
            className="secondary-btn"
            onClick={() => {
              setNewsSearchInput("");
              setNewsSearchQuery("");
              setNewsPage(1);
            }}
          >
            초기화
          </button>
        </div>
        {news.length === 0 ? (
          <p>선택한 기간에 뉴스가 없습니다.</p>
        ) : filteredNews.length === 0 ? (
          <p>검색 결과가 없습니다.</p>
        ) : (
          <div className="table-wrap news-table-wrap">
            <table className="data-table news-table">
              <thead>
                <tr>
                  <th>제목</th>
                  <th>링크</th>
                  <th>게시일자</th>
                </tr>
              </thead>
              <tbody>
                {pagedNews.map((item) => (
                  <tr key={item.id}>
                    <td className="news-title-cell">
                      <span className="news-title-text">{item.title}</span>
                    </td>
                    <td>
                      <a className="news-link-btn" href={item.url} target="_blank" rel="noreferrer">
                        링크
                      </a>
                    </td>
                    <td>{item.published_at.slice(0, 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {filteredNews.length > 0 && (
          <div className="pagination" aria-label="뉴스 페이지">
            <button
              type="button"
              className="page-btn"
              disabled={newsPage === 1}
              onClick={() => setNewsPage((prev) => Math.max(1, prev - 1))}
            >
              이전
            </button>
            {Array.from({ length: totalNewsPages }, (_, idx) => idx + 1).map((page) => (
              <button
                key={page}
                type="button"
                className={`page-btn ${newsPage === page ? "active" : ""}`}
                onClick={() => setNewsPage(page)}
              >
                {page}
              </button>
            ))}
            <button
              type="button"
              className="page-btn"
              disabled={newsPage === totalNewsPages}
              onClick={() => setNewsPage((prev) => Math.min(totalNewsPages, prev + 1))}
            >
              다음
            </button>
          </div>
        )}
      </section>

      <section className="panel">
        <h3 className="card-title">뉴스 수집 통계</h3>
        {syncStats ? (
          <ul>
            <li>기간: {syncStats.window_from} ~ {syncStats.window_to}</li>
            <li>수집: {syncStats.scanned}건</li>
            <li>신규: {syncStats.inserted}건</li>
            <li>중복 제외: {syncStats.duplicate_skipped}건</li>
            <li>품질 제외: {syncStats.quality_rejected}건</li>
          </ul>
        ) : (
          <p>뉴스 수집 실행 후 통계가 표시됩니다.</p>
        )}
      </section>

      <section className="panel">
        <h3 className="card-title">CSV 업로드 결과</h3>
        {uploadResult ? (
          <div>
            <p>성공 {uploadResult.uploaded}건 / 실패 {uploadResult.rejected}건</p>
            {uploadResult.errors?.length > 0 ? (
              <ul>
                {uploadResult.errors.slice(0, 20).map((err, idx) => (
                  <li key={`${err.row_number}-${err.column}-${idx}`}>
                    row {err.row_number}, {err.column}: {err.reason}
                    {err.raw_value ? ` (${err.raw_value})` : ""}
                  </li>
                ))}
              </ul>
            ) : (
              <p>오류 없이 업로드되었습니다.</p>
            )}
          </div>
        ) : (
          <p>아직 업로드 이력이 없습니다.</p>
        )}
      </section>

      <section className="panel">
        <h3 className="card-title">AI 보고서</h3>
        {report ? (
          <div className="report-pro">
            <header className="report-header">
              <div>
                <h4>Executive Summary</h4>
                <p className="muted">
                  {region?.name_ko || report.region_code} | {report.period_from} ~ {report.period_to}
                </p>
              </div>
              <img src={REPORT_HERO_IMAGE} alt="시장 보고서 이미지" className="report-hero-image" />
            </header>

            <div className="report-kpi-grid">
              <div className="report-kpi-card">
                <span className="report-kpi-label">인구수</span>
                <strong>{(demographics?.population || 0).toLocaleString()}명</strong>
              </div>
              <div className="report-kpi-card">
                <span className="report-kpi-label">세대수</span>
                <strong>{(demographics?.households || 0).toLocaleString()}세대</strong>
              </div>
              <div className="report-kpi-card">
                <span className="report-kpi-label">누적 매출</span>
                <strong>{(sales?.total_sales || 0).toLocaleString()}원</strong>
              </div>
              <div className="report-kpi-card">
                <span className="report-kpi-label">뉴스 근거</span>
                <strong>{news.length}건</strong>
              </div>
            </div>

            <section className="report-grid">
              <article>
                <h4>핵심 요약</h4>
                <ul className="report-bullet-list">
                  {executiveHighlights.map((line, idx) => (
                    <li key={`summary-${idx}`}>{line}</li>
                  ))}
                </ul>
              </article>
            </section>

            <section className="report-grid two-col">
              <article>
                <h4>뉴스 주제 비중 차트</h4>
                {reportTopicRows.length === 0 ? (
                  <p className="muted">표시할 뉴스 데이터가 없습니다.</p>
                ) : (
                  <div className="topic-chart-wrap">
                    {reportTopicRows.map((row) => (
                      <div key={`topic-${row.topic}`} className="topic-chart-row">
                        <span>{row.label}</span>
                        <div className="topic-bar-track">
                          <div className="topic-bar-fill" style={{ width: `${Math.max(row.ratio, 4)}%` }} />
                        </div>
                        <span>{row.count}건</span>
                      </div>
                    ))}
                  </div>
                )}
              </article>
              <article>
                <h4>근거 뉴스 도표</h4>
                {report.evidence_summary?.length > 0 ? (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>제목</th>
                          <th>출처</th>
                          <th>게시일자</th>
                        </tr>
                      </thead>
                      <tbody>
                        {report.evidence_summary.slice(0, 6).map((item) => (
                          <tr key={`evidence-${item.id}`}>
                            <td>{item.title}</td>
                            <td>{item.source}</td>
                            <td>{item.published_at.slice(0, 10)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="muted">근거 뉴스가 없습니다.</p>
                )}
              </article>
            </section>

            <section className="report-grid">
              <article>
                <h4>SWOT 분석</h4>
                <div className="swot-grid">
                  <div className="swot-card strength">
                    <h5>Strengths</h5>
                    <ul className="report-bullet-list">
                      {swot.strengths.map((item, idx) => (
                        <li key={`s-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="swot-card weakness">
                    <h5>Weaknesses</h5>
                    <ul className="report-bullet-list">
                      {swot.weaknesses.map((item, idx) => (
                        <li key={`w-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="swot-card opportunity">
                    <h5>Opportunities</h5>
                    <ul className="report-bullet-list">
                      {swot.opportunities.map((item, idx) => (
                        <li key={`o-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="swot-card threat">
                    <h5>Threats</h5>
                    <ul className="report-bullet-list">
                      {swot.threats.map((item, idx) => (
                        <li key={`t-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </article>
            </section>

            <section className="report-grid">
              <article>
                <h4>지역 고유 특성 및 시장 진단</h4>
                <p>{report.overview_text}</p>
                <p>{report.characteristics_text}</p>
                <CitationLinks
                  links={[
                    ...(report.citations?.overview || []),
                    ...(report.citations?.characteristics || []),
                  ]}
                />
              </article>
              <article>
                <h4>성장 잠재력 및 발전 가능성</h4>
                <p>{report.growth_potential_text}</p>
                <p>
                  지역경제/주거개발 뉴스와 실제 매출 신호를 함께 모니터링하면 해당 지역의 중기 성장 전환점을
                  더 빠르게 포착할 수 있습니다.
                </p>
                <CitationLinks links={report.citations?.growth} />
              </article>
              <article>
                <h4>전략 및 실행 로드맵</h4>
                <p>{report.strategy_text}</p>
                <p>{report.next_plan_text}</p>
                <CitationLinks
                  links={[
                    ...(report.citations?.strategy || []),
                    ...(report.citations?.future_plan || []),
                  ]}
                />
              </article>
            </section>
          </div>
        ) : (
          <p>보고서를 아직 생성하지 않았습니다.</p>
        )}
      </section>
    </main>
  );
}
