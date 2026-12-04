import { useCallback, useEffect, useState } from "react";
import { listCustomers } from "../api/client";
import { MetadataBar, StateFeedback, formatPct } from "../components/DataStates";
import { MiniProgressMeter } from "../components/TelemetryVisuals";
import type { CustomerListResponse, CustomerTier } from "../types/api";

const ISSUE_OPTIONS = [
  "",
  "ISS-001",
  "ISS-002",
  "ISS-003",
  "ISS-004",
  "ISS-005",
  "ISS-006",
  "ISS-007",
  "ISS-008",
];

export function CustomersPage({ useMock }: { useMock: boolean }) {
  const [issueId, setIssueId] = useState("ISS-001");
  const [tier, setTier] = useState<CustomerTier | "">("");
  const [region, setRegion] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [data, setData] = useState<CustomerListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listCustomers(
          { issue_id: issueId, tier, region, start_date: startDate, end_date: endDate },
          { useMock, signal },
        );
        setData(res);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err);
      } finally {
        setLoading(false);
      }
    },
    [issueId, tier, region, startDate, endDate, useMock],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const resetFilters = () => {
    setIssueId("");
    setTier("");
    setRegion("");
    setStartDate("");
    setEndDate("");
  };

  return (
    <div className="page-stack">
      <MetadataBar meta={data} useMock={useMock} />

      <section className="card filter-bar" aria-label="客户筛选条件">
        <select aria-label="按问题筛选" value={issueId} onChange={(e) => setIssueId(e.target.value)}>
          {ISSUE_OPTIONS.map((id) => (
            <option key={id || "all"} value={id}>
              {id ? `问题：${id}` : "全部问题"}
            </option>
          ))}
        </select>
        <select aria-label="客户等级筛选" value={tier} onChange={(e) => setTier(e.target.value as CustomerTier | "")}>
          <option value="">全部等级</option>
          <option value="enterprise">enterprise</option>
          <option value="mid_market">mid_market</option>
          <option value="smb">smb</option>
        </select>
        <select aria-label="区域筛选" value={region} onChange={(e) => setRegion(e.target.value)}>
          <option value="">全部区域</option>
          <option value="华东">华东</option>
          <option value="华南">华南</option>
          <option value="华北">华北</option>
          <option value="西南">西南</option>
          <option value="欧洲">欧洲</option>
        </select>
        <input type="date" aria-label="开始日期" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        <input type="date" aria-label="结束日期" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
        <button type="button" className="refresh-btn" onClick={resetFilters}>
          重置
        </button>
      </section>

      <StateFeedback
        loading={loading}
        error={error}
        empty={!loading && !error && data !== null && data.items.length === 0}
        onRetry={() => void load()}
        onResetFilters={resetFilters}
      />

      {!loading && !error && data && data.items.length > 0 && (
        <section className="card">
          <div className="section-head">
            <div>
              <h2>受影响客户分析 ({data.total})</h2>
              <span className="muted-note">已按 incident_key 剔除同日重复报障工单；分母为 0 显式标记 null</span>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>客户编码</th>
                  <th>客户名称</th>
                  <th>等级</th>
                  <th>区域</th>
                  <th>活跃设备数</th>
                  <th>受影响设备数（去重）</th>
                  <th>去重工单数</th>
                  <th>重连成功率</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((cust) => {
                  const affectedPct = cust.affected_devices / Math.max(1, cust.active_device_count);
                  return (
                    <tr key={cust.id}>
                      <td><code>{cust.customer_code}</code></td>
                      <td className="cell-title">{cust.name}</td>
                      <td>
                        <span className={`pill ${cust.tier === "enterprise" ? "sev-high" : ""}`}>
                          {cust.tier}
                        </span>
                      </td>
                      <td>{cust.region}</td>
                      <td className="mono-num">{cust.active_device_count}</td>
                      <td className="mono-num" style={{ minWidth: "120px" }}>
                        <strong>{cust.affected_devices}</strong>
                        <MiniProgressMeter
                          value={affectedPct}
                          tone={affectedPct > 0.4 ? "err" : affectedPct > 0.15 ? "warn" : "accent"}
                        />
                      </td>
                      <td className="mono-num">{cust.deduplicated_ticket_count}</td>
                      <td className="mono-num">{formatPct(cust.reconnect_rate)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
