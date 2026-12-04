import { useCallback, useEffect, useState } from "react";
import { listReleases } from "../api/client";
import { MetadataBar, StateFeedback, formatPct } from "../components/DataStates";
import { MiniProgressMeter } from "../components/TelemetryVisuals";
import type { ReleaseListResponse } from "../types/api";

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

export function ReleasesPage({ useMock }: { useMock: boolean }) {
  const [issueId, setIssueId] = useState("ISS-001");
  const [hardwareModel, setHardwareModel] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [data, setData] = useState<ReleaseListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listReleases(
          {
            issue_id: issueId,
            hardware_model: hardwareModel,
            start_date: startDate,
            end_date: endDate,
          },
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
    [issueId, hardwareModel, startDate, endDate, useMock],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const resetFilters = () => {
    setIssueId("ISS-001");
    setHardwareModel("");
    setStartDate("");
    setEndDate("");
  };

  const fw240 = data?.items.find((r) => r.version === "fw-2.4.0");
  const fw231 = data?.items.find((r) => r.version === "fw-2.3.1");

  const deltaIssueRate =
    fw240 && fw231 && fw240.firmware_issue_rate !== null && fw231.firmware_issue_rate !== null
      ? fw240.firmware_issue_rate - fw231.firmware_issue_rate
      : null;

  return (
    <div className="page-stack">
      <MetadataBar meta={data} useMock={useMock} />

      <section className="card filter-bar" aria-label="固件版本筛选条件">
        <select aria-label="按问题筛选" value={issueId} onChange={(e) => setIssueId(e.target.value)}>
          {ISSUE_OPTIONS.map((id) => (
            <option key={id || "all"} value={id}>
              {id ? `问题：${id}` : "全部问题"}
            </option>
          ))}
        </select>
        <select aria-label="硬件型号筛选" value={hardwareModel} onChange={(e) => setHardwareModel(e.target.value)}>
          <option value="">全部型号</option>
          <option value="GW-400">GW-400</option>
          <option value="GW-420-Pro">GW-420-Pro</option>
          <option value="SN-210">SN-210</option>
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
        <>
          {fw240 && fw231 && (
            <section className="delta-compare-card">
              <article className="card kpi-card kpi-err">
                <div className="section-head" style={{ marginBottom: "4px" }}>
                  <h2 style={{ margin: 0 }}>风险版本：{fw240.version}</h2>
                  <span className="pill rel-degraded">{fw240.status}</span>
                </div>
                <div className="kpi-value">{formatPct(fw240.firmware_issue_rate)}</div>
                <MiniProgressMeter value={fw240.firmware_issue_rate} tone="err" />
                <p className="muted-note">
                  受影响 {fw240.affected_devices} / 部署 {fw240.deployed_device_count} 台 · 重连成功率{" "}
                  {formatPct(fw240.reconnect_rate)}
                </p>
              </article>

              <div className="delta-badge-center">
                <div>回归差值 Δ</div>
                <div style={{ fontSize: "16px", marginTop: "2px" }}>
                  {deltaIssueRate !== null ? `+${(deltaIssueRate * 100).toFixed(1)} pp` : "-"}
                </div>
                <div style={{ fontSize: "10.5px", fontWeight: 500, marginTop: "2px" }}>
                  版本升级故障率跃升
                </div>
              </div>

              <article className="card kpi-card kpi-ok">
                <div className="section-head" style={{ marginBottom: "4px" }}>
                  <h2 style={{ margin: 0 }}>稳定基线：{fw231.version}</h2>
                  <span className="pill rel-stable">{fw231.status}</span>
                </div>
                <div className="kpi-value">{formatPct(fw231.firmware_issue_rate)}</div>
                <MiniProgressMeter value={fw231.firmware_issue_rate} tone="ok" />
                <p className="muted-note">
                  受影响 {fw231.affected_devices} / 部署 {fw231.deployed_device_count} 台 · 重连成功率{" "}
                  {formatPct(fw231.reconnect_rate)}
                </p>
              </article>
            </section>
          )}

          <section className="card">
            <div className="section-head">
              <div>
                <h2>固件版本风险追踪 ({data.total})</h2>
                <span className="muted-note">部署设备数 &lt; 10 台自动标示小样本警示</span>
              </div>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>固件版本</th>
                    <th>适配型号</th>
                    <th>发布状态</th>
                    <th>发布日期</th>
                    <th>部署数</th>
                    <th>受影响设备</th>
                    <th>固件问题率</th>
                    <th>重连成功率</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((rel) => (
                    <tr key={rel.id}>
                      <td>
                        <code>{rel.version}</code>
                        {rel.low_sample_warning && (
                          <span className="pill warn-pill">小样本警示 (&lt;10 台)</span>
                        )}
                      </td>
                      <td>{rel.hardware_model_code}</td>
                      <td><span className={`pill rel-${rel.status}`}>{rel.status}</span></td>
                      <td className="mono-num">{rel.release_date}</td>
                      <td className="mono-num">{rel.deployed_device_count}</td>
                      <td className="mono-num">{rel.affected_devices}</td>
                      <td className="mono-num" style={{ minWidth: "130px" }}>
                        <div>{formatPct(rel.firmware_issue_rate)}</div>
                        <MiniProgressMeter
                          value={rel.firmware_issue_rate}
                          tone={
                            (rel.firmware_issue_rate ?? 0) > 0.3
                              ? "err"
                              : (rel.firmware_issue_rate ?? 0) > 0.1
                                ? "warn"
                                : "ok"
                          }
                        />
                      </td>
                      <td className="mono-num">{formatPct(rel.reconnect_rate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
