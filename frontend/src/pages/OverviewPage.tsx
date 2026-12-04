import { useCallback, useEffect, useState } from "react";
import { listIssues } from "../api/client";
import {
  MetadataBar,
  StateFeedback,
  evidenceStatusLabel,
  formatPct,
  severityLabel,
} from "../components/DataStates";
import {
  EvidenceSegmentedBar,
  MiniProgressMeter,
  OverviewImpactChart,
} from "../components/TelemetryVisuals";
import type { IssueListResponse } from "../types/api";

export function OverviewPage({
  useMock,
  onOpenIssue,
}: {
  useMock: boolean;
  onOpenIssue: (issueId: string) => void;
}) {
  const [data, setData] = useState<IssueListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listIssues({}, { useMock, signal });
        setData(res);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err);
      } finally {
        setLoading(false);
      }
    },
    [useMock],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const flagship = data?.items.find((i) => i.id === "ISS-001") ?? data?.items[0] ?? null;
  const criticalOrHigh =
    data?.items.filter((i) => i.severity === "critical" || i.severity === "high").length ?? 0;
  const incompleteEvidenceCount =
    data?.items.filter((i) => i.evidence_status !== "sufficient").length ?? 0;

  const customerRatio = flagship
    ? flagship.metrics.affected_customers / Math.max(1, flagship.metrics.total_active_customers)
    : 0;

  return (
    <div className="page-stack">
      <MetadataBar meta={data} useMock={useMock} />

      <StateFeedback
        loading={loading}
        error={error}
        empty={!loading && !error && data !== null && data.items.length === 0}
        onRetry={() => void load()}
      />

      {!loading && !error && data && data.items.length > 0 && (
        <>
          <section className="kpi-grid" aria-label="确定性核心指标">
            <article className="card kpi-card kpi-accent">
              <div className="kpi-label">活跃问题簇总数</div>
              <div className="kpi-value">{data.total}</div>
              <MiniProgressMeter value={criticalOrHigh / Math.max(1, data.total)} tone="warn" />
              <div className="kpi-sub">含严重/高优先级 {criticalOrHigh} 项</div>
            </article>

            <article className="card kpi-card kpi-err">
              <div className="kpi-label">重点问题（{flagship?.id ?? "-"}）影响客户</div>
              <div className="kpi-value">
                {flagship
                  ? `${flagship.metrics.affected_customers} / ${flagship.metrics.total_active_customers}`
                  : "-"}
              </div>
              <MiniProgressMeter value={customerRatio} tone="err" />
              <div className="kpi-sub">按客户去重口径（{data.metric_version}）</div>
            </article>

            <article className="card kpi-card kpi-ok">
              <div className="kpi-label">重点问题影响设备与重连率</div>
              <div className="kpi-value">
                {flagship ? `${flagship.metrics.affected_devices} 台` : "-"}
              </div>
              <MiniProgressMeter
                value={flagship?.metrics.reconnect_rate ?? null}
                tone={(flagship?.metrics.reconnect_rate ?? 1) < 0.85 ? "warn" : "ok"}
              />
              <div className="kpi-sub">
                重连成功率：{flagship ? formatPct(flagship.metrics.reconnect_rate) : "-"}
              </div>
            </article>

            <article className="card kpi-card kpi-warn">
              <div className="kpi-label">部分或缺失证据问题</div>
              <div className="kpi-value">{incompleteEvidenceCount}</div>
              <MiniProgressMeter
                value={incompleteEvidenceCount / Math.max(1, data.total)}
                tone="warn"
              />
              <div className="kpi-sub">需补采日志或实验复现方可定性</div>
            </article>
          </section>

          <OverviewImpactChart items={data.items} onOpenIssue={onOpenIssue} />

          <section className="card">
            <div className="section-head">
              <div>
                <h2>问题优先级总览</h2>
                <span className="muted-note">点击任意问题编号直达队列、证据链与人工确认流</span>
              </div>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>编号</th>
                    <th>问题标题</th>
                    <th>严重度</th>
                    <th>疑似版本</th>
                    <th>影响客户 / 设备</th>
                    <th>重连成功率</th>
                    <th>证据完整度 (4 维)</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <button
                          type="button"
                          className="link-btn"
                          onClick={() => onOpenIssue(item.id)}
                        >
                          {item.id}
                        </button>
                      </td>
                      <td>
                        <div className="cell-title">{item.title}</div>
                        <div className="cell-sub">{item.hardware_model_code}</div>
                      </td>
                      <td>
                        <span className={`pill sev-${item.severity}`}>
                          {severityLabel(item.severity)}
                        </span>
                      </td>
                      <td>
                        <code>{item.suspected_firmware_version ?? "未定位"}</code>
                      </td>
                      <td className="mono-num">
                        {item.metrics.affected_customers} 客户 / {item.metrics.affected_devices} 设备
                      </td>
                      <td className="mono-num">{formatPct(item.metrics.reconnect_rate)}</td>
                      <td>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                          <EvidenceSegmentedBar coverage={item.metrics.evidence_coverage} compact />
                          <span className={`pill ev-${item.evidence_status}`}>
                            {evidenceStatusLabel(item.evidence_status)} (
                            {(item.metrics.evidence_coverage * 100).toFixed(0)}%)
                          </span>
                        </div>
                      </td>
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
