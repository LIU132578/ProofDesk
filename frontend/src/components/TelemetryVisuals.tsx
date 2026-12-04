import type { EvidenceType, IssueSummary } from "../types/api";

const EVIDENCE_DIMENSIONS: { key: EvidenceType; label: string }[] = [
  { key: "ticket", label: "工单" },
  { key: "telemetry", label: "遥测" },
  { key: "firmware_diff", label: "固件差异" },
  { key: "kb_article", label: "知识库/复现" },
];

export function EvidenceSegmentedBar({
  coverage,
  coveredTypes,
  compact = false,
}: {
  coverage: number;
  coveredTypes?: EvidenceType[];
  compact?: boolean;
}) {
  const filledCount = Math.max(0, Math.min(4, Math.round(coverage * 4)));
  const toneClass =
    coverage >= 0.75 ? "seg-ok" : coverage >= 0.5 ? "seg-warn" : "seg-err";

  return (
    <div className={`seg-meter ${compact ? "seg-meter-compact" : ""}`}>
      <div className="seg-track" aria-hidden="true">
        {EVIDENCE_DIMENSIONS.map((dim, idx) => {
          const isFilled = coveredTypes
            ? dim.key === "kb_article"
              ? coveredTypes.includes("kb_article") || coveredTypes.includes("lab_repro")
              : coveredTypes.includes(dim.key)
            : idx < filledCount;
          return (
            <span
              key={dim.key}
              className={`seg-cell ${isFilled ? toneClass : "seg-empty"}`}
              title={dim.label}
            />
          );
        })}
      </div>
      {!compact && (
        <div className="seg-legend">
          {EVIDENCE_DIMENSIONS.map((dim, idx) => {
            const isFilled = coveredTypes
              ? dim.key === "kb_article"
                ? coveredTypes.includes("kb_article") || coveredTypes.includes("lab_repro")
                : coveredTypes.includes(dim.key)
              : idx < filledCount;
            return (
              <span key={dim.key} className={`seg-tag ${isFilled ? "is-covered" : "is-missing"}`}>
                {isFilled ? "●" : "○"} {dim.label}
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function MiniProgressMeter({
  value,
  tone = "accent",
}: {
  value: number | null;
  tone?: "accent" | "ok" | "warn" | "err";
}) {
  const clamped = value === null ? 0 : Math.max(0, Math.min(1, value));
  return (
    <div className="mini-bar-track" aria-hidden="true">
      <div
        className={`mini-bar-fill tone-${tone}`}
        style={{ width: `${(clamped * 100).toFixed(1)}%` }}
      />
    </div>
  );
}

export function OverviewImpactChart({
  items,
  onOpenIssue,
}: {
  items: IssueSummary[];
  onOpenIssue: (issueId: string) => void;
}) {
  const maxDevices = Math.max(1, ...items.map((i) => i.metrics.affected_devices));

  return (
    <section className="card telemetry-chart-card" aria-label="问题簇影响分布图">
      <div className="section-head">
        <div>
          <h2>问题簇影响设备与证据覆盖分布</h2>
          <p className="muted-note">
            横向对比去重受影响设备数与 4 维证据覆盖度，点击条目直达调查队列
          </p>
        </div>
        <div className="chart-legend-inline">
          <span className="legend-dot dot-critical" /> Critical
          <span className="legend-dot dot-high" /> High
          <span className="legend-dot dot-medium" /> Medium
          <span className="legend-dot dot-low" /> Low
        </div>
      </div>

      <div className="chart-rows">
        {items.slice(0, 6).map((item) => {
          const widthPct = Math.max(6, (item.metrics.affected_devices / maxDevices) * 100);
          return (
            <button
              key={item.id}
              type="button"
              className="chart-row-btn"
              onClick={() => onOpenIssue(item.id)}
            >
              <div className="chart-row-id">
                <code>{item.id}</code>
                <span className="chart-row-model">{item.hardware_model_code}</span>
              </div>
              <div className="chart-bar-wrap">
                <svg
                  className="chart-svg-bar"
                  viewBox="0 0 100 10"
                  preserveAspectRatio="none"
                  aria-hidden="true"
                >
                  <rect x="0" y="1" width="100" height="8" rx="4" className="svg-bar-bg" />
                  <rect
                    x="0"
                    y="1"
                    width={widthPct}
                    height="8"
                    rx="4"
                    className={`svg-bar-fg bar-${item.severity}`}
                  />
                </svg>
              </div>
              <div className="chart-row-nums">
                <strong>{item.metrics.affected_devices} 台</strong>
                <span className="muted-note">{item.metrics.affected_customers} 客户</span>
              </div>
              <div className="chart-row-cov">
                <EvidenceSegmentedBar coverage={item.metrics.evidence_coverage} compact />
                <span className="mono-num">
                  {(item.metrics.evidence_coverage * 100).toFixed(0)}%
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
