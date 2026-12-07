"""Generate pinned dependency inventory, SBOM JSON, and THIRD_PARTY_NOTICES.md."""

from __future__ import annotations

import importlib.metadata
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_OUT = ROOT / "docs" / "07-release"


def main() -> None:
    pkgs = sorted(importlib.metadata.distributions(), key=lambda d: d.metadata["Name"].lower())
    sbom_components = []
    notice_lines = [
        "# Third-Party Software Notices — MT5 Manager Gateway",
        "",
        f"Generated: `{datetime.now(UTC).isoformat()}`",
        "",
        "> **Commercial Redistribution Notice (`OD-09`):** While the `mt5manager` Python wheel metadata declares `MIT`, `MT5APIManager64.dll` is proprietary MetaQuotes Ltd. software. Verify MetaQuotes commercial/broker redistribution terms prior to shipping `MT5ManagerGateway_Portable.zip`.",
        "",
        "| Package | Version | Declared License | Author |",
        "|---|---|---|---|",
    ]
    for dist in pkgs:
        name = dist.metadata["Name"]
        ver = dist.version
        lic = dist.metadata.get("License") or dist.metadata.get("License-Expression") or "Unknown"
        author = dist.metadata.get("Author") or "Unknown"
        sbom_components.append({"name": name, "version": ver, "license": lic, "author": author})
        notice_lines.append(f"| `{name}` | `{ver}` | {lic} | {author} |")

    DOC_OUT.mkdir(parents=True, exist_ok=True)
    (DOC_OUT / "THIRD_PARTY_NOTICES.md").write_text("\n".join(notice_lines) + "\n", encoding="utf-8")
    (DOC_OUT / "sbom_inventory.json").write_text(
        json.dumps({"generated_utc": datetime.now(UTC).isoformat(), "components": sbom_components}, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote notices and SBOM for {len(sbom_components)} packages.")


if __name__ == "__main__":
    main()
