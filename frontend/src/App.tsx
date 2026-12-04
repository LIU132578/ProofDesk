import { useCallback, useEffect, useState } from "react";
import {
  DEFAULT_MOCK_ENABLED,
  PRESET_DEMO_ROLES,
  setDemoIdentity,
} from "./api/client";
import { API_BASE_URL, fetchApiHealth, type HealthResponse } from "./api/health";
import { SystemGovernanceDrawer } from "./components/SystemGovernanceDrawer";
import { CustomersPage } from "./pages/CustomersPage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { InvestigationPage } from "./pages/InvestigationPage";
import { IssuesPage } from "./pages/IssuesPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReleasesPage } from "./pages/ReleasesPage";
import { PAGES, parseHashToPage, type PageKey } from "./pages/registry";
import type { DemoRole } from "./types/api";

type HealthState =
  | { status: "loading" }
  | { status: "healthy"; data: HealthResponse }
  | { status: "error"; message: string };

export function App() {
  const [activePage, setActivePage] = useState<PageKey>(() =>
    parseHashToPage(window.location.hash),
  );
  const [selectedIssueId, setSelectedIssueId] = useState<string | null>("ISS-001");
  const [useMock, setUseMock] = useState<boolean>(DEFAULT_MOCK_ENABLED);
  const [demoRole, setDemoRole] = useState<DemoRole>("support_engineer");
  const [governanceOpen, setGovernanceOpen] = useState<boolean>(false);
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

  const activeRoleProfile =
    PRESET_DEMO_ROLES.find((r) => r.role === demoRole) ?? PRESET_DEMO_ROLES[0];

  useEffect(() => {
    setDemoIdentity(demoRole, activeRoleProfile.default_actor);
  }, [demoRole, activeRoleProfile]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    const onHashChange = () => {
      setActivePage(parseHashToPage(window.location.hash));
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setHealth({ status: "loading" });
    try {
      const data = await fetchApiHealth(signal);
      setHealth({ status: "healthy", data });
    } catch (err) {
      if (signal?.aborted) return;
      const message = err instanceof Error ? err.message : "未知网络错误";
      setHealth({ status: "error", message });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    return () => controller.abort();
  }, [checkHealth]);

  const currentMeta = PAGES.find((p) => p.key === activePage) ?? PAGES[0];

  const handleNavigate = (page: PageKey) => {
    window.location.hash = `#${page}`;
    setActivePage(page);
  };

  const handleOpenIssue = (issueId: string) => {
    setSelectedIssueId(issueId);
    handleNavigate("issues");
  };

  const handleRoleChange = (nextRole: DemoRole) => {
    const profile =
      PRESET_DEMO_ROLES.find((r) => r.role === nextRole) ?? PRESET_DEMO_ROLES[0];
    setDemoIdentity(nextRole, profile.default_actor);
    setDemoRole(nextRole);
  };

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="主导航">
        <div className="brand">
          <div className="brand-mark">PD</div>
          <div>
            <div className="brand-title-row">
              <div className="brand-title">ProofDesk</div>
              <span className="brand-ver">v0.1</span>
            </div>
            <div className="brand-sub">硬件可观测性与证据洞察台</div>
          </div>
        </div>

        <div className="nav-section-label">工作台模块</div>
        <nav className="nav-list">
          {PAGES.map((page) => (
            <button
              key={page.key}
              type="button"
              className={`nav-item ${page.key === activePage ? "is-active" : ""}`}
              onClick={() => handleNavigate(page.key)}
              aria-current={page.key === activePage ? "page" : undefined}
            >
              <span>{page.label}</span>
              <span className="nav-badge">API</span>
            </button>
          ))}
        </nav>

        <div className="role-switcher-card" data-testid="demo-role-switcher">
          <label className="role-switcher-label" htmlFor="demo-role-select">
            演示角色切换（后端强校验）
          </label>
          <select
            id="demo-role-select"
            className="role-select"
            value={demoRole}
            onChange={(e) => handleRoleChange(e.target.value as DemoRole)}
          >
            {PRESET_DEMO_ROLES.map((profile) => (
              <option key={profile.role} value={profile.role}>
                {profile.label}
              </option>
            ))}
          </select>
          <div className="role-actor-hint">
            身份：<code>{activeRoleProfile.default_actor}</code>
          </div>
          <div className="role-desc-hint">{activeRoleProfile.description}</div>
        </div>

        <div className="sidebar-footer">
          <div className="env-pill">阶段：M7a 安全治理与部署就绪</div>
          <label className="mock-toggle">
            <input
              type="checkbox"
              checked={useMock}
              onChange={(e) => setUseMock(e.target.checked)}
            />
            <span>演示 Mock 开关（默认关）</span>
          </label>
          <button
            type="button"
            className="theme-btn gov-btn"
            onClick={() => setGovernanceOpen(true)}
          >
            安全审计与成本监控
          </button>
          <button
            type="button"
            className="theme-btn"
            onClick={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
          >
            切换为{theme === "light" ? "深色" : "浅色"}主题
          </button>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="breadcrumb">
              ProofDesk / {currentMeta.hash} · 当前角色：{activeRoleProfile.label}
            </p>
            <h1 className="page-title">{currentMeta.label}</h1>
          </div>

          <div className="health-panel" role="status" aria-live="polite">
            <span className={`status-dot status-${health.status}`} />
            <div className="health-text">
              <div className="health-label">
                后端状态：
                {health.status === "loading" && "检查中..."}
                {health.status === "healthy" &&
                  `正常 (${health.data.service} v${health.data.version})`}
                {health.status === "error" && "未连接"}
              </div>
              <div className="health-endpoint">{API_BASE_URL}</div>
            </div>
            <button
              type="button"
              className="refresh-btn"
              onClick={() => void checkHealth()}
            >
              重试检查
            </button>
          </div>
        </header>

        {activePage === "overview" && (
          <OverviewPage useMock={useMock} onOpenIssue={handleOpenIssue} />
        )}
        {activePage === "issues" && (
          <IssuesPage
            useMock={useMock}
            selectedIssueId={selectedIssueId}
            onSelectIssue={setSelectedIssueId}
          />
        )}
        {activePage === "investigation" && <InvestigationPage useMock={useMock} />}
        {activePage === "customers" && <CustomersPage useMock={useMock} />}
        {activePage === "releases" && <ReleasesPage useMock={useMock} />}
        {activePage === "evaluation" && (
          <EvaluationPage
            useMock={useMock}
            activeRole={demoRole}
            onSwitchRole={handleRoleChange}
          />
        )}
      </main>

      <SystemGovernanceDrawer
        open={governanceOpen}
        onClose={() => setGovernanceOpen(false)}
        useMock={useMock}
        activeRole={demoRole}
        activeActor={activeRoleProfile.default_actor}
      />
    </div>
  );
}

export default App;
