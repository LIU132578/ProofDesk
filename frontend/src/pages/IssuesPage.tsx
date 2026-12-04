import { useCallback, useEffect, useState } from "react";
import {
  ApiClientError,
  createIssueSummaryDraft,
  decideIssueAction,
  getIssueDetail,
  listIssueEvidence,
  listIssues,
} from "../api/client";
import {
  MetadataBar,
  StateFeedback,
  evidenceStatusLabel,
  formatPct,
  formatTimestamp,
  severityLabel,
} from "../components/DataStates";
import { EvidenceSegmentedBar } from "../components/TelemetryVisuals";
import type {
  ActionRecommendation,
  EvidenceListResponse,
  EvidenceType,
  IssueDetailResponse,
  IssueEvidence,
  IssueListResponse,
  IssueStatus,
  Severity,
  SummaryDraftResponse,
} from "../types/api";

export function IssuesPage({
  useMock,
  selectedIssueId,
  onSelectIssue,
}: {
  useMock: boolean;
  selectedIssueId: string | null;
  onSelectIssue: (issueId: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [statusFilter, setStatusFilter] = useState<IssueStatus | "">("");
  const [hardwareModel, setHardwareModel] = useState("");
  const [firmwareVersion, setFirmwareVersion] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [listData, setListData] = useState<IssueListResponse | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<unknown>(null);

  const [detailData, setDetailData] = useState<IssueDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<unknown>(null);

  const [evidenceFilter, setEvidenceFilter] = useState<EvidenceType | "">("");
  const [evidenceState, setEvidenceState] = useState<EvidenceListResponse | null>(null);
  const [inspectedEvidence, setInspectedEvidence] = useState<IssueEvidence | null>(null);

  const [actor, setActor] = useState("张工（技术支持）");
  const [decisionReason, setDecisionReason] = useState("");
  const [highRiskPendingAction, setHighRiskPendingAction] = useState<ActionRecommendation | null>(null);
  const [secondConfirmedChecked, setSecondConfirmedChecked] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionFeedback, setActionFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const [draftResult, setDraftResult] = useState<SummaryDraftResponse | null>(null);
  const [draftBusy, setDraftBusy] = useState(false);

  const loadList = useCallback(
    async (signal?: AbortSignal) => {
      setListLoading(true);
      setListError(null);
      try {
        const res = await listIssues(
          {
            search,
            severity,
            status: statusFilter,
            hardware_model: hardwareModel,
            firmware_version: firmwareVersion,
            start_date: startDate,
            end_date: endDate,
          },
          { useMock, signal },
        );
        setListData(res);
        if (
          res.items.length > 0 &&
          (!selectedIssueId || !res.items.some((i) => i.id === selectedIssueId))
        ) {
          onSelectIssue(res.items[0].id);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setListError(err);
      } finally {
        setListLoading(false);
      }
    },
    [
      search,
      severity,
      statusFilter,
      hardwareModel,
      firmwareVersion,
      startDate,
      endDate,
      useMock,
      selectedIssueId,
      onSelectIssue,
    ],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    void loadList(ctrl.signal);
    return () => ctrl.abort();
  }, [loadList]);

  const loadDetail = useCallback(
    async (issueId: string, signal?: AbortSignal) => {
      setDetailLoading(true);
      setDetailError(null);
      try {
        const [detailRes, evRes] = await Promise.all([
          getIssueDetail(issueId, { start_date: startDate, end_date: endDate }, { useMock, signal }),
          listIssueEvidence(issueId, evidenceFilter, { useMock, signal }),
        ]);
        setDetailData(detailRes);
        setEvidenceState(evRes);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setDetailError(err);
      } finally {
        setDetailLoading(false);
      }
    },
    [startDate, endDate, evidenceFilter, useMock],
  );

  useEffect(() => {
    setInspectedEvidence(null);
    setHighRiskPendingAction(null);
    setSecondConfirmedChecked(false);
    setActionFeedback(null);
    setDraftResult(null);
    if (!selectedIssueId) {
      setDetailData(null);
      setEvidenceState(null);
      return;
    }
    const ctrl = new AbortController();
    void loadDetail(selectedIssueId, ctrl.signal);
    return () => ctrl.abort();
  }, [selectedIssueId, loadDetail]);

  const resetFilters = () => {
    setSearch("");
    setSeverity("");
    setStatusFilter("");
    setHardwareModel("");
    setFirmwareVersion("");
    setStartDate("");
    setEndDate("");
  };

  const submitDecision = async (
    action: ActionRecommendation,
    decision: "accepted" | "rejected" | "needs_more_evidence",
    secondConfirmed: boolean,
  ) => {
    if (!selectedIssueId) return;
    const trimmedReason = decisionReason.trim();
    if (trimmedReason.length < 5) {
      setActionFeedback({ kind: "err", text: "请填写至少 5 个字的决策理由后再提交。" });
      return;
    }
    if (!actor.trim()) {
      setActionFeedback({ kind: "err", text: "请填写决策操作人。" });
      return;
    }

    setActionBusy(true);
    setActionFeedback(null);
    try {
      const updated = await decideIssueAction(
        selectedIssueId,
        action.id,
        {
          decision,
          actor: actor.trim(),
          reason: trimmedReason,
          second_confirmed: secondConfirmed,
        },
        { useMock },
      );
      setHighRiskPendingAction(null);
      setSecondConfirmedChecked(false);
      setDecisionReason("");
      setActionFeedback({
        kind: "ok",
        text: `已保存 ${updated.id} 决定：${updated.status}（操作人：${updated.decided_by}）`,
      });
      await Promise.all([loadDetail(selectedIssueId), loadList()]);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? `拦截 (HTTP ${err.status} / ${err.code})：${err.message}`
          : err instanceof Error
            ? err.message
            : "提交决策失败";
      setActionFeedback({ kind: "err", text: msg });
    } finally {
      setActionBusy(false);
    }
  };

  const handleActionClick = (
    action: ActionRecommendation,
    decision: "accepted" | "rejected" | "needs_more_evidence",
  ) => {
    if (decision === "accepted" && action.risk_level === "high") {
      setHighRiskPendingAction(action);
      setSecondConfirmedChecked(false);
      setActionFeedback(null);
      return;
    }
    void submitDecision(action, decision, false);
  };

  const handleGenerateDraft = async () => {
    if (!selectedIssueId) return;
    setDraftBusy(true);
    setActionFeedback(null);
    try {
      const draft = await createIssueSummaryDraft(selectedIssueId, { useMock });
      setDraftResult(draft);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? `生成草稿失败 (${err.code})：${err.message}`
          : "生成草稿失败";
      setActionFeedback({ kind: "err", text: msg });
    } finally {
      setDraftBusy(false);
    }
  };

  const visibleEvidences = evidenceState?.items ?? detailData?.evidences ?? [];

  return (
    <div className="page-stack">
      <MetadataBar meta={listData} useMock={useMock} />

      <section className="card filter-bar" aria-label="问题筛选条件">
        <input
          type="search"
          aria-label="搜索问题"
          placeholder="搜索编号、标题或症状（如 ISS-001 / 断连）"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          aria-label="严重度筛选"
          value={severity}
          onChange={(e) => setSeverity(e.target.value as Severity | "")}
        >
          <option value="">全部严重度</option>
          <option value="critical">critical</option>
          <option value="high">high</option>
          <option value="medium">medium</option>
          <option value="low">low</option>
        </select>
        <select
          aria-label="状态筛选"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as IssueStatus | "")}
        >
          <option value="">全部状态</option>
          <option value="open">open</option>
          <option value="investigating">investigating</option>
          <option value="needs_more_evidence">needs_more_evidence</option>
          <option value="mitigated">mitigated</option>
          <option value="resolved">resolved</option>
        </select>
        <select
          aria-label="硬件型号筛选"
          value={hardwareModel}
          onChange={(e) => setHardwareModel(e.target.value)}
        >
          <option value="">全部型号</option>
          <option value="GW-400">GW-400</option>
          <option value="GW-420-Pro">GW-420-Pro</option>
          <option value="SN-210">SN-210</option>
        </select>
        <select
          aria-label="固件版本筛选"
          value={firmwareVersion}
          onChange={(e) => setFirmwareVersion(e.target.value)}
        >
          <option value="">全部固件</option>
          <option value="fw-2.4.0">fw-2.4.0</option>
          <option value="fw-2.3.1">fw-2.3.1</option>
          <option value="fw-2.3.0">fw-2.3.0</option>
          <option value="fw-2.2.8">fw-2.2.8</option>
          <option value="fw-2.4.1-rc1">fw-2.4.1-rc1</option>
        </select>
        <input
          type="date"
          aria-label="开始日期"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
        />
        <input
          type="date"
          aria-label="结束日期"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
        />
        <button type="button" className="refresh-btn" onClick={resetFilters}>
          重置
        </button>
      </section>

      <StateFeedback
        loading={listLoading}
        error={listError}
        empty={!listLoading && !listError && listData !== null && listData.items.length === 0}
        onRetry={() => void loadList()}
        onResetFilters={resetFilters}
      />

      {!listLoading && !listError && listData && listData.items.length > 0 && (
        <div className="split-layout">
          <section className="card">
            <h2>问题队列 ({listData.total})</h2>
            <div className="issue-cards">
              {listData.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`issue-card-btn ${item.id === selectedIssueId ? "is-selected" : ""}`}
                  onClick={() => onSelectIssue(item.id)}
                >
                  <div className="issue-card-top">
                    <strong>{item.id}</strong>
                    <span className={`pill sev-${item.severity}`}>{item.severity}</span>
                  </div>
                  <div className="issue-card-title">{item.title}</div>
                  <div className="issue-card-meta">
                    <span>{item.metrics.affected_customers} 客户</span>
                    <span>{item.metrics.affected_devices} 设备</span>
                    <span className={`pill ev-${item.evidence_status}`}>
                      {evidenceStatusLabel(item.evidence_status)}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </section>

          <section className="card">
            <h2>问题详情、证据追溯与人工行动</h2>
            <StateFeedback
              loading={detailLoading}
              error={detailError}
              onRetry={() => selectedIssueId && void loadDetail(selectedIssueId)}
            />
            {!detailLoading && !detailError && detailData && (
              <div className="detail-body">
                <div className="detail-header">
                  <div>
                    <span className={`pill sev-${detailData.issue.severity}`}>
                      {severityLabel(detailData.issue.severity)}
                    </span>
                    <span className={`pill ev-${detailData.issue.evidence_status}`}>
                      {evidenceStatusLabel(detailData.issue.evidence_status)} (
                      {(detailData.issue.metrics.evidence_coverage * 100).toFixed(0)}%)
                    </span>
                    <span className="pill">状态：{detailData.issue.status}</span>
                  </div>
                  <h3>
                    {detailData.issue.id}：{detailData.issue.title}
                  </h3>
                  <p>{detailData.summary}</p>
                </div>

                <dl className="kv-list">
                  <div>
                    <dt>受影响客户 / 总客户</dt>
                    <dd>
                      {detailData.issue.metrics.affected_customers} /{" "}
                      {detailData.issue.metrics.total_active_customers}
                    </dd>
                  </div>
                  <div>
                    <dt>受影响设备 / 总设备</dt>
                    <dd>
                      {detailData.issue.metrics.affected_devices} /{" "}
                      {detailData.issue.metrics.total_deployed_devices}
                    </dd>
                  </div>
                  <div>
                    <dt>重连成功率</dt>
                    <dd>{formatPct(detailData.issue.metrics.reconnect_rate)}</dd>
                  </div>
                  <div>
                    <dt>疑似固件版本故障率</dt>
                    <dd>
                      {detailData.issue.suspected_firmware_version ?? "未指定"}:{" "}
                      {formatPct(detailData.issue.metrics.firmware_issue_rate)}
                    </dd>
                  </div>
                </dl>

                <div className="evidence-item">
                  <div className="evidence-top">
                    <strong>四维证据覆盖率 (D1–D4 门禁进度)</strong>
                    <span className="mono-num">
                      {(detailData.issue.metrics.evidence_coverage * 100).toFixed(0)}%
                    </span>
                  </div>
                  <EvidenceSegmentedBar
                    coverage={detailData.issue.metrics.evidence_coverage}
                    coveredTypes={visibleEvidences.map((ev) => ev.evidence_type)}
                  />
                </div>

                {evidenceState && evidenceState.missing_dimensions.length > 0 && (
                  <div className="warn-banner">
                    证据覆盖率 {(evidenceState.evidence_coverage * 100).toFixed(0)}%，缺失维度：{" "}
                    <code>{evidenceState.missing_dimensions.join(", ")}</code>
                    （禁止在证据不足时直接采纳定性或高风险对外行动）。
                  </div>
                )}

                <div>
                  <div className="section-head">
                    <h4>关联可解析证据 ({visibleEvidences.length})</h4>
                    <select
                      aria-label="证据类型筛选"
                      value={evidenceFilter}
                      onChange={(e) => setEvidenceFilter(e.target.value as EvidenceType | "")}
                    >
                      <option value="">全部证据类型</option>
                      <option value="ticket">ticket</option>
                      <option value="telemetry">telemetry</option>
                      <option value="firmware_diff">firmware_diff</option>
                      <option value="kb_article">kb_article</option>
                      <option value="lab_repro">lab_repro</option>
                    </select>
                  </div>

                  {visibleEvidences.length === 0 ? (
                    <p className="muted-note">当前筛选条件下暂无证据记录。</p>
                  ) : (
                    <ul className="evidence-list">
                      {visibleEvidences.map((ev) => (
                        <li key={ev.id} className="evidence-item">
                          <div className="evidence-top">
                            <button
                              type="button"
                              className="link-btn"
                              onClick={() =>
                                setInspectedEvidence((prev) => (prev?.id === ev.id ? null : ev))
                              }
                            >
                              {ev.source_ref}（查看来源）
                            </button>
                            <span className="pill">
                              {ev.evidence_type} / {ev.strength}
                            </span>
                          </div>
                          <div className="evidence-title">
                            [{ev.id}] {ev.title}
                          </div>
                          <p className="evidence-excerpt">{ev.excerpt}</p>
                          <div className="muted-note">核验时间：{formatTimestamp(ev.verified_at)}</div>

                          {inspectedEvidence?.id === ev.id && (
                            <pre className="source-preview" data-testid="source-ref-preview">
                              {JSON.stringify(ev.metadata_json, null, 2)}
                            </pre>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="actions-section">
                  <div className="section-head">
                    <h4>行动建议与人工审批 ({detailData.actions.length})</h4>
                    <button
                      type="button"
                      className="refresh-btn"
                      disabled={draftBusy}
                      onClick={() => void handleGenerateDraft()}
                    >
                      {draftBusy ? "生成中..." : "生成调查摘要草稿"}
                    </button>
                  </div>

                  <div className="decision-inputs">
                    <input
                      type="text"
                      aria-label="决策操作人"
                      placeholder="决策人姓名"
                      value={actor}
                      onChange={(e) => setActor(e.target.value)}
                    />
                    <input
                      type="text"
                      aria-label="决策理由"
                      placeholder="填写确认/拒绝/补采理由（至少 5 个字）"
                      value={decisionReason}
                      onChange={(e) => setDecisionReason(e.target.value)}
                    />
                  </div>

                  {actionFeedback && (
                    <div
                      className={actionFeedback.kind === "err" ? "error-banner" : "ok-banner"}
                      role="status"
                    >
                      {actionFeedback.text}
                    </div>
                  )}

                  {highRiskPendingAction && (
                    <div className="high-risk-modal" role="dialog" aria-label="高风险行动二次确认">
                      <strong>高风险行动二次确认：{highRiskPendingAction.title}</strong>
                      <p>
                        操作类型：<code>{highRiskPendingAction.action_type}</code> · 关联证据：{" "}
                        {highRiskPendingAction.required_evidence_ids.join(", ") || "无"}
                      </p>
                      <label className="confirm-check">
                        <input
                          type="checkbox"
                          checked={secondConfirmedChecked}
                          onChange={(e) => setSecondConfirmedChecked(e.target.checked)}
                        />
                        <span>
                          我已核对原始证据，知晓系统不会自动外发通知或自动回滚设备，确认记录本次人工审批。
                        </span>
                      </label>
                      <div className="action-btn-row">
                        <button
                          type="button"
                          className="danger-btn"
                          disabled={!secondConfirmedChecked || actionBusy}
                          onClick={() => void submitDecision(highRiskPendingAction, "accepted", true)}
                        >
                          提交高风险二次确认
                        </button>
                        <button
                          type="button"
                          className="refresh-btn"
                          onClick={() => setHighRiskPendingAction(null)}
                        >
                          取消
                        </button>
                      </div>
                    </div>
                  )}

                  <ul className="evidence-list">
                    {detailData.actions.map((act) => (
                      <li key={act.id} className="evidence-item">
                        <div className="evidence-top">
                          <strong>
                            [{act.id}] {act.title}
                          </strong>
                          <span>
                            <span className={`pill risk-${act.risk_level}`}>风险：{act.risk_level}</span>
                            <span className="pill">状态：{act.status}</span>
                          </span>
                        </div>
                        <p className="evidence-excerpt">{act.description}</p>
                        <div className="muted-note">
                          关联证据：{act.required_evidence_ids.length > 0 ? act.required_evidence_ids.join(", ") : "无（将被禁止确认）"}
                        </div>
                        {act.decided_by && (
                          <div className="muted-note">
                            最新审批：{act.decided_by} 于 {act.decided_at ? formatTimestamp(act.decided_at) : "-"} · 理由：{act.decision_reason}
                            {act.second_confirmed ? "（已二次确认）" : ""}
                          </div>
                        )}
                        <div className="action-btn-row">
                          <button
                            type="button"
                            className="refresh-btn"
                            disabled={actionBusy}
                            onClick={() => handleActionClick(act, "accepted")}
                          >
                            {act.risk_level === "high" ? "审批通过 (需二次确认)" : "确认采纳"}
                          </button>
                          <button
                            type="button"
                            className="refresh-btn"
                            disabled={actionBusy}
                            onClick={() => handleActionClick(act, "rejected")}
                          >
                            拒绝并留痕
                          </button>
                          <button
                            type="button"
                            className="refresh-btn"
                            disabled={actionBusy}
                            onClick={() => handleActionClick(act, "needs_more_evidence")}
                          >
                            需要更多证据
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>

                {draftResult && (
                  <div className="card draft-box" data-testid="summary-draft-box">
                    <div className="section-head">
                      <h4>调查摘要草稿</h4>
                      <span className="pill ev-sufficient">
                        仅保存本地草稿（auto_submitted = {String(draftResult.auto_submitted)}）
                      </span>
                    </div>
                    <pre className="source-preview">{draftResult.draft_text}</pre>
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
