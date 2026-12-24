"""Data-format converters translated in spirit from Filee.Engines.Data."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


def _load(source_format: str, src: Path):
    if source_format in ("json", "jsonl"):
        if source_format == "jsonl":
            return [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
        return json.loads(src.read_text(encoding="utf-8"))
    if source_format in ("csv", "tsv"):
        delim = "\t" if source_format == "tsv" else ","
        with open(src, newline="", encoding="utf-8", errors="replace") as fh:
            return list(csv.DictReader(fh, delimiter=delim))
    if source_format == "yaml":
        import yaml
        return yaml.safe_load(src.read_text(encoding="utf-8"))
    raise ValueError(f"Unsupported data source: {source_format}")


def _dump(data, target_format: str, dst: Path) -> None:
    if target_format in ("json", "jsonl"):
        if target_format == "jsonl":
            rows = data if isinstance(data, list) else [data]
            dst.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
                           encoding="utf-8")
        else:
            dst.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return
    if target_format in ("csv", "tsv"):
        delim = "\t" if target_format == "tsv" else ","
        rows = data if isinstance(data, list) else [data]
        if rows and isinstance(rows[0], dict):
            fields = list(dict.fromkeys(k for r in rows for k in r))
            with open(dst, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=fields, delimiter=delim)
                w.writeheader()
                w.writerows(rows)
        else:
            with open(dst, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh, delimiter=delim)
                for r in rows:
                    w.writerow(r if isinstance(r, (list, tuple)) else [r])
        return
    if target_format == "yaml":
        import yaml
        dst.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                       encoding="utf-8")
        return
    if target_format == "xml":
        import xml.etree.ElementTree as ET
        root = ET.Element("data")
        rows = data if isinstance(data, list) else [data]
        for r in rows:
            node = ET.SubElement(root, "row")
            if isinstance(r, dict):
                for k, v in r.items():
                    ET.SubElement(node, str(k)).text = str(v)
            else:
                node.text = str(r)
        ET.ElementTree(root).write(dst, encoding="utf-8", xml_declaration=True)
        return
    raise ValueError(f"Unsupported data target: {target_format}")


class DataFormatConverter(Converter):
    """Convert between JSON / JSONL / CSV / TSV / YAML / XML (tabular-ish data)."""

    id = "data.tabular"
    display_name = "Data format converter"
    dependencies = ("PyYAML",)

    def __init__(self):
        fmts = ("json", "jsonl", "csv", "tsv", "yaml", "xml")
        self.edges = tuple(ConversionEdge(s, t, 9)
                           for s in fmts for t in fmts if s != t)

    def convert_file(self, src, dst, source_format, target_format, **options):
        data = _load(source_format, src)
        _dump(data, target_format, dst)
        return ConverterResult(outputs=[dst])
