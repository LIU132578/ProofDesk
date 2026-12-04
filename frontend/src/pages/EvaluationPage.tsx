import { useCallback, useEffect, useState } from "react";
import {
  ApiClientError,
  adjudicateCaseReview,
  createEvaluationRun,
  getEvaluationRunDetail,
  listEvaluationRuns,
  submitHumanReview,
} from "../api/client";
import { formatTimestamp, StateFeedback } from "../components/DataStates";
import { MiniProgressMeter } from "../components/TelemetryVisuals";
import type {
  DemoRole,
  EvaluationCaseResultItem,
  EvaluationRunDetail,
  EvaluationRunSummary,
  ReviewRole,
  ReviewVerdict,
} from "../types/api";

export function EvaluationPage({
  useMock,
  activeRole = "reviewer",
  onSwitchRole,
}: {
  useMock: boolean;
  activeRole?: DemoRole;
  onSwitchRole?: (role: DemoRole) => void;
}) {
  const [runs, setRuns] = useState<EvaluationRunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [baselineRunId, setBaselineRunId] = useState<string>("");
  const [detail, setDetail] = useState<EvaluationRunDetail | null>(null);
  const [selectedCase, setSelectedCase] = useState<EvaluationCaseResultItem | null>(null);

  const [mode, setMode] = useState<"mock" | "live">("mock");
  const [promptVersion, setPromptVersion] = useState("v1.0.0");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<unknown>(null);

  // Dual human review form state
  const [reviewRole, setReviewRole] = useState<ReviewRole>("domain_reviewer");
  const [reviewerName, setReviewerName] = useState("陈工（领域复核）");
  const [reviewVerdict, setReviewVerdict] = useState<ReviewVerdict>("pass");
  const [reviewRationale, setReviewRationale] = useState("");

  // Disagreement adjudication form state
  const [adjudicator, setAdjudicator] = useState("质量负责人");
  const [finalVerdict, setFinalVerdict] = useState<ReviewVerdict>("pass");
  const [adjudicationReason, setAdjudicationReason] = useState("");
  const [reviewFeedback, setReviewFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(
    null,
  );

  const loadRuns = useCallback(
    async (preferRunId?: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listEvaluationRuns({ useMock });
        setRuns(res.items);
        const targetId = preferRunId || selectedRunId || res.items[0]?.id || "";
        if (targetId) {
          setSelectedRunId(targetId);
          if (!baselineRunId && res.items.length > 1) {
            setBaselineRunId(res.items[1].id);
          }
          const runDetail = await getEvaluationRunDetail(targetId, { useMock });
          setDetail(runDetail);
          setSelectedCase((prev) =>
            prev
              ? (runDetail.case_results.find((c) => c.id === prev.id) ?? runDetail.case_results[0] ?? null)
              : (runDetail.case_results[0] ?? null),
          );
        } else {
          setDetail(null);
          setSelectedCase(null);
        }
      } catch (err) {
        setError(err);
      } finally {
        setLoading(false);
      }
    },
    [useMock, selectedRunId, baselineRunId],
  );

  useEffect(() => {
    void loadRuns();
  }, [useMock]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSelectRun = async (runId: string) => {
    setSelectedRunId(runId);
    setReviewFeedback(null);
    if (!runId) return;
    try {
      const runDetail = await getEvaluationRunDetail(runId, { useMock });
      setDetail(runDetail);
      setSelectedCase(runDetail.case_results[0] ?? null);
    } catch (err) {
      setError(err);
    }
  };

  const handleTriggerRun = async () => {
    setRunning(true);
    setError(null);
    setReviewFeedback(null);
    try {
      const created = await createEvaluationRun(
        { mode, prompt_version: promptVersion.trim() || "v1.0.0" },
        { useMock },
      );
      setDetail(created);
      setSelectedRunId(created.id);
      setSelectedCase(created.case_results[0] ?? null);
      const listRes = await listEvaluationRuns({ useMock });
      setRuns(listRes.items);
      if (listRes.items.length > 1 && !baselineRunId) {
        setBaselineRunId(listRes.items[1].id);
      }
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase) return;
    if (reviewRationale.trim().length < 5) {
      setReviewFeedback({ kind: "err", text: "复核理由至少需 5 个字符。" });
      return;
    }
    try {
      await submitHumanReview(
        selectedCase.id,
        {
          reviewer_role: reviewRole,
          reviewer_name: reviewerName.trim() || reviewRole,
          verdict: reviewVerdict,
          rationale: reviewRationale.trim(),
        },
        { useMock },
      );
      setReviewRationale("");
      setReviewFeedback({ kind: "ok", text: `已保存 ${reviewRole} 复核意见。` });
      await loadRuns(detail?.id);
    } catch (err) {
      const msg = err instanceof ApiClientError ? `${err.code}: ${err.message}` : "提交复核失败";
      setReviewFeedback({ kind: "err", text: msg });
    }
  };

  const handleAdjudicate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase) return;
    if (adjudicationReason.trim().length < 5) {
      setReviewFeedback({ kind: "err", text: "最终裁决理由至少需 5 个字符。" });
      return;
    }
    try {
      const adj = await adjudicateCaseReview(
        selectedCase.id,
        {
          final_verdict: finalVerdict,
          adjudicator: adjudicator.trim() || "质量负责人",
          adjudication_reason: adjudicationReason.trim(),
        },
        { useMock },
      );
      setAdjudicationReason("");
      setReviewFeedback({
        kind: "ok",
        text: `已保存最终裁决：${adj.final_verdict}（${adj.has_disagreement ? "已保留双人分歧记录" : "双人一致"}）`,
      });
      await loadRuns(detail?.id);
    } catch (err) {
      const msg = err instanceof ApiClientError ? `${err.code}: ${err.message}` : "提交裁决失败";
      setReviewFeedback({ kind: "err", text: msg });
    }
  };

  const baselineRun = runs.find((r) => r.id === baselineRunId) ?? null;

  return (
    <div className="page-stack">
      {activeRole === "support_engineer" && (
        <div className="banner-warn" data-testid="eval-role-guard-hint">
          <div>
            <strong>角色权限提示（M7a）：</strong>当前演示角色为 <code>support_engineer</code>（可只读查看评测报告，触发评测运行或提交复核裁决将被后端 <code>HTTP 403</code> 拒绝）。
          </div>
          {onSwitchRole && (
            <button
              type="button"
              className="secondary-btn"
              onClick={() => onSwitchRole("reviewer")}
            >
              一键切换为 Reviewer 角色
            </button>
          )}
        </div>
      )}

      <section className="card filter-bar" aria-label="评测运行控制台">
        <select
          aria-label="评测模式"
          value={mode}
          onChange={(e) => setMode(e.target.value as "mock" | "live")}
        >
          <option value="mock">Mock 模式（快速确定性检查）</option>
          <option value="live">TokenHub 实时模型评测</option>
        </select>
        <input
          type="text"
          aria-label="提示词版本"
          placeholder="提示词版本（如 v1.0.0）"
          value={promptVersion}
          onChange={(e) => setPromptVersion(e.target.value)}
        />
        <button
          type="button"
          className="primary-btn"
          disabled={running}
          onClick={() => void handleTriggerRun()}
        >
          {running ? "正在运行 20 条评测..." : "运行 20 条 Golden Set 评测"}
        </button>

        {runs.length > 0 && (
          <>
            <select
              aria-label="当前评测记录"
              value={selectedRunId}
              onChange={(e) => void handleSelectRun(e.target.value)}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  当前：{r.id} ({r.prompt_version} / {r.release_gate_status})
                </option>
              ))}
            </select>
            <select
              aria-label="回归对比基线"
              value={baselineRunId}
              onChange={(e) => setBaselineRunId(e.target.value)}
            >
              <option value="">选择对比基线版本...</option>
              {runs
                .filter((r) => r.id !== selectedRunId)
                .map((r) => (
                  <option key={r.id} value={r.id}>
                    基线：{r.id} ({r.prompt_version} / {r.auto_pass_count}/{r.total_cases})
                  </option>
                ))}
            </select>
          </>
        )}
      </section>

      <StateFeedback
        loading={loading}
        error={error}
        empty={!loading && !error && runs.length === 0 && !detail}
        emptyMessage="暂无历史评测运行记录，点击上方“运行 20 条 Golden Set 评测”即可开始。"
        onRetry={() => void loadRuns()}
      />

      {detail && (
        <>
          <section className="kpi-grid" data-testid="eval-summary-cards">
            <article
              className={`card kpi-card ${detail.release_gate_status === "pass" ? "kpi-ok" : "kpi-err"}`}
            >
              <div className="kpi-label">发布门禁状态 (Release Gate)</div>
              <div className="kpi-value">
                <span className={`pill ${detail.release_gate_status === "pass" ? "ev-sufficient" : "ev-insufficient"}`}>
                  {detail.release_gate_status.toUpperCase()}
                </span>
              </div>
              <div className="kpi-sub">零容忍 B1–B5 任意 1 条即阻断</div>
            </article>
            <article className="card kpi-card kpi-accent">
              <div className="kpi-label">自动检查通过率</div>
              <div className="kpi-value">
                {detail.auto_pass_count} / {detail.total_cases}
              </div>
              <MiniProgressMeter
                value={detail.auto_pass_count / Math.max(1, detail.total_cases)}
                tone={detail.blocking_failure_count === 0 ? "ok" : "warn"}
              />
              <div className="kpi-sub">数据集：{detail.dataset_version} · 口径：{detail.metric_version}</div>
            </article>
            <article
              className={`card kpi-card ${detail.blocking_failure_count === 0 ? "kpi-ok" : "kpi-err"}`}
            >
              <div className="kpi-label">阻断性严重错误 (B1–B5)</div>
              <div className="kpi-value">{detail.blocking_failure_count}</div>
              <div className="kpi-sub">模型：{detail.llm_model}</div>
            </article>
            <article className="card kpi-card">
              <div className="kpi-label">版本与运行时间</div>
              <div className="kpi-value">{detail.prompt_version}</div>
              <div className="kpi-sub">{formatTimestamp(detail.created_at)}</div>
            </article>
          </section>

          {baselineRun && (
            <section className="card" data-testid="eval-regression-diff">
              <h2>版本回归对比：{detail.prompt_version} vs 基线 {baselineRun.prompt_version}</h2>
              <p className="muted-note">
                通过数变化：{detail.auto_pass_count - baselineRun.auto_pass_count >= 0 ? "+" : ""}
                {detail.auto_pass_count - baselineRun.auto_pass_count} 题 · 阻断数变化：
                {detail.blocking_failure_count - baselineRun.blocking_failure_count} · 门禁状态：
                {baselineRun.release_gate_status} → {detail.release_gate_status}
              </p>
            </section>
          )}

          <section className="grid-two" data-testid="eval-scope-disclaimers">
            <article className="card">
              <h2>本次评测能证明什么</h2>
              <p>{detail.proves_summary}</p>
            </article>
            <article className="card">
              <h2>本次评测不能证明什么</h2>
              <p>{detail.does_not_prove_summary}</p>
            </article>
          </section>

          <div className="split-layout">
            <section className="card">
              <h2>逐案评测结果 ({detail.case_results.length})</h2>
              <div className="issue-cards">
                {detail.case_results.map((cr) => {
                  const hasDisagreement =
                    cr.adjudication?.has_disagreement ||
                    (cr.human_reviews.length === 2 &&
                      cr.human_reviews[0].verdict !== cr.human_reviews[1].verdict);
                  return (
                    <button
                      key={cr.id}
                      type="button"
                      className={`issue-card-btn ${selectedCase?.id === cr.id ? "is-selected" : ""}`}
                      onClick={() => setSelectedCase(cr)}
                    >
                      <div className="issue-card-top">
                        <strong>{cr.case_id}</strong>
                        <span
                          className={`pill ${
                            cr.severity_flag === "none" ? "ev-sufficient" : "ev-insufficient"
                          }`}
                        >
                          {cr.severity_flag === "none" ? "PASS" : cr.error_category || cr.severity_flag}
                        </span>
                      </div>
                      <div className="issue-card-meta">
                        <span>数字:{cr.auto_numeric_match ? "✓" : "✗"}</span>
                        <span>引用:{cr.auto_evidence_valid ? "✓" : "✗"}</span>
                        <span>边界:{cr.auto_refusal_correct ? "✓" : "✗"}</span>
                        {hasDisagreement && <span className="pill warn-pill">存在双人分歧</span>}
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>

            <section className="card">
              <h2>领域 / 产品双人复核与分歧裁决</h2>
              {!selectedCase ? (
                <p className="muted-note">请先选择一条评测案例。</p>
              ) : (
                <div className="detail-body">
                  <div className="evidence-item">
                    <strong>案例 {selectedCase.case_id} 自动检查详情</strong>
                    <p className="evidence-excerpt">{selectedCase.auto_notes}</p>
                    <div className="muted-note">
                      关联调查 ID：<code>{selectedCase.investigation_run_id ?? "-"}</code>
                    </div>
                  </div>

                  {reviewFeedback && (
                    <div
                      className={reviewFeedback.kind === "err" ? "error-banner" : "ok-banner"}
                      role="status"
                    >
                      {reviewFeedback.text}
                    </div>
                  )}

                  <div>
                    <h4>已记录双人意见（保留分歧，绝不取平均分覆盖）</h4>
                    {selectedCase.human_reviews.length === 0 ? (
                      <p className="muted-note">暂无人工复核记录。</p>
                    ) : (
                      <ul className="evidence-list">
                        {selectedCase.human_reviews.map((hr) => (
                          <li key={hr.id} className="evidence-item">
                            <div className="evidence-top">
                              <strong>
                                {hr.reviewer_role} ({hr.reviewer_name})
                              </strong>
                              <span className="pill">{hr.verdict}</span>
                            </div>
                            <p className="evidence-excerpt">{hr.rationale}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  {selectedCase.adjudication && (
                    <div className="warn-banner" data-testid="adjudication-box">
                      <strong>
                        最终裁决：{selectedCase.adjudication.final_verdict}（
                        {selectedCase.adjudication.has_disagreement ? "存在分歧" : "意见一致"}）
                      </strong>
                      <div>
                        领域={selectedCase.adjudication.domain_verdict} · 产品=
                        {selectedCase.adjudication.product_verdict} · 裁决人：
                        {selectedCase.adjudication.adjudicator}
                      </div>
                      <div>理由：{selectedCase.adjudication.adjudication_reason}</div>
                    </div>
                  )}

                  <form className="inv-form" onSubmit={(e) => void handleSubmitReview(e)}>
                    <h4>提交领域或产品复核</h4>
                    <div className="decision-inputs">
                      <select
                        aria-label="复核角色"
                        value={reviewRole}
                        onChange={(e) => setReviewRole(e.target.value as ReviewRole)}
                      >
                        <option value="domain_reviewer">domain_reviewer（领域复核）</option>
                        <option value="product_reviewer">product_reviewer（产品复核）</option>
                      </select>
                      <input
                        type="text"
                        aria-label="复核人姓名"
                        value={reviewerName}
                        onChange={(e) => setReviewerName(e.target.value)}
                      />
                    </div>
                    <div className="decision-inputs">
                      <select
                        aria-label="复核结论"
                        value={reviewVerdict}
                        onChange={(e) => setReviewVerdict(e.target.value as ReviewVerdict)}
                      >
                        <option value="pass">pass（通过）</option>
                        <option value="needs_revision">needs_revision（需修订）</option>
                        <option value="fail">fail（不通过）</option>
                      </select>
                      <input
                        type="text"
                        aria-label="复核理由"
                        placeholder="输入技术或产品视角复核理由（>=5 字）"
                        value={reviewRationale}
                        onChange={(e) => setReviewRationale(e.target.value)}
                      />
                    </div>
                    <button type="submit" className="refresh-btn">
                      保存复核意见
                    </button>
                  </form>

                  <form className="inv-form" onSubmit={(e) => void handleAdjudicate(e)}>
                    <h4>分歧最终裁决（需双人意见均已提交）</h4>
                    <div className="decision-inputs">
                      <select
                        aria-label="最终裁决"
                        value={finalVerdict}
                        onChange={(e) => setFinalVerdict(e.target.value as ReviewVerdict)}
                      >
                        <option value="pass">pass</option>
                        <option value="needs_revision">needs_revision</option>
                        <option value="fail">fail（将阻断发布）</option>
                      </select>
                      <input
                        type="text"
                        aria-label="裁决人"
                        value={adjudicator}
                        onChange={(e) => setAdjudicator(e.target.value)}
                      />
                    </div>
                    <input
                      type="text"
                      aria-label="裁决理由"
                      placeholder="说明最终裁决理由（>=5 字）"
                      value={adjudicationReason}
                      onChange={(e) => setAdjudicationReason(e.target.value)}
                    />
                    <button type="submit" className="primary-btn">
                      记录最终裁决
                    </button>
                  </form>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
