import { ApiClientError } from "../api/client";
import type { EvidenceStatus, MetricMetadata, Severity } from "../types/api";

export function formatPct(val: number | null, digits = 1): string {
  if (val === null || Number.isNaN(val)) {
    return "样本不足 (null)";
  }
  return `${(val * 100).toFixed(digits)}%`;
}

export function formatTimestamp(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

export function severityLabel(severity: Severity): string {
  const map: Record<Severity, string> = {
    critical: "严重 (Critical)",
    high: "高 (High)",
    medium: "中 (Medium)",
    low: "低 (Low)",
  };
  return map[severity];
}

export function evidenceStatusLabel(status: EvidenceStatus): string {
  const map: Record<EvidenceStatus, string> = {
    sufficient: "证据充分",
    partial: "部分证据",
    insufficient: "证据不足",
  };
  return map[status];
}

export function MetadataBar({
  meta,
  useMock,
}: {
  meta: MetricMetadata | null;
  useMock: boolean;
}) {
  if (!meta) return null;
  return (
    <div className="meta-bar" data-testid="metric-metadata-bar">
      <span>
        <strong>统计窗口：</strong>
        {meta.time_window.start_date} ~ {meta.time_window.end_date}
      </span>
      <span>
        <strong>数据新鲜度：</strong>
        {formatTimestamp(meta.data_freshness)}
      </span>
      <span>
        <strong>指标口径版本：</strong>
        <code>{meta.metric_version}</code>
      </span>
      <span className={`source-badge ${useMock ? "is-mock" : "is-live"}`}>
        {useMock ? "演示 Mock 模式" : "实时后端 API"}
      </span>
    </div>
  );
}

function diagnoseHint(status: number): string {
  if (status === 403) return "排查提示 (403)：检查请求角色头部 (X-Demo-Role) 与接口权限策略。";
  if (status === 404) return "排查提示 (404)：确认请求的问题编号或路由路径是否存在。";
  if (status >= 500) return "排查提示 (500)：查看 FastAPI 后端日志 traceback 与 PostgreSQL 连接状态。";
  return "排查提示：检查后端服务是否运行在 8000 端口，以及浏览器 Network / CORS 状态。";
}

export function StateFeedback({
  loading,
  error,
  empty,
  emptyMessage = "当前筛选条件下无匹配数据。",
  onRetry,
  onResetFilters,
}: {
  loading: boolean;
  error: unknown;
  empty?: boolean;
  emptyMessage?: string;
  onRetry?: () => void;
  onResetFilters?: () => void;
}) {
  if (loading) {
    return (
      <div className="card state-card" role="status">
        正在从后端加载确定性数据...
      </div>
    );
  }

  if (error) {
    const apiErr = error instanceof ApiClientError ? error : null;
    const status = apiErr?.status ?? 0;
    const code = apiErr?.code ?? "UNKNOWN_ERROR";
    const message = error instanceof Error ? error.message : "请求发生未知错误";

    return (
      <div className="card state-card state-error" role="alert">
        <div className="state-title">
          请求失败 {status > 0 ? `(HTTP ${status} / ${code})` : `(${code})`}
        </div>
        <p>{message}</p>
        <p className="state-hint">{diagnoseHint(status)}</p>
        {onRetry && (
          <button type="button" className="refresh-btn" onClick={onRetry}>
            重试加载
          </button>
        )}
      </div>
    );
  }

  if (empty) {
    return (
      <div className="card state-card state-empty">
        <div className="state-title">暂无数据</div>
        <p>{emptyMessage}</p>
        {onResetFilters && (
          <button type="button" className="refresh-btn" onClick={onResetFilters}>
            重置筛选条件
          </button>
        )}
      </div>
    );
  }

  return null;
}
