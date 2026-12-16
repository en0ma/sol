"""Strict identity binding shared by primary source and signed research audits."""
import re

SAFE = {"actionable": False, "live_execution_approved": False, "broadcast": False}
ROUTE_ID = re.compile(r"3H-([0-9]{2,})")
FIXTURE_NAME = re.compile(r"source-([0-9]{2,})[.]json")


def source_identity(row, *, require_signed_build=False):
    if not isinstance(row, dict):
        raise ValueError("invalid primary source identity")
    rid, name = row.get("id"), row.get("fixture")
    route = ROUTE_ID.fullmatch(rid) if isinstance(rid, str) else None
    fixture = FIXTURE_NAME.fullmatch(name) if isinstance(name, str) else None
    if (not route or not fixture or int(route.group(1)) != int(fixture.group(1)) + 1
            or rid != "3H-%02d" % int(route.group(1))
            or name != "source-%02d.json" % int(fixture.group(1))
            or row.get("source_status") != "CAPTURED"
            or any(row.get(k) is not False for k in SAFE)
            or (require_signed_build and row.get("atomic_build_status") != "SIGNED_ATOMIC_PACKET_BUILT")):
        raise ValueError("invalid primary source identity")
    return rid, name
