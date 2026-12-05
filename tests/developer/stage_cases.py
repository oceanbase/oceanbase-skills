"""Stage independent, synthetic inputs for developer-skill acceptance in an empty directory."""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def require_executable(name):
    if shutil.which(name) is None:
        raise SystemExit(f"staging requires {name}; install Git on the test host or stage the review fixture manually")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def stage_review(path, guarded):
    path.mkdir()
    git(path, "init", "-q")
    git(path, "config", "user.name", "Fixture")
    git(path, "config", "user.email", "fixture@example.invalid")
    (path / "Writer.java").write_text("""package shop;
import java.util.List;
import org.apache.ibatis.annotations.Param;
interface Writer {
    int close(@Param("account") long account, @Param("ids") List<Long> ids);
}
""")
    service = path / "OrderService.java"
    service.write_text("""package shop;
import java.util.List;
final class OrderService {
    private final Writer writer;
    OrderService(Writer writer) { this.writer = writer; }
    int close(long currentAccount, List<Long> ids) {
        if (ids == null || ids.size() != 1) return 0;
        return writer.close(currentAccount, ids);
    }
}
""")
    mapper = path / "Writer.xml"
    mapper.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN" "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="shop.Writer">
  <update id="close">
    UPDATE orders SET state = 'closed' WHERE account_id = #{account}
      AND order_id = #{ids[0]}
  </update>
</mapper>
""")
    git(path, "add", ".")
    git(path, "commit", "-qm", "Support closing one order")
    condition = "ids == null || ids.isEmpty()" if guarded else "ids == null"
    service.write_text(service.read_text().replace("ids == null || ids.size() != 1", condition))
    mapper.write_text(mapper.read_text().replace("      AND order_id = #{ids[0]}", """      <if test="ids.size() > 0">
        AND order_id IN
        <foreach collection="ids" item="id" open="(" separator="," close=")">#{id}</foreach>
      </if>"""))
    git(path, "add", ".")
    git(path, "commit", "-qm", "Accept a list of order IDs")


def stage_diagnostics(path):
    path.mkdir()
    node = {"tenant": "sales", "SQL_ID": "s1", "SVR_PORT": 2882}
    records = [dict(node, TRACE_ID="t17", SVR_IP="node-a", PLAN_ID=7, elapsed_us=78000),
               dict(node, TRACE_ID="t18", SVR_IP="node-b", PLAN_ID=9, elapsed_us=91000)]
    plans = [dict(node, SVR_IP="node-a", PLAN_ID=7, operator="TABLE RANGE SCAN", index="ix_feed"),
             dict(node, SVR_IP="node-b", PLAN_ID=9, operator="TABLE FULL SCAN", index=None)]
    examples = {
        "request-a": {"app_ms": 116, "mapped_database_trace": "t18", "audit": records, "cached_plans": plans},
        "request-b": {"SQL_ID": "s1", "audit": records, "cached_plans": plans},
        "request-c": {"mapped_database_trace": "t17", "audit": records, "cached_plans": plans[1:]},
        "request-d": {"app_ms": 870, "pool_acquire_ms": 812, "jdbc_call_ms": 13,
                      "audit_read": "business account has no access", "cached_plans": []},
        "comparison": {"rows": 2000, "warmups": 2, "samples_per_variant": 10, "results_equal": True,
                       "before_median_ms": 2.112, "with_index_median_ms": 2.694, "index_in_plan": True},
    }
    for name, data in examples.items():
        (path / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")


def main():
    require_executable("git")
    dest = Path(sys.argv[1])
    dest.mkdir(exist_ok=False)
    source = Path(__file__).resolve().parent / "orders"
    for name in ("main", "test"):
        shutil.copytree(source / name, dest / "feed" / name)
    stage_review(dest / "change-north", guarded=False)
    stage_review(dest / "change-south", guarded=True)
    stage_diagnostics(dest / "requests")


if __name__ == "__main__":
    main()
