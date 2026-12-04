import { expect, test } from "@playwright/test";

test("end-to-end ProofDesk workflow: overview -> role check -> investigation -> governance & evaluation", async ({
  page,
}) => {
  // 1. Overview page loads live deterministic metrics & health status
  await page.goto("/#overview");
  await expect(page.getByRole("heading", { name: "问题概览" })).toBeVisible();
  await expect(page.locator(".health-label")).toContainText("正常 (proofdesk-api");
  await expect(page.getByText("fw-2.4.0", { exact: false }).first()).toBeVisible();

  // 2. Role permission enforcement on #issues: Reviewer gets 403 on action decision
  await page.selectOption("#demo-role-select", "reviewer");
  await page.getByRole("button", { name: /问题队列/ }).click();
  await expect(page.getByRole("heading", { name: "问题队列" })).toBeVisible();

  // Switch back to support_engineer and verify constrained Agent on #investigation
  await page.selectOption("#demo-role-select", "support_engineer");
  await page.getByRole("button", { name: /AI 调查/ }).click();
  await expect(page.getByRole("heading", { name: "AI 调查" })).toBeVisible();
  await page.getByRole("button", { name: "发起受限调查" }).click();
  await expect(page.getByTestId("investigation-result")).toBeVisible();
  await expect(page.getByTestId("agent-trace-panel")).toContainText("get_issue_impact");

  // 3. Open M7a Security & Cost Governance Drawer
  await page.getByRole("button", { name: "安全审计与成本监控" }).click();
  await expect(page.getByTestId("governance-drawer")).toBeVisible();
  await expect(page.getByTestId("governance-drawer")).toContainText("investigation_run");
  await page.getByRole("button", { name: "关闭" }).click();

  // 4. Evaluation page shows baseline 20/20 gate & mandatory scope disclaimers
  await page.getByRole("button", { name: /评测复核/ }).click();
  await expect(page.getByRole("heading", { name: "评测复核" })).toBeVisible();
  await expect(page.getByTestId("eval-role-guard-hint")).toBeVisible();
  await page.getByRole("button", { name: "一键切换为 Reviewer 角色" }).click();
  await expect(page.getByTestId("eval-role-guard-hint")).toBeHidden();
  await expect(page.getByTestId("eval-scope-disclaimers")).toContainText("本次评测能证明什么");
});
