"""Versioned configuration loading and run identity."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import CODE_VERSION
from .util import REPO_ROOT, canonical_json, load_json, rel_path, sha256_file, sha256_text


@dataclass(frozen=True, slots=True)
class RunConfig:
    """All external inputs that change evaluation semantics are versioned here."""

    path: Path
    document: dict[str, Any]
    ontology_path: Path
    aliases_path: Path
    ontology_document: dict[str, Any]
    aliases_document: dict[str, Any]

    @classmethod
    def load(cls, path: str | Path | None = None) -> "RunConfig":
        config_path = Path(path) if path is not None else REPO_ROOT / "config" / "eval_v1.json"
        document = load_json(config_path)
        ontology_path = REPO_ROOT / str(document["ontology"])
        aliases_path = REPO_ROOT / str(document["aliases"])
        return cls(
            path=config_path,
            document=document,
            ontology_path=ontology_path,
            aliases_path=aliases_path,
            ontology_document=load_json(ontology_path),
            aliases_document=load_json(aliases_path),
        )

    def get(self, key: str, default: Any = None) -> Any:
        return self.document.get(key, default)

    def resolve(self, relative: str) -> Path:
        candidate = Path(relative)
        return candidate if candidate.is_absolute() else REPO_ROOT / candidate

    @property
    def data_path(self) -> Path:
        return self.resolve(str(self.get("paths", {}).get("pf2e", "monster_data/pf2e")))

    @property
    def artifacts_root(self) -> Path:
        return self.resolve(str(self.get("paths", {}).get("artifacts", "artifacts")))

    @property
    def versions(self) -> dict[str, str]:
        doc = self.document
        return {
            "code": CODE_VERSION,
            "eval_config": str(doc.get("config_version", "unknown")),
            "ir_schema": str(doc.get("ir_schema_version", "unknown")),
            "graph_schema": str(doc.get("graph_schema_version", "unknown")),
            "parser": str(doc.get("parser_version", "unknown")),
            "adapter": str(doc.get("adapter_version", "unknown")),
            "converter": str(doc.get("converter_version", "unknown")),
            "ontology": str(self.ontology_document.get("ontology_version", "unknown")),
            "aliases": str(self.aliases_document.get("alias_version", "unknown")),
        }

    @property
    def version_hashes(self) -> dict[str, str]:
        hashes = {
            "eval_config_sha256": sha256_file(self.path),
            "ontology_sha256": sha256_file(self.ontology_path),
            "aliases_sha256": sha256_file(self.aliases_path),
        }
        for key, default in (
            ("pf2e_rules", "config/pf2e_rules_v1.json"),
            ("attribute_mapping_spec", "config/attribute_mapping_spec_v1.json"),
            ("annotation_store", "config/annotations_v1.json"),
            ("semantic_references", "config/ability_semantic_references_v1.json"),
        ):
            rel = self.document.get(key, default)
            p = self.resolve(str(rel))
            if p.exists():
                hashes[f"{key}_sha256"] = sha256_file(p)
        return hashes

    def dataset_fingerprint(self) -> str:
        """Stable fingerprint of dataset roots using manifests and file counts.

        Hashing every source file on every CLI call would be wasteful for a
        5,000-file dataset; manifests are authoritative inventories and file
        counts detect unmanifested additions/removals.
        """
        basis: dict[str, Any] = {}
        for role in ("dnd35", "dnd35_expanded", "pf2e"):
            root = self.resolve(str(self.get("paths", {}).get(role, f"monster_data/{role}")))
            manifest = root / "manifest.json"
            files = sorted(p.name for p in root.glob("*.json"))
            basis[role] = {
                "count": len(files),
                "names_hash": sha256_text(canonical_json(files)),
                "manifest_sha256": sha256_file(manifest) if manifest.exists() else None,
            }
        return sha256_text(canonical_json(basis))[:20]

    def run_id(self, override: str | None = None) -> str:
        if override:
            return override
        basis = canonical_json(
            {
                "config": self.version_hashes,
                "dataset": self.dataset_fingerprint(),
                "code": CODE_VERSION,
            }
        )
        return f"run_{sha256_text(basis)[:16]}"

    def manifest(self, run_id: str) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "generated_at_for_reference_only": datetime.now(UTC).isoformat(),
            "versions": self.versions,
            "version_hashes": self.version_hashes,
            "dataset_fingerprint": self.dataset_fingerprint(),
            "config_path": rel_path(self.path),
            "ontology_path": rel_path(self.ontology_path),
            "aliases_path": rel_path(self.aliases_path),
            "pairing_source": self.get("pairing", {}).get("source"),
            "pairing_policy": self.get("pairing", {}).get("policy"),
        }

    def artifacts_dir(self, run_id: str) -> Path:
        return self.artifacts_root / run_id
