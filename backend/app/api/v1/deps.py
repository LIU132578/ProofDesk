from fastapi import Header, HTTPException, status

from app.core.security import DEMO_ROLE_PROFILES, clean_input_text, sanitize_text

ALLOWED_READ_ROLES = {"support_engineer", "product_manager", "reviewer"}
ALLOWED_ACTION_DECISION_ROLES = {"support_engineer", "product_manager"}
ALLOWED_EVAL_ROLES = {"reviewer", "product_manager"}


def require_read_role(
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
) -> str:
    """Validate optional role header; reject explicit unauthorized roles with 403."""
    if x_demo_role is None or not x_demo_role.strip():
        return "support_engineer"
    normalized = x_demo_role.strip().lower()
    if normalized not in ALLOWED_READ_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": f"角色 '{sanitize_text(x_demo_role)}' 无权访问当前只读洞察接口",
            },
        )
    return normalized


def require_action_decision_role(
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
) -> str:
    """Only support_engineer or product_manager may decide recommended actions."""
    role = require_read_role(x_demo_role)
    if role not in ALLOWED_ACTION_DECISION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": f"角色 '{role}' 无权审批或变更行动建议状态（需 support_engineer 或 product_manager）",
            },
        )
    return role


def require_eval_role(
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
) -> str:
    """Only reviewer or product_manager may run release-gate evaluations or submit reviews."""
    if x_demo_role is None or not x_demo_role.strip():
        return "reviewer"
    normalized = x_demo_role.strip().lower()
    if normalized not in ALLOWED_EVAL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": f"角色 '{sanitize_text(x_demo_role)}' 无权执行评测或提交人工复核裁决（需 reviewer 或 product_manager）",
            },
        )
    return normalized


def resolve_demo_actor(
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
    x_demo_actor: str | None = Header(default=None, alias="X-Demo-Actor"),
) -> str:
    """Resolve and sanitize lightweight demo actor identity from headers or role default."""
    role = require_read_role(x_demo_role)
    if x_demo_actor and x_demo_actor.strip():
        cleaned = sanitize_text(clean_input_text(x_demo_actor, max_length=64))
        if cleaned:
            return cleaned
    return str(DEMO_ROLE_PROFILES[role]["default_actor"])
