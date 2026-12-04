import { useCallback, useEffect, useState } from "react";
import { getSystemUsageSummary, listAuditLogs } from "../api/client";
import { formatTimestamp } from "./DataStates";
import type { AuditLogItem, DemoRole, SystemUsageSummaryResponse } from "../types/api";

export function SystemGovernanceDrawer({
  open,
  onClose,
  useMock,
  activeRole,
  activeActor,
}: {
  open: boolean;
  onClose: () => void;
  useMock: boolean;
  activeRole: DemoRole;
  activeActor: string;
}) {
  const [usage, setUsage] = useState<SystemUsageSummaryResponse | null>(null);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [totalLogs, setTotalLogs] = useState<number>(0);
  const [eventFilter, setEventFilter] = useState<string>("");
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadGovernanceData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [usageRes, logsRes] = await Promise.all([
        getSystemUsageSummary({ useMock }),
        listAuditLogs(
          {
            event_type: eventFilter || undefined,
            actor_role: roleFilter || undefined,
            limit: 30,
          },
          { useMock },
        ),
      ]);
      setUsage(usageRes);
      setLogs(logsRes.items);
      setTotalLogs(logsRes.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载审计与成本监控失败");
    } finally {
      setLoading(false);
    }
  }, [useMock, eventFilter, roleFilter]);

  useEffect(() => {
    if (open) {
      void loadGovernanceData();
    }
  }, [open, loadGovernanceData]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="安全审计与成本监控">
      <div className="modal-card governance-modal" data-testid="governance-drawer">
        <div className="section-head">
          <div>
            <h2 style={{ margin: 0, fontSize: "18px" }}>安全审计、限流策略与 Token 成本监控 (M7a)</h2>
            <p className="cell-sub" style={{ margin: "4px 0 0" }}>
              当前演示身份：<strong>{activeActor}</strong>（<code>{activeRole}</code>） · 所有日志与载荷已自动脱敏
            </p>
          </div>
          <div style={{ display: "flex", gap: "8px" }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => void loadGovernanceData()}
              disabled={loading}
            >
              {loading ? "刷新中..." : "刷新统计"}
            </button>
            <button type="button" className="secondary-btn" onClick={onClose}>
              关闭
            </button>
          </div>
        </div>

        {error && (
          <div className="banner-warn" style={{ marginBottom: "12px" }}>
            {error}
          </div>
        )}

        {usage && (
          <>
            <div className="kpi-grid" style={{ marginBottom: "16px" }}>
              <div className="card kpi-card">
                <div className="kpi-label">受限调查调用 / Token 消耗</div>
                <div className="kpi-value">{usage.investigations.total_tokens.toLocaleString()}</div>
                <div className="kpi-sub">
                  共 {usage.investigations.total_runs} 次（Live {usage.investigations.live_runs} / Mock{" "}
                  {usage.investigations.mock_runs}）· 均耗时 {usage.investigations.avg_latency_ms} ms
                </div>
              </div>
              <div className="card kpi-card">
                <div className="kpi-label">Live Token 预估成本 (USD)</div>
                <div className="kpi-value">
                  ${usage.investigations.estimated_live_cost_usd.toFixed(5)}
                </div>
                <div className="kpi-sub">
                  Live Tokens: {usage.investigations.live_tokens.toLocaleString()} · 单价 $
                  {usage.investigations.cost_per_1m_tokens_usd}/1M
                </div>
              </div>
              <div className="card kpi-card">
                <div className="kpi-label">白名单工具执行与拦截</div>
                <div className="kpi-value">
                  {usage.tools.success_steps} / {usage.tools.total_steps}
                </div>
                <div className="kpi-sub">
                  超时 {usage.tools.timeout_steps} · 重复拦截 {usage.tools.blocked_duplicate_steps} · 越权拦截{" "}
                  {usage.tools.blocked_unregistered_steps}
                </div>
              </div>
              <div className="card kpi-card">
                <div className="kpi-label">安全限流与密钥隔离状态</div>
                <div className="kpi-value">
                  {usage.security_policy.rate_limit_enabled ? "限流开启" : "限流关闭"}
                </div>
                <div className="kpi-sub">
                  Agent {usage.security_policy.rate_limit_agent_per_minute}/min · 工具超时{" "}
                  {usage.security_policy.tool_timeout_seconds}s · Key已配置:{" "}
                  {usage.security_policy.api_key_configured ? "是(已隐藏)" : "否(Mock)"}
                </div>
              </div>
            </div>

            <div className="card" style={{ padding: "12px", marginBottom: "14px" }}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center" }}>
                <strong style={{ fontSize: "13px" }}>审计日志筛选（共 {totalLogs} 条）：</strong>
                <select
                  aria-label="按事件类型筛选审计日志"
                  value={eventFilter}
                  onChange={(e) => setEventFilter(e.target.value)}
                >
                  <option value="">全部事件类型</option>
                  <option value="investigation_run">investigation_run (受限调查)</option>
                  <option value="tool_guard_triggered">tool_guard_triggered (工具越权/超时拦截)</option>
                  <option value="action_decision">action_decision (人工行动审批)</option>
                  <option value="summary_draft">summary_draft (摘要草稿生成)</option>
                  <option value="evaluation_run">evaluation_run (黄金集评测)</option>
                  <option value="human_review">human_review (人工双人复核)</option>
                  <option value="review_adjudication">review_adjudication (分歧裁决)</option>
                </select>
                <select
                  aria-label="按操作角色筛选审计日志"
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                >
                  <option value="">全部角色</option>
                  <option value="support_engineer">support_engineer</option>
                  <option value="product_manager">product_manager</option>
                  <option value="reviewer">reviewer</option>
                </select>
              </div>
            </div>

            <div className="table-wrap" style={{ maxHeight: "320px", overflowY: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>时间</th>
                    <th>事件类型</th>
                    <th>操作人 / 角色</th>
                    <th>资源</th>
                    <th>脱敏审计载荷</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.length === 0 ? (
                    <tr>
                      <td colSpan={5} style={{ textAlign: "center", color: "var(--text-muted)" }}>
                        当前筛选条件下暂无审计记录
                      </td>
                    </tr>
                  ) : (
                    logs.map((log) => (
                      <tr key={log.id}>
                        <td>{formatTimestamp(log.created_at)}</td>
                        <td>
                          <code>{log.event_type}</code>
                        </td>
                        <td>
                          <div>{log.actor}</div>
                          <span className="pill">{log.actor_role}</span>
                        </td>
                        <td>
                          <code>
                            {log.resource_type}:{log.resource_id}
                          </code>
                        </td>
                        <td>
                          <code style={{ fontSize: "11px", wordBreak: "break-all" }}>
                            {JSON.stringify(log.payload_json)}
                          </code>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
