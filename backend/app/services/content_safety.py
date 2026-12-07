import re

from sqlalchemy.orm import Session

from app.db.models import ContentScan

DEFAULT_PATTERNS = [
    (r"(?i)(password|passwd|secret|api[_-]?key)\s*[:=]\s*\S{8,}", "credential_leak"),
    (r"\b\d{17}[\dXx]\b", "id_card"),
    (r"(?<!\d)1[3-9]\d{9}(?!\d)", "phone"),
    (r"(?i)(赌博|博彩|色情|成人网站|暴力恐怖)", "illegal_content"),
]


def scan_text(db: Session, text: str, workspace_id: int | None = None,
              doc_id: int | None = None, target_type: str = "document") -> ContentScan:
    findings: list[dict] = []
    for pattern, kind in DEFAULT_PATTERNS:
        for match in re.finditer(pattern, text or ""):
            findings.append({
                "type": kind,
                "start": match.start(),
                "end": match.end(),
                "excerpt": (match.group(0) or "")[:60],
            })
            if len(findings) >= 50:
                break
        if len(findings) >= 50:
            break
    blocked = any(f["type"] == "illegal_content" for f in findings)
    row = ContentScan(
        workspace_id=workspace_id or 1,
        doc_id=doc_id,
        target_type=target_type,
        status="blocked" if blocked else ("flagged" if findings else "clean"),
        findings=findings,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
