"""Regression tests for cluster-aware ranking and cross-boundary layout in clustered_layout."""

import json
import unittest

from fastmcp import Client

from excalidraw_mcp.layout import check_diagram_geometry, clustered_layout, layered_layout
from excalidraw_mcp.routing import segment_intersects_rect
from excalidraw_mcp.server import create_server
from excalidraw_mcp.service import SceneService


def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], pad: float = 0.0) -> bool:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    return not (ax2 + pad <= bx1 or bx2 + pad <= ax1 or ay2 + pad <= by1 or by2 + pad <= ay1)


def _el_box(el: dict) -> tuple[float, float, float, float]:
    x = float(el["x"])
    y = float(el["y"])
    return (x, y, x + float(el["width"]), y + float(el["height"]))


def _assert_no_arrow_crossings(testcase: unittest.TestCase, elements: list[dict]) -> None:
    active = [e for e in elements if not e.get("isDeleted")]
    shapes = {
        e["id"]: e
        for e in active
        if e.get("type") in ("rectangle", "diamond", "ellipse")
    }
    labels_by_container = {
        t["containerId"]: t
        for t in active
        if t.get("type") == "text" and t.get("containerId") in shapes
    }
    arrows = [e for e in active if e.get("type") in ("arrow", "line")]
    for arr in arrows:
        sb = (arr.get("startBinding") or {}).get("elementId")
        eb = (arr.get("endBinding") or {}).get("elementId")
        ax, ay = float(arr.get("x", 0.0)), float(arr.get("y", 0.0))
        pts = arr.get("points") or [[0.0, 0.0], [float(arr.get("width", 0.0)), float(arr.get("height", 0.0))]]
        wpts = [(ax + float(p[0]), ay + float(p[1])) for p in pts]
        for idx in range(len(wpts) - 1):
            p1, p2 = wpts[idx], wpts[idx + 1]
            for sid, shape in shapes.items():
                if sid in (sb, eb):
                    continue
                testcase.assertFalse(
                    segment_intersects_rect(p1, p2, _el_box(shape), margin=1.0),
                    f"Arrow {arr['id']} segment {p1}->{p2} crosses unrelated shape {sid} ({_el_box(shape)})",
                )
                lbl = labels_by_container.get(sid)
                if lbl:
                    testcase.assertFalse(
                        segment_intersects_rect(p1, p2, _el_box(lbl), margin=1.0),
                        f"Arrow {arr['id']} segment {p1}->{p2} crosses unrelated label on {sid}",
                    )


class ClusteredLayoutRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_mermaid_subgraph_repro_lr_places_client_left_and_export_right(self):
        code = """flowchart LR
  Client([AI Agent]) --> Gateway[FastMCP]
  subgraph Engine[Scene Engine]
    Gateway --> Graph[SceneState]
    Graph --> Router[Manhattan A*]
    Graph --> AutoFix{Auto-Fix 5-Phase}
  end
  AutoFix --> Export[(PNG / SVG / JSON)]"""

        service = SceneService()
        server = create_server(service, toolset="full")
        async with Client(server) as client:
            res = await client.call_tool("generate_diagram", {"format": "mermaid", "mermaid_code": code})
        self.assertFalse(res.is_error)
        payload = json.loads(res.content[0].text)
        node_map = payload["node_map"]
        frame_id = payload["cluster_map"]["Engine"]

        doc = service.state.document()
        by_id = {e["id"]: e for e in doc["elements"] if not e.get("isDeleted")}
        engine_frame = by_id[frame_id]
        client_el = by_id[node_map["Client"]["element_id"]]
        gateway_el = by_id[node_map["Gateway"]["element_id"]]
        graph_el = by_id[node_map["Graph"]["element_id"]]
        router_el = by_id[node_map["Router"]["element_id"]]
        autofix_el = by_id[node_map["AutoFix"]["element_id"]]
        export_el = by_id[node_map["Export"]["element_id"]]

        # Client strictly left of Scene Engine frame; Export strictly right of Scene Engine frame
        self.assertLess(client_el["x"] + client_el["width"], engine_frame["x"])
        self.assertGreater(export_el["x"], engine_frame["x"] + engine_frame["width"])

        # Monotonic X order along flow
        self.assertLess(client_el["x"], gateway_el["x"])
        self.assertLess(gateway_el["x"], graph_el["x"])
        self.assertLess(graph_el["x"], router_el["x"])
        self.assertLess(graph_el["x"], autofix_el["x"])
        self.assertLess(autofix_el["x"], export_el["x"])

        # No overlap between frame and outside nodes, and no arrow crossings
        self.assertFalse(_boxes_overlap(_el_box(engine_frame), _el_box(client_el)))
        self.assertFalse(_boxes_overlap(_el_box(engine_frame), _el_box(export_el)))
        diag = check_diagram_geometry(doc)
        self.assertEqual(diag["overlap_count"], 0)
        self.assertEqual(diag["containment_violations"], [])
        self.assertEqual(diag["connector_collision_count"], 0)
        _assert_no_arrow_crossings(self, doc["elements"])

    def test_mermaid_subgraph_top_to_bottom_orders_vertical_axis(self):
        code = """flowchart TD
  Client([AI Agent]) --> Gateway[FastMCP]
  subgraph Engine[Scene Engine]
    Gateway --> Graph[SceneState]
    Graph --> Router[Manhattan A*]
    Graph --> AutoFix{Auto-Fix 5-Phase}
  end
  AutoFix --> Export[(PNG / SVG / JSON)]"""

        service = SceneService()
        res = service.draw_mermaid(code)
        node_map = res["node_map"]
        frame_id = res["cluster_map"]["Engine"]
        doc = service.state.document()
        by_id = {e["id"]: e for e in doc["elements"] if not e.get("isDeleted")}

        engine_frame = by_id[frame_id]
        client_el = by_id[node_map["Client"]["element_id"]]
        gateway_el = by_id[node_map["Gateway"]["element_id"]]
        graph_el = by_id[node_map["Graph"]["element_id"]]
        autofix_el = by_id[node_map["AutoFix"]["element_id"]]
        export_el = by_id[node_map["Export"]["element_id"]]

        self.assertLess(client_el["y"] + client_el["height"], engine_frame["y"])
        self.assertGreater(export_el["y"], engine_frame["y"] + engine_frame["height"])
        self.assertLess(client_el["y"], gateway_el["y"])
        self.assertLess(gateway_el["y"], graph_el["y"])
        self.assertLess(graph_el["y"], autofix_el["y"])
        self.assertLess(autofix_el["y"], export_el["y"])

        self.assertFalse(_boxes_overlap(_el_box(engine_frame), _el_box(client_el)))
        self.assertFalse(_boxes_overlap(_el_box(engine_frame), _el_box(export_el)))
        _assert_no_arrow_crossings(self, doc["elements"])

    def test_node_before_cluster_after_cluster_and_both(self):
        clusters = [{"id": "c1", "label": "Core"}]
        # Before only
        pos, frames = clustered_layout(
            nodes=[
                {"id": "a", "label": "Entry", "shape": "rectangle"},
                {"id": "x", "label": "Inside", "shape": "rectangle", "cluster": "c1"},
            ],
            edges=[{"source": "a", "target": "x"}],
            clusters=clusters,
            direction="horizontal",
        )
        by_id = {n["id"]: n for n in pos}
        f = frames[0]
        self.assertLess(by_id["a"]["x"] + by_id["a"]["w"], f["x"])

        # After only
        pos, frames = clustered_layout(
            nodes=[
                {"id": "x", "label": "Inside", "shape": "rectangle", "cluster": "c1"},
                {"id": "b", "label": "Exit", "shape": "rectangle"},
            ],
            edges=[{"source": "x", "target": "b"}],
            clusters=clusters,
            direction="horizontal",
        )
        by_id = {n["id"]: n for n in pos}
        f = frames[0]
        self.assertGreater(by_id["b"]["x"], f["x"] + f["w"])

        # Both (vertical)
        pos, frames = clustered_layout(
            nodes=[
                {"id": "a", "label": "Top", "shape": "rectangle"},
                {"id": "x", "label": "Inside", "shape": "rectangle", "cluster": "c1"},
                {"id": "b", "label": "Bottom", "shape": "rectangle"},
            ],
            edges=[{"source": "a", "target": "x"}, {"source": "x", "target": "b"}],
            clusters=clusters,
            direction="vertical",
        )
        by_id = {n["id"]: n for n in pos}
        f = frames[0]
        self.assertLess(by_id["a"]["y"] + by_id["a"]["h"], f["y"])
        self.assertGreater(by_id["b"]["y"], f["y"] + f["h"])

    def test_multiple_clusters_with_inter_cluster_edges(self):
        service = SceneService()
        res = service.draw_graph(
            nodes=[
                {"id": "ingress", "label": "Ingress"},
                {"id": "gw", "label": "Gateway", "cluster": "api"},
                {"id": "auth", "label": "Auth", "cluster": "api"},
                {"id": "worker", "label": "Worker", "cluster": "data"},
                {"id": "db", "label": "Postgres", "cluster": "data"},
                {"id": "egress", "label": "Webhook"},
            ],
            edges=[
                {"source": "ingress", "target": "gw"},
                {"source": "gw", "target": "auth"},
                {"source": "auth", "target": "worker"},
                {"source": "worker", "target": "db"},
                {"source": "db", "target": "egress"},
            ],
            clusters=[
                {"id": "data", "label": "Data Tier"},
                {"id": "api", "label": "API Tier"},
            ],
            direction="horizontal",
        )
        doc = service.state.document()
        by_id = {e["id"]: e for e in doc["elements"] if not e.get("isDeleted")}
        f_api = by_id[res["cluster_map"]["api"]]
        f_data = by_id[res["cluster_map"]["data"]]
        n_in = by_id[res["node_map"]["ingress"]["element_id"]]
        n_out = by_id[res["node_map"]["egress"]["element_id"]]

        # Even though clusters were listed [data, api], edges force ingress -> api -> data -> egress
        self.assertLess(n_in["x"] + n_in["width"], f_api["x"])
        self.assertLess(f_api["x"] + f_api["width"], f_data["x"])
        self.assertLess(f_data["x"] + f_data["width"], n_out["x"])
        self.assertFalse(_boxes_overlap(_el_box(f_api), _el_box(f_data)))
        _assert_no_arrow_crossings(self, doc["elements"])

    def test_collapsed_cluster_cycle_acyclic_at_node_level(self):
        """A -> cluster -> B -> cluster collapses to a cycle on the cluster graph but must lay out cleanly."""
        service = SceneService()
        res = service.draw_graph(
            nodes=[
                {"id": "A", "label": "Client"},
                {"id": "c_in", "label": "Ingress", "cluster": "svc"},
                {"id": "B", "label": "External Check"},
                {"id": "c_out", "label": "Finalize", "cluster": "svc"},
            ],
            edges=[
                {"source": "A", "target": "c_in"},
                {"source": "c_in", "target": "B"},
                {"source": "B", "target": "c_out"},
            ],
            clusters=[{"id": "svc", "label": "Service"}],
            direction="horizontal",
            cycle_fallback=False,
        )
        doc = service.state.document()
        by_id = {e["id"]: e for e in doc["elements"] if not e.get("isDeleted")}
        f_svc = by_id[res["cluster_map"]["svc"]]
        n_a = by_id[res["node_map"]["A"]["element_id"]]
        n_b = by_id[res["node_map"]["B"]["element_id"]]

        self.assertLess(n_a["x"] + n_a["width"], f_svc["x"])
        self.assertLess(f_svc["x"] + f_svc["width"], n_b["x"])
        self.assertFalse(_boxes_overlap(_el_box(n_a), _el_box(f_svc)))
        self.assertFalse(_boxes_overlap(_el_box(n_b), _el_box(f_svc)))
        self.assertFalse(_boxes_overlap(_el_box(n_a), _el_box(n_b)))
        _assert_no_arrow_crossings(self, doc["elements"])

    def test_no_clusters_matches_layered_layout_behaviour(self):
        nodes = [
            {"id": "a", "label": "Client", "shape": "rectangle"},
            {"id": "b", "label": "Gateway", "shape": "rectangle"},
            {"id": "c", "label": "Store", "shape": "rectangle"},
        ]
        edges = [{"source": "a", "target": "b"}, {"source": "b", "target": "c"}]
        pos_layered = layered_layout(nodes, edges, direction="horizontal")
        pos_clustered, frames = clustered_layout(nodes, edges, clusters=[], direction="horizontal")
        self.assertEqual(frames, [])
        self.assertEqual(
            [(n["id"], n["x"], n["y"], n["w"], n["h"], n["label"]) for n in pos_clustered],
            [(n["id"], n["x"], n["y"], n["w"], n["h"], n["label"]) for n in pos_layered],
        )
        self.assertTrue(all(n.get("frame_id") is None for n in pos_clustered))

    def test_empty_cluster_alongside_connected_graph_does_not_overlap(self):
        pos, frames = clustered_layout(
            nodes=[
                {"id": "a", "label": "Start", "shape": "rectangle"},
                {"id": "x", "label": "Worker", "shape": "rectangle", "cluster": "c1"},
                {"id": "b", "label": "End", "shape": "rectangle"},
            ],
            edges=[{"source": "a", "target": "x"}, {"source": "x", "target": "b"}],
            clusters=[
                {"id": "c1", "label": "Active"},
                {"id": "empty", "label": "Reserved"},
            ],
            direction="horizontal",
        )
        by_id = {n["id"]: n for n in pos}
        f_active = next(f for f in frames if f["id"] == "c1")
        f_empty = next(f for f in frames if f["id"] == "empty")

        self.assertLess(by_id["a"]["x"] + by_id["a"]["w"], f_active["x"])
        self.assertGreater(by_id["b"]["x"], f_active["x"] + f_active["w"])
        self.assertGreater(f_empty["w"], 0)
        self.assertGreater(f_empty["h"], 0)
        for item in [by_id["a"], by_id["b"], f_active]:
            box_item = (item["x"], item["y"], item["x"] + item["w"], item["y"] + item["h"])
            box_empty = (f_empty["x"], f_empty["y"], f_empty["x"] + f_empty["w"], f_empty["y"] + f_empty["h"])
            self.assertFalse(_boxes_overlap(box_item, box_empty))


if __name__ == "__main__":
    unittest.main()
