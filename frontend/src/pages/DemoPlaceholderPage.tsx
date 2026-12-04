import type { NavPageMeta } from "./registry";

export function DemoPlaceholderPage({ meta }: { meta: NavPageMeta }) {
  return (
    <div className="page-stack">
      <section className="card stage-banner">
        <div className="stage-tag">演示模式 / 待 {meta.milestone.split(" ")[0]} 接入真实后端</div>
        <p className="stage-desc">{meta.description}</p>
        <p className="stage-note">
          当前处于 <strong>M3（读取 API 与前端接入）</strong>：本页面按规范保留演示占位说明，不在 M3 擅自接入大模型或伪造评测得分。核心指标只从确定性后端 API 获取，AI 回答绝不自行重算数字。
        </p>
      </section>

      <section className="card">
        <h2>后续里程碑规划能力</h2>
        <ul className="checklist">
          {meta.plannedCapabilities.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
