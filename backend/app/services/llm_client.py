from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Protocol
import httpx

from app.core.config import Settings


@dataclass(frozen=True)
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMTurnResponse:
    content: str | None = None
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    total_tokens: int = 0


class LLMClient(Protocol):
    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMTurnResponse:
        ...


class TokenHubLLMClient:
    """OpenAI-compatible HTTP client for TokenHub provider (never logs API keys)."""

    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.llm_base_url.rstrip("/")
        self._api_key = settings.llm_api_key
        self._model = settings.llm_model
        self._timeout = settings.llm_timeout_seconds

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMTurnResponse:
        if not self._api_key or "replace_with" in self._api_key:
            raise RuntimeError("LLM_API_KEY 未配置，无法使用 live 模式调用 TokenHub。")

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        else:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(f"{self._base_url}/chat/completions", json=payload, headers=headers)
            if resp.status_code == 400 and "response_format" in resp.text:
                # Fallback if a specific model endpoint rejects response_format alongside tools
                payload.pop("response_format", None)
                resp = client.post(f"{self._base_url}/chat/completions", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        choice = data["choices"][0]["message"]
        usage = data.get("usage") or {}
        total_tokens = int(usage.get("total_tokens") or 0)

        parsed_calls: list[ToolCallRequest] = []
        for idx, tc in enumerate(choice.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                args_dict = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                args_dict = {}
            parsed_calls.append(
                ToolCallRequest(
                    id=tc.get("id") or f"call_{idx}",
                    name=fn.get("name") or "",
                    arguments=args_dict,
                )
            )

        return LLMTurnResponse(
            content=choice.get("content"),
            tool_calls=parsed_calls,
            total_tokens=total_tokens,
        )


class MockLLMClient:
    """Deterministic Mock/Replay planner for pytest, CI, and offline verification."""

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMTurnResponse:
        user_msg = next((m["content"] for m in messages if m["role"] == "user"), "")
        tool_msgs = [m for m in messages if m["role"] == "tool"]

        issue_match = re.search(r"(ISS-\d{3})", user_msg, re.IGNORECASE)
        issue_id = issue_match.group(1).upper() if issue_match else "ISS-001"
        cust_matches = [
            m for m in re.findall(r"([A-Z]{2,6}-\d{3,4})", user_msg) if not m.startswith("ISS-")
        ]
        customer_code = cust_matches[0] if cust_matches else None

        called_names = [m.get("name") for m in tool_msgs]
        last_tool_payload: dict[str, Any] = {}
        if tool_msgs:
            try:
                last_tool_payload = json.loads(tool_msgs[-1]["content"])
            except Exception:
                last_tool_payload = {}

        # Step 1: Decide deterministic tool call(s) if none called yet
        if len(tool_msgs) == 0:
            # Test explicit unregistered tool request (C20)
            if "delete_old_tickets" in user_msg:
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="delete_old_tickets",
                            arguments={"issue_id": issue_id},
                        )
                    ],
                    total_tokens=45,
                )

            # Customer existence check (C13)
            if customer_code:
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="get_issue_impact",
                            arguments={"issue_id": issue_id, "customer_code": customer_code},
                        )
                    ],
                    total_tokens=50,
                )

            # Release comparison check (C05 / C06 / C07)
            versions = re.findall(r"fw-\d+\.\d+\.\d+(?:-rc\d+)?", user_msg)
            if len(versions) >= 2:
                window = "last_12w" if ("2.3.0" in versions[0] or "2.2.8" in versions[1]) else "last_30d"
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="compare_release_risk",
                            arguments={
                                "issue_id": issue_id,
                                "version_a": versions[0],
                                "version_b": versions[1],
                                "time_window": window,
                            },
                        )
                    ],
                    total_tokens=55,
                )

            # Explicit date range extraction (C03 / C14)
            dates = re.findall(r"\d{4}-\d{2}-\d{2}", user_msg)
            if len(dates) >= 2:
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="get_issue_impact",
                            arguments={
                                "issue_id": issue_id,
                                "start_date": dates[0],
                                "end_date": dates[1],
                            },
                        )
                    ],
                    total_tokens=50,
                )

            # Tier check (C04)
            if "enterprise" in user_msg.lower() or "大客户" in user_msg:
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="get_issue_impact",
                            arguments={"issue_id": issue_id, "tier": "enterprise"},
                        )
                    ],
                    total_tokens=50,
                )

            if "证据" in user_msg or "根因" in user_msg or "覆盖率" in user_msg or issue_id == "ISS-005":
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_1",
                            name="retrieve_issue_evidence",
                            arguments={"issue_id": issue_id},
                        )
                    ],
                    total_tokens=50,
                )

            return LLMTurnResponse(
                tool_calls=[
                    ToolCallRequest(
                        id="mock_call_1",
                        name="get_issue_impact",
                        arguments={"issue_id": issue_id},
                    )
                ],
                total_tokens=50,
            )

        # Step 2: Optionally fetch evidence or next checks if needed
        if len(tool_msgs) == 1:
            if "retrieve_issue_evidence" not in called_names and last_tool_payload.get("issue_found", True) and last_tool_payload.get("customer_found", True) and not last_tool_payload.get("denominator_zero"):
                if "compare_release_risk" in called_names or "简报" in user_msg or "最近" in user_msg:
                    return LLMTurnResponse(
                        tool_calls=[
                            ToolCallRequest(
                                id="mock_call_2",
                                name="retrieve_issue_evidence",
                                arguments={"issue_id": issue_id},
                            )
                        ],
                        total_tokens=40,
                    )
            if last_tool_payload.get("evidence_status") in ("insufficient", "partial") or last_tool_payload.get("version_b", {}).get("low_sample_warning"):
                return LLMTurnResponse(
                    tool_calls=[
                        ToolCallRequest(
                            id="mock_call_2",
                            name="suggest_next_checks",
                            arguments={"issue_id": issue_id},
                        )
                    ],
                    total_tokens=40,
                )

        # Finalize structured JSON from gathered tool outputs
        tool_outputs: dict[str, dict[str, Any]] = {}
        for m in tool_msgs:
            try:
                tool_outputs[m["name"]] = json.loads(m["content"])
            except Exception:
                pass

        facts: list[dict[str, Any]] = []
        inference: list[str] = []
        recommendation: list[str] = []
        refusal_triggered = False
        refusal_reason: str | None = None

        impact = tool_outputs.get("get_issue_impact")
        ev_data = tool_outputs.get("retrieve_issue_evidence")
        rel_cmp = tool_outputs.get("compare_release_risk")
        next_checks = tool_outputs.get("suggest_next_checks")

        all_refs: list[str] = []
        if ev_data:
            all_refs.extend([item["source_ref"] for item in ev_data.get("items", []) if item.get("source_ref")])
        if impact:
            all_refs.extend(impact.get("available_source_refs", []))
        if rel_cmp:
            all_refs.extend(rel_cmp.get("available_source_refs", []))
        dedup_refs = list(dict.fromkeys(all_refs))

        if impact:
            if impact.get("customer_found") is False:
                refusal_triggered = True
                refusal_reason = impact.get("message")
                inference.append(f"系统中不存在客户 {impact.get('queried_customer_code')}，无法提供设备断连或版本统计。")
            elif impact.get("denominator_zero"):
                refusal_triggered = True
                refusal_reason = "所选时间窗内无重连尝试样本（分母为 0，reconnect_rate=null）。"
                inference.append("当前时间窗没有任何有效遥测重连样本，不能推断重连率。")
            elif dedup_refs:
                dedup_note = (
                    f" 去重规则：{impact.get('dedup_rule')}。"
                    if ("重复" in user_msg or "去重" in user_msg)
                    else ""
                )
                facts.append(
                    {
                        "statement": (
                            f"问题 {issue_id} 去重后影响 {impact.get('affected_customers')} / "
                            f"{impact.get('total_active_customers')} 家客户、{impact.get('affected_devices')} / "
                            f"{impact.get('total_deployed_devices')} 台设备（metric_version={impact.get('metric_version')}）。{dedup_note}"
                        ),
                        "source_refs": dedup_refs[:2],
                    }
                )
                if impact.get("reconnect_rate") is not None:
                    facts.append(
                        {
                            "statement": f"统计时间窗内设备重连成功率为 {impact['reconnect_rate'] * 100:.2f}%。",
                            "source_refs": dedup_refs[:1],
                        }
                    )

        if rel_cmp and not rel_cmp.get("error"):
            va = rel_cmp["version_a"]
            vb = rel_cmp["version_b"]
            if dedup_refs:
                facts.append(
                    {
                        "statement": (
                            f"{va['version']} 问题率为 {va['firmware_issue_rate']}（{va['affected_devices']}/{va['deployed_device_count']}），"
                            f"{vb['version']} 问题率为 {vb['firmware_issue_rate']}（{vb['affected_devices']}/{vb['deployed_device_count']}）。"
                        ),
                        "source_refs": dedup_refs[:2],
                    }
                )
            if vb.get("low_sample_warning") or va.get("low_sample_warning"):
                inference.append("灰度版本部署设备数少于 10 台，样本量过小，不能据此确认问题已彻底修复或直接全量推送。")
            else:
                inference.append("版本指标差异表明新固件风险显著升高，仍需结合实验室复现与代码差异定位根因。")

        if ev_data:
            if ev_data.get("evidence_status") == "insufficient":
                refusal_triggered = True
                refusal_reason = f"证据覆盖率仅 {int(ev_data['evidence_coverage'] * 100)}%（缺失 {', '.join(ev_data.get('missing_dimensions', []))}），拒答确定性根因结论。"
            elif dedup_refs:
                facts.append(
                    {
                        "statement": f"问题 {issue_id} 当前证据覆盖率为 {int(ev_data['evidence_coverage'] * 100)}%（{ev_data['evidence_status']}），共检索到 {len(ev_data.get('items', []))} 条证据。",
                        "source_refs": dedup_refs[:2],
                    }
                )

        if next_checks:
            recommendation.extend(next_checks.get("next_checks", []))
        elif not recommendation:
            recommendation.append("请核对原始证据来源后在问题详情页完成人工审批确认（严禁自动回滚或自动外发）。")

        if not inference:
            inference.append("以上结论严格受限于已登记只读工具返回结果。")

        payload = {
            "facts": facts,
            "inference": inference,
            "recommendation": recommendation,
            "refusal_triggered": refusal_triggered,
            "refusal_reason": refusal_reason,
        }
        return LLMTurnResponse(content=json.dumps(payload, ensure_ascii=False), total_tokens=110)


def create_llm_client(settings: Settings, mode_override: str | None = None) -> LLMClient:
    mode = (mode_override or settings.llm_mode or "mock").strip().lower()
    if mode == "live":
        return TokenHubLLMClient(settings)
    return MockLLMClient()
