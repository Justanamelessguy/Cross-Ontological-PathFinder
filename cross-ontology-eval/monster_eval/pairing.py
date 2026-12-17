"""Reference-to-output pairing using the configured best_guess list only."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import RunConfig
from .loader import RawRecord
from .util import canonical_term, load_json, rel_path, sha256_file, sha256_text


@dataclass(slots=True)
class Pair:
    pair_id: str
    dnd_name: str
    dnd_record_id: str | None
    reference_id: str
    reference_name: str
    reference_path: str
    status: str
    reason: str
    mapping_score: float | None
    mapping_source: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "pair_id": self.pair_id,
            "dnd_name": self.dnd_name,
            "dnd_record_id": self.dnd_record_id,
            "reference_id": self.reference_id,
            "reference_name": self.reference_name,
            "reference_path": self.reference_path,
            "status": self.status,
            "reason": self.reason,
            "mapping_score": self.mapping_score,
            "mapping_source": self.mapping_source,
        }


def load_best_guess(config: RunConfig, source: str | None = None) -> tuple[Path, dict[str, Any], str]:
    relative = source or str(config.get("pairing", {}).get("source"))
    path = config.resolve(relative)
    document = load_json(path)
    return path, document, rel_path(path)


def index_records(records: list[RawRecord]) -> dict[str, RawRecord]:
    return {record.record_id: record for record in records}


def build_pairs(
    config: RunConfig,
    load_results: dict[str, Any],
    integrity: dict[str, Any],
) -> dict[str, Any]:
    path, mapping, source_label = load_best_guess(config)
    references = index_records(load_results["pf2e_reference"].records)
    dnd_by_name: dict[str, RawRecord] = {}
    for role in ("dnd35_expanded", "dnd35"):
        for record in load_results.get(role, type("Empty", (), {"records": []})()).records:
            dnd_by_name.setdefault(canonical_term(record.name), record)
    quarantined = set(integrity.get("quarantined_reference_ids", []))

    pairs: list[Pair] = []
    for dnd_name in sorted(mapping):
        entry = mapping[dnd_name] or {}
        pf2e_id = str(entry.get("pf2e_id") or "")
        pf2e_name = str(entry.get("pf2e_name") or "")
        dnd_record = dnd_by_name.get(canonical_term(dnd_name))
        reference = references.get(pf2e_id)
        pair_id = sha256_text(f"{canonical_term(dnd_name)}|{pf2e_id}")[:16]
        common = {
            "pair_id": pair_id,
            "dnd_name": dnd_name,
            "dnd_record_id": dnd_record.record_id if dnd_record else None,
            "mapping_score": entry.get("score"),
            "mapping_source": source_label,
        }
        if not reference:
            pairs.append(
                Pair(
                    **common,
                    reference_id=pf2e_id,
                    reference_name=pf2e_name,
                    reference_path="",
                    status="unevaluable",
                    reason="mapped PF2e id has no reference record in the dataset",
                )
            )
            continue
        if reference.record_id in quarantined:
            pairs.append(
                Pair(
                    **common,
                    reference_id=reference.record_id,
                    reference_name=reference.name,
                    reference_path=rel_path(reference.path),
                    status="unevaluable",
                    reason="reference record failed identity integrity checks",
                )
            )
            continue
        reason = ""
        if pf2e_name and canonical_term(pf2e_name) != canonical_term(reference.name):
            reason = (
                f"mapping name '{pf2e_name}' differs from reference record name "
                f"'{reference.name}'; retained but flagged"
            )
        pairs.append(
            Pair(
                **common,
                reference_id=reference.record_id,
                reference_name=reference.name,
                reference_path=rel_path(reference.path),
                status="evaluable" if not reason else "evaluable_with_warning",
                reason=reason,
            )
        )

    mapped_dnd = {canonical_term(name) for name in mapping}
    unmapped = [
        {"role": role, "dnd_name": record.name}
        for role in ("dnd35_expanded", "dnd35")
        for record in load_results.get(role, type("Empty", (), {"records": []})()).records
        if canonical_term(record.name) not in mapped_dnd
    ]
    return {
        "pairing_version": "1.0.0",
        "policy": config.get("pairing", {}).get("policy"),
        "mapping_source": source_label,
        "mapping_sha256": sha256_file(path),
        "mapped_entries": len(mapping),
        "pairs": [pair.as_dict() for pair in pairs],
        "status_counts": {
            status: sum(1 for pair in pairs if pair.status == status)
            for status in sorted({pair.status for pair in pairs})
        },
        "unmapped_dnd_records": sorted(unmapped, key=lambda item: (item["role"], item["dnd_name"])),
        "evaluable_pair_ids": sorted(pair.pair_id for pair in pairs if pair.status.startswith("evaluable")),
    }
