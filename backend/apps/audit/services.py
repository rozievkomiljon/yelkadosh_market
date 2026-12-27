from typing import Any

from apps.core.exceptions import LocalizedBadRequest
from apps.core.i18n import tr

from .models import AuditLog


def log_audit(
    *,
    actor=None,
    actor_name: str = "",
    actor_phone: str = "",
    action: str,
    entity_type: str,
    entity_id: Any,
    old_value: Any = None,
    new_value: Any = None,
    reason: str,
) -> AuditLog:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise LocalizedBadRequest(
            tr("Sabab (reason) kiritilishi shart.", "Необходимо указать причину (reason).")
        )
    if actor is not None:
        actor_name = actor_name or getattr(actor, "full_name", "") or getattr(actor, "phone", "")
        actor_phone = actor_phone or getattr(actor, "phone", "")
    return AuditLog.objects.create(
        actor=actor if (actor is not None and getattr(actor, "pk", None)) else None,
        actor_name=actor_name or "System",
        actor_phone=actor_phone or "",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        old_value=old_value,
        new_value=new_value,
        reason=clean_reason,
    )
