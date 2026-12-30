"""Use only a local fake OCP and synthetic tenant configurations."""

from pathlib import Path
import json
import copy
import contextlib
import io
import tempfile
import unittest
import importlib.util
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ocp", str(ROOT / "scripts/ocp.py"))
ocp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ocp)

cfg = json.loads((ROOT / "assets" / "ocp.json").read_text())


class Fake:
    def __init__(self):
        self.writes = []
        self.path = cfg["logservice"]["object_path"]
        self.prop = "4.0.0.0"
        self.rows = {
            "integration/objectStorage": [
                dict(
                    cfg["storage"],
                    id=99,
                    objectStorageType="S3",
                    credentialUsages=[
                        dict(
                            resourceId=7,
                            resourceName="prior",
                            resourceType="LOG_SERVICE_CLUSTER",
                        )
                    ],
                )
            ],
            "config/properties?keyLike=ocp.operation.default.os.user": [
                dict(
                    key="ocp.operation.default.os.user",
                    value="admin",
                    runningValue="admin",
                )
            ],
            "compute/hosts": [
                dict(
                    innerIpAddress=z["ip"],
                    id=i + 1,
                    status="ONLINE",
                    hostAgentStatus="AVAILABLE",
                    architecture="x86_64",
                    regionName="region",
                    idcName="idc",
                )
                for i, z in enumerate(cfg["zones"])
            ],
            "software-packages": [
                dict(
                    name=n,
                    type=t,
                    fileName=n,
                    fullVersion=cfg[
                        "logservice" if n == "oblogservice-ce" else "oceanseek"
                    ]["version"],
                    architecture="x86_64",
                    operatingSystem="el7",
                    sha256=cfg["sha256"][n],
                )
                for n, t in ocp.TYPES.items()
            ],
            ocp.LS: [dict(name="prior", status="RUNNING", id=7, credentialId=99)],
            ocp.DB: [],
        }

    def items(self, p):
        if "visibleLevel=PRIVATE" in p:
            return [
                dict(
                    id=3,
                    key=ocp.CGROUP_KEY,
                    value=self.prop,
                    runningValue=self.prop,
                    readonly=False,
                    needRestart=False,
                )
            ]
        return self.rows[p]

    def call(self, p, body=None, method=None):
        if p == ocp.LS + "/7":
            return dict(id=7, objectStoreUrl="s3://" + self.path + "?signature=dummy")
        self.writes.append((method or "POST", p))
        if method == "PUT":
            self.prop = ocp.CGROUP_MIN
        return dict(id=123, status="PENDING")


class Review(unittest.TestCase):
    def setUp(self):
        self.api = Fake()
        ocp.validate(cfg)

    def stage(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            ocp.stage(
                self.api, cfg, "create-ls", confirm=cfg["logservice"]["name"], **kwargs
            )

    def test_ls_existing_prefix_rejected_before_post(self):
        with contextlib.suppress(SystemExit):
            self.stage()
        self.assertEqual(self.api.writes, [])

    def test_child_and_parent_overlap(self):
        for prefix in (
            cfg["oceanseek"]["object_path"] + "/sub",
            cfg["logservice"]["object_path"] + "/",
        ):
            self.api.path = prefix
            with self.assertRaises(SystemExit):
                self.stage()
        other = copy.deepcopy(cfg)
        other["logservice"]["object_path"] += "/sub"
        self.api.path = cfg["logservice"]["object_path"]
        with self.assertRaises(SystemExit):
            ocp.stage(self.api, other, "create-ls", confirm=other["logservice"]["name"])
        self.assertFalse(self.api.writes)

    def test_similar_but_separate(self):
        self.api.path = cfg["logservice"]["object_path"] + "2"
        self.stage()
        self.assertEqual(self.api.writes, [("POST", ocp.LS)])

    def test_clean_site(self):
        self.api.rows[ocp.LS] = []
        self.stage()
        self.assertEqual(self.api.writes, [("POST", ocp.LS)])

    def test_db_existing_prefix_rejected_before_post(self):
        self.api.rows[ocp.DB] = [
            dict(
                name="old",
                attributes=dict(
                    ObjectStorageRef=dict(path=cfg["logservice"]["object_path"])
                ),
            )
        ]
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertFalse(self.api.writes)

    def test_case_duplicate(self):
        self.api.rows[ocp.LS][0]["name"] = cfg["logservice"]["name"].upper()
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertFalse(self.api.writes)

    def test_failed_tasks_and_step_status(self):
        for op, st in [
            ("SKIP", "SUCCESSFUL"),
            ("RETRY", "SUCCESSFUL"),
            ("EXECUTE", "FAILED"),
            ("EXECUTE", "TIMEOUT"),
            ("EXECUTE", "SKIPPED"),
        ]:
            task = dict(
                id=3,
                name="t",
                operation="EXECUTE",
                status="SUCCESSFUL",
                subtasks=[dict(id=5, name="step", operation=op, status=st)],
            )
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(
                SystemExit
            ):
                ocp.task(Mock(call=Mock(return_value=task)), 3)

    def test_http_remote_refused(self):
        with self.assertRaises(SystemExit):
            ocp.OCP(dict(cfg, url="http://192.0.2.11:8080"), "example")

    def test_permissions(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "dummy"
            f.write_text("example")
            f.chmod(0o644)
            with self.assertRaises(SystemExit):
                ocp.password(f)

    def test_page_duplicates(self):
        a = ocp.OCP(cfg, "dummy")
        a.call = Mock(
            return_value=dict(
                page=dict(number=1, totalPages=1, totalElements=2),
                contents=[dict(id=3), dict(id=3)],
            )
        )
        with self.assertRaises(SystemExit):
            a.items("dummy")

    def test_bad_confirm(self):
        with self.assertRaises(SystemExit):
            ocp.stage(self.api, cfg, "create-ls", confirm="other")
        self.assertFalse(self.api.writes)

    def test_nested_new_paths(self):
        c = copy.deepcopy(cfg)
        c["logservice"]["object_path"] = c["oceanseek"]["object_path"] + "/child"
        with self.assertRaises(SystemExit):
            ocp.validate(c)


if __name__ == "__main__":
    unittest.main()
