"""Batch orchestration, intermediate artifacts, resumability and single-record debug."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote

import networkx as nx
from pydantic import ValidationError

from . import ir
from .alignment import AliasResolver
from .config import RunConfig
from .graph import build_graph, graph_hash, graph_to_dict
from .integrity import check_dataset
from .loader import LoadResult, load_dataset
from .normalize import build_ir
from .ontology import OntologyValidator
from .pairing import build_pairs
from .reporting import build_dataset_report, write_per_creature_report, write_summary_csv
from .schema_detect import build_inventory, build_schema_report
from .similarity import evaluate_pair
from .util import (
    canonical_json,
    canonical_term,
    classify_exception,
    load_json,
    sha256_text,
    write_json,
    write_jsonl,
)

LOGGER = logging.getLogger(__name__)

ROLES = ("dnd35", "dnd35_expanded", "pf2e_reference")


class Pipeline:
    STAGE_VERSIONS = {
        "inventory": "1.0.0",
        "integrity": "1.0.0",
        "ir": "1.0.0",
        "graph": "1.0.0",
        "ontology": "1.0.0",
        "pairing": "1.0.0",
        "evaluate": "1.0.0",
        "report": "1.0.0",
    }

    def __init__(
        self,
        config: RunConfig,
        *,
        run_id: str | None = None,
        generated_dir: str | Path | None = None,
        force: bool = False,
        record_id: str | None = None,
    ) -> None:
        self.config = config
        self.run_id = config.run_id(run_id)
        self.dir = config.artifacts_dir(self.run_id)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.generated_dir = Path(generated_dir) if generated_dir else None
        self.force = force
        self.record_id = record_id
        self.errors: list[dict[str, Any]] = []

    # ---------------------------------------------------------------- helpers
    def path(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    @staticmethod
    def filename(record_id: str) -> str:
        return quote(record_id, safe="") + ".json"

    def _cache_key(self, stage: str) -> str:
        return sha256_text(
            canonical_json(
                {
                    "stage": stage,
                    "stage_version": self.STAGE_VERSIONS[stage],
                    "dataset": self.config.dataset_fingerprint(),
                    "config": self.config.version_hashes,
                    "code": self.config.versions["code"],
                    "generated_dir": str(self.generated_dir) if self.generated_dir else None,
                }
            )
        )

    def cached(self, stage: str) -> bool:
        if self.force:
            return False
        cache = self.path("stage_cache.json")
        if not cache.exists():
            return False
        stored = load_json(cache).get(stage)
        return stored == self._cache_key(stage)

    def mark(self, stage: str) -> None:
        cache_path = self.path("stage_cache.json")
        stored = load_json(cache_path) if cache_path.exists() else {}
        stored[stage] = self._cache_key(stage)
        write_json(cache_path, stored)

    def log_error(self, stage: str, record_id: str, exc: BaseException) -> None:
        entry = {
            "stage": stage,
            "record_id": record_id,
            "error": classify_exception(exc),
        }
        self.errors.append(entry)
        LOGGER.error("%s failed for %s: %s", stage, record_id, entry["error"])

    def flush_errors(self) -> None:
        write_jsonl(self.path("errors.jsonl"), self.errors)

    def loads(self) -> dict[str, LoadResult]:
        roles = ROLES + (("generated",) if self.generated_dir else ())
        return load_dataset(self.config, roles, generated_dir=self.generated_dir)

    def _filter(self, records: dict[str, Any]) -> dict[str, Any]:
        if not self.record_id:
            return records
        return {
            key: {
                record_id: value
                for record_id, value in values.items()
                if record_id == self.record_id
            }
            for key, values in records.items()
        }

    # ---------------------------------------------------------------- stages
    def inventory(self, loads: dict[str, Any] | None = None) -> dict[str, Any]:
        loads = loads or self.loads()
        if self.cached("inventory") and self.path("inventory.json").exists():
            return load_json(self.path("inventory.json"))
        source = self.config.get("pairing", {}).get("source")
        data = build_inventory(loads, str(source) if source else None)
        write_json(self.path("inventory.json"), data)
        write_json(self.path("schema_report.json"), build_schema_report(loads))
        self.mark("inventory")
        return data

    def integrity(self, loads: dict[str, Any] | None = None) -> dict[str, Any]:
        loads = loads or self.loads()
        if self.cached("integrity") and self.path("integrity.json").exists():
            return load_json(self.path("integrity.json"))
        data = check_dataset(loads)
        write_json(self.path("integrity.json"), data)
        self.mark("integrity")
        return data

    def ir(self, loads: dict[str, Any] | None = None) -> dict[str, dict[str, ir.IRRecord]]:
        loads = loads or self.loads()
        if self.cached("ir") and self.path("ir").exists():
            return self.read_ir()
        version = str(self.config.get("ir_schema_version"))
        result: dict[str, dict[str, ir.IRRecord]] = {}
        for role, load_result in loads.items():
            result[role] = {}
            for raw in load_result.records:
                if self.record_id and raw.record_id != self.record_id:
                    continue
                try:
                    record = build_ir(raw, version)
                    write_json(self.path("ir", role, self.filename(raw.record_id)), record.canonical_dict())
                    result[role][raw.record_id] = record
                except Exception as exc:  # one bad record never stops the batch
                    self.log_error("ir", raw.record_id, exc)
        self.mark("ir")
        return result

    def read_ir(self, role: str | None = None) -> dict[str, dict[str, ir.IRRecord]]:
        root = self.path("ir")
        output: dict[str, dict[str, ir.IRRecord]] = {}
        for role_dir in sorted(root.iterdir()):
            if not role_dir.is_dir() or (role and role_dir.name != role):
                continue
            values: dict[str, ir.IRRecord] = {}
            for path in sorted(role_dir.glob("*.json")):
                try:
                    record = ir.IRRecord.model_validate(load_json(path))
                    values[record.record_id] = record
                except ValidationError as exc:
                    self.log_error("ir.read", path.name, exc)
            output[role_dir.name] = values
        return output

    def graph(
        self, irs: dict[str, dict[str, ir.IRRecord]] | None = None
    ) -> dict[str, dict[str, nx.MultiDiGraph]]:
        irs = irs or self.read_ir()
        if self.cached("graph") and self.path("graphs").exists():
            return self.read_graphs()
        result: dict[str, dict[str, nx.MultiDiGraph]] = {}
        for role, records in irs.items():
            result[role] = {}
            for record_id, record in sorted(records.items()):
                try:
                    graph = build_graph(record)
                    write_json(self.path("graphs", role, self.filename(record_id)), graph_to_dict(graph))
                    result[role][record_id] = graph
                except Exception as exc:
                    self.log_error("graph", record_id, exc)
        self.mark("graph")
        return result

    def read_graphs(self, role: str | None = None) -> dict[str, dict[str, nx.MultiDiGraph]]:
        output: dict[str, dict[str, nx.MultiDiGraph]] = {}
        root = self.path("graphs")
        if not root.exists():
            return output
        for role_dir in sorted(root.iterdir()):
            if not role_dir.is_dir() or (role and role_dir.name != role):
                continue
            values: dict[str, nx.MultiDiGraph] = {}
            for path in sorted(role_dir.glob("*.json")):
                try:
                    document = load_json(path)
                    graph = nx.MultiDiGraph()
                    for node in document["nodes"]:
                        attrs = {key: value for key, value in node.items() if key != "id"}
                        graph.add_node(node["id"], **attrs)
                    for edge in document["edges"]:
                        attrs = {
                            key: value
                            for key, value in edge.items()
                            if key not in ("source", "target", "rel")
                        }
                        graph.add_edge(
                            edge["source"], edge["target"], key=edge["rel"],
                            rel=edge["rel"], **attrs,
                        )
                    values[document["nodes"][0]["record_id"] if document["nodes"] else path.stem] = graph
                except Exception as exc:
                    self.log_error("graph.read", path.name, exc)
            output[role_dir.name] = values
        return output

    def validate(
        self, graphs: dict[str, dict[str, nx.MultiDiGraph]] | None = None
    ) -> dict[str, Any]:
        graphs = graphs or self.read_graphs()
        if self.cached("ontology") and self.path("ontology", "reference_validation.json").exists():
            # Ensure rules artifact exists for older runs/caches.
            if not self.path("ontology", "reference_rules_validation.json").exists():
                self.validate_rules(graphs)
            return load_json(self.path("ontology", "reference_validation.json"))
        validator = OntologyValidator(self.config)
        reference = validator.validate_many(graphs.get("pf2e_reference", {}))
        write_json(self.path("ontology", "reference_validation.json"), reference)
        if "generated" in graphs:
            generated = validator.validate_many(graphs["generated"])
            write_json(self.path("ontology", "generated_validation.json"), generated)
        self.validate_rules(graphs)
        self.mark("ontology")
        return reference

    def validate_rules(self, graphs: dict[str, dict[str, nx.MultiDiGraph]] | None = None) -> dict[str, Any]:
        graphs = graphs or self.read_graphs()
        from .rules import load_rules, validate_graphs_rules
        rules = load_rules(self.config)
        reference = validate_graphs_rules(graphs.get("pf2e_reference", {}), rules["document"])
        reference["rules_sha256"] = rules["sha256"]
        reference["rules_path"] = str(rules["path"])
        write_json(self.path("ontology", "reference_rules_validation.json"), reference)
        if "generated" in graphs:
            generated = validate_graphs_rules(graphs["generated"], rules["document"])
            generated["rules_sha256"] = rules["sha256"]
            generated["rules_path"] = str(rules["path"])
            write_json(self.path("ontology", "generated_rules_validation.json"), generated)
        return reference

    def pair(self) -> dict[str, Any]:
        if self.cached("pairing") and self.path("pairing.json").exists():
            return load_json(self.path("pairing.json"))
        loads = self.loads()
        integrity = load_json(self.path("integrity.json")) if self.path("integrity.json").exists() else check_dataset(loads)
        data = build_pairs(self.config, loads, integrity)
        write_json(self.path("pairing.json"), data)
        self.mark("pairing")
        return data

    def evaluate(
        self,
        graphs: dict[str, dict[str, nx.MultiDiGraph]] | None = None,
        irs: dict[str, dict[str, ir.IRRecord]] | None = None,
        pairing: dict[str, Any] | None = None,
        validation: dict[str, Any] | None = None,
        self_test: bool = False,
    ) -> list[dict[str, Any]]:
        graphs = graphs or self.read_graphs()
        irs = irs or self.read_ir()
        pairing = pairing or load_json(self.path("pairing.json"))
        validation = validation or load_json(self.path("ontology", "reference_validation.json"))
        if self.cached("evaluate") and self.path("evaluations").exists():
            return [load_json(path) for path in sorted(self.path("evaluations").glob("*.json"))]
        alias = AliasResolver(self.config.aliases_document)
        generated = graphs.get("generated", {})
        generated_irs = irs.get("generated", {})
        output_by_id = dict(generated)
        output_by_name: dict[str, list[str]] = {}
        for record_id, record in generated_irs.items():
            name = alias.canon((record.creature.name.value if record.creature.name.value else record.creature.name.value) or "")
            aliases = {alias.canon(item) for item in record.creature.aliases}
            for key in aliases | {name}:
                if key:
                    output_by_name.setdefault(key, []).append(record_id)
        reference_validation = validation.get("results", {})
        generated_validation = {}
        generated_validation_path = self.path("ontology", "generated_validation.json")
        if generated_validation_path.exists():
            generated_validation = load_json(generated_validation_path).get("results", {})

        evaluations: list[dict[str, Any]] = []
        for pair in pairing["pairs"]:
            if self.record_id and pair["reference_id"] != self.record_id:
                continue
            if not pair["status"].startswith("evaluable"):
                continue
            reference_id = pair["reference_id"]
            reference_graph = graphs.get("pf2e_reference", {}).get(reference_id)
            if reference_graph is None:
                self.log_error("evaluate", reference_id, KeyError("reference graph missing"))
                continue
            if self_test:
                output_graph = reference_graph
                output_ir = irs.get("pf2e_reference", {}).get(reference_id)
                output_validation = reference_validation.get(reference_id)
            else:
                output_id = None
                if reference_id in output_by_id:
                    output_id = reference_id
                else:
                    candidates = output_by_name.get(alias.canon(pair["reference_name"]), [])
                    if len(candidates) == 1:
                        output_id = candidates[0]
                    else:
                        candidates = output_by_name.get(alias.canon(pair["dnd_name"]), [])
                        if len(candidates) == 1:
                            output_id = candidates[0]
                if output_id is None or output_id not in output_by_id:
                    self.log_error(
                        "evaluate", reference_id,
                        ValueError("no unambiguous generated output matched this reference"),
                    )
                    continue
                output_graph = output_by_id[output_id]
                output_ir = generated_irs.get(output_id)
                output_validation = generated_validation.get(output_id)
            try:
                evaluation = evaluate_pair(
                    self.config,
                    pair,
                    reference_graph,
                    output_graph,
                    reference_validation=reference_validation.get(reference_id),
                    output_validation=output_validation,
                    reference_ir=irs.get("pf2e_reference", {}).get(reference_id),
                    output_ir=output_ir,
                )
                write_json(self.path("evaluations", f"{pair['pair_id']}.json"), evaluation)
                evaluations.append(evaluation)
            except Exception as exc:
                self.log_error("evaluate", reference_id, exc)
        self.mark("evaluate")
        return evaluations

    def report(self, evaluations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        evaluation_dir = self.path("evaluations")
        evaluations = evaluations if evaluations is not None else [
            load_json(path) for path in sorted(evaluation_dir.glob("*.json"))
        ]
        # A standalone `report` invocation may run before all stages; fill in
        # missing prerequisites deterministically rather than failing abruptly.
        loads = self.loads()
        if not self.path("inventory.json").exists():
            self.inventory(loads)
        if not self.path("integrity.json").exists():
            self.integrity(loads)
        if not self.path("pairing.json").exists():
            self.pair()
        if not self.path("ontology", "reference_validation.json").exists():
            graphs = self.read_graphs()
            if not graphs.get("pf2e_reference"):
                graphs = self.graph(self.ir(loads))
            self.validate(graphs)
        manifest = self.config.manifest(self.run_id)
        write_json(self.path("run_manifest.json"), manifest)
        self.flush_errors()
        data = build_dataset_report(
            evaluations,
            load_json(self.path("inventory.json")),
            load_json(self.path("integrity.json")),
            load_json(self.path("pairing.json")),
            load_json(self.path("ontology", "reference_validation.json")),
            manifest,
            self.errors,
        )
        write_json(self.path("dataset_report.json"), data)
        write_summary_csv(self.path("dataset_report.csv"), data)
        self.mark("report")
        return data

    def run_all(self, self_test: bool = False) -> dict[str, Any]:
        loads = self.loads()
        self.inventory(loads)
        self.integrity(loads)
        irs = self.ir(loads)
        graphs = self.graph(irs)
        self.validate(graphs)
        pairing = self.pair()
        evaluations = self.evaluate(graphs, irs, pairing, self_test=self_test)
        return self.report(evaluations)
