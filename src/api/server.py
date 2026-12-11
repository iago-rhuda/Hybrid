"""Lightweight local server exposing KuzuDB Cypher queries & the 3D Graph Visualizer.

Usage:
    uv run python -m src.api.server
    Then open http://127.0.0.1:8000 in your browser.
"""

from __future__ import annotations

import argparse
import json
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import kuzu

from src.config import DB_DIR, ROOT_DIR
from src.graph.loader import collect_node_counts
from src.graph.visualizer import export_graph_html, extract_full_graph

VIZ_PATH = ROOT_DIR / "src" / "toicar_graph.html"


def _serialize_cell(value: Any, matched_node_ids: set[str]) -> Any:
    """Convert KuzuDB cell values into JSON-serializable values and collect matched node IDs."""
    if isinstance(value, dict):
        # KuzuDB Node or Relationship object
        if "id" in value and isinstance(value["id"], str):
            matched_node_ids.add(value["id"])
        return {k: v for k, v in value.items() if not str(k).startswith("_")}
    if isinstance(value, list):
        return [_serialize_cell(v, matched_node_ids) for v in value]
    return value


def execute_cypher(conn: kuzu.Connection, query: str) -> dict[str, Any]:
    """Execute a Cypher query on KuzuDB and return tabular rows + matched node IDs."""
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("A consulta Cypher está vazia.")

    t0 = time.perf_counter()
    res = conn.execute(cleaned)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    cols = res.get_column_names()
    matched_node_ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    scalar_cols: list[str] = []

    raw_rows: list[list[Any]] = []
    while res.has_next():
        raw_rows.append(res.get_next())

    # Identify columns that contain scalar values (not full node dicts) for clean table rendering
    for col_idx, col_name in enumerate(cols):
        sample = next((r[col_idx] for r in raw_rows if r[col_idx] is not None), None)
        if not isinstance(sample, dict):
            scalar_cols.append(col_name)

    for raw in raw_rows:
        row_obj: dict[str, Any] = {}
        for col_name, val in zip(cols, raw):
            ser = _serialize_cell(val, matched_node_ids)
            row_obj[col_name] = ser
        rows.append(row_obj)

    display_cols = scalar_cols if scalar_cols else cols
    table_rows = [{c: r.get(c) for c in display_cols} for r in rows]

    return {
        "columns": display_cols,
        "rows": table_rows,
        "row_count": len(rows),
        "matched_node_ids": sorted(matched_node_ids),
        "execution_ms": elapsed_ms,
    }


def make_handler(conn: kuzu.Connection, html_path: Path):
    class CypherHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html", "/toicar_graph.html", "/official", "/schema"):
                if not html_path.exists():
                    export_graph_html(conn, html_path)
                content = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

            if self.path == "/api/graph":
                self._send_json(HTTPStatus.OK, extract_full_graph(conn))
                return

            if self.path == "/api/stats":
                self._send_json(HTTPStatus.OK, {"counts": collect_node_counts(conn)})
                return

            if self.path.startswith("/api/search"):
                qs = parse_qs(urlparse(self.path).query)
                term = (qs.get("q") or [""])[0].strip().lower()
                limit = min(100, int((qs.get("limit") or ["30"])[0] or 30))
                if not term:
                    self._send_json(HTTPStatus.OK, {"rows": []})
                    return
                res = execute_cypher(
                    conn,
                    f"""
                    MATCH (n)
                    WHERE lower(COALESCE(n.title, n.name, n.full_name, n.acronym, n.id)) CONTAINS '{term.replace("'", "")}'
                    RETURN n.id AS id, label(n) AS class_name,
                           COALESCE(n.title, n.name, n.full_name, n.acronym, n.id) AS label
                    LIMIT {limit}
                    """,
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if self.path == "/api/health":
                self._send_json(HTTPStatus.OK, {"status": "ok", "database": str(DB_DIR)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Rota não encontrada: {self.path}"})

        def do_POST(self) -> None:
            if self.path != "/api/cypher":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Rota não encontrada"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                data = json.loads(raw_body)
                query = str(data.get("query") or "")
                result = execute_cypher(conn, query)
                self._send_json(HTTPStatus.OK, result)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        def log_message(self, format: str, *args: Any) -> None:
            # Concise server log
            print(f"[CypherServer] {self.address_string()} - {format % args}")

    return CypherHandler


def run_server(host: str = "127.0.0.1", port: int = 8000, db_path: Path = DB_DIR) -> None:
    db = kuzu.Database(str(db_path))
    conn = kuzu.Connection(db)
    export_graph_html(conn, VIZ_PATH)

    server = ThreadingHTTPServer((host, port), make_handler(conn, VIZ_PATH))
    print(f"Visualizador Unificado (3D + Esquema + Instâncias + Cypher) ativo em: http://{host}:{port}")
    print("Pressione Ctrl+C para encerrar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local KuzuDB Cypher API + 3D Graph Visualizer.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    run_server(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
