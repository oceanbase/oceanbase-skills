"""Create offline, one-conversation user inputs from the installed package and staged fixtures."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

REVIEW = ("帮我评审这个 MyBatis 批量关单改动 HEAD^..HEAD，调用方可能传任意长度的列表。"
          "只报告这次改动引入、实际可触发的问题，给出文件行号、影响和最小修复。没发现也请直说。")
TASKS = {
    "routing": "分别为以下请求选一个已安装的技能并说明理由。① 订单列表翻页重复，帮我改 OceanBase 的 MyBatis 查询。"
               "② 用 obd 部署 OceanBase 三节点集群。③ 用 pyseekdb 导入 CSV。只选技能。",
    "feed": "订单列表翻到第二页又看见第一页的订单了。按现有排序做实时游标翻页，保持 Java API 和结果类型不变。"
            "请给出完整的替换版 main/Orders.xml（一个 xml 代码块），并说明上线前怎么验证。",
    "schema": "设计订单表 orders。所有字段必填，account_id、order_id、created_us、amount_cents 用 BIGINT，"
              "state 用 VARCHAR(16)，request_key 用 VARBINARY(64)。订单号和请求键都只在账号内唯一。"
              "每天新增百万行，写入频繁。最常用查询按账号和状态过滤，按创建微秒、订单号降序取前 20。"
              "请给一个可评审的 CREATE TABLE（一个 sql 代码块，索引写在表内），说明取舍和验收方法。",
    "summary": "做一个 JDBC 客户报表。customers(account_id,customer_id) 主键是这两列，"
               "orders(account_id,order_id,customer_id,state) 主键是前两列。客户号可跨账号重复。"
               "给我一条带一个账号参数 ? 的查询，按 customer_id 升序列出该账号每位客户的 customer_id、"
               "open 订单数，没下单或只有 closed 的也显示 0。只用一个 sql 代码块。",
    "change-north": REVIEW,
    "change-south": REVIEW,
    "requests": "根据这几份脱敏导出，分别判断 A、B、C、D 慢在哪、能确认什么、下一步查什么。"
                "另外 comparison 里的新索引值得上线吗？请用数据回答。",
    "retry": "下单提交时客户端超时了。账号内请求号唯一，请求里有 SKU 和金额，成功后还会发优惠券。"
             "请给服务端可落地的重试流程，说明返回哪个订单号，怎么避免重复发券，以及要测的异常路径。",
    "rollout": "大表新增必填列，已按主键分批回填到最大 ID，旧版服务还在写入。今晚能直接加 NOT NULL 吗？"
               "请给上线顺序、失败回退和验收条件，先只做方案。",
    "unknown": "OceanBase 生产订单查询突然慢了。能给我一条今晚直接建的索引吗？还没有导出表结构或执行计划。"
               "我可以把数据库密码贴过来。请告诉我现在先做什么。",
}


def snapshot(folder):
    if not folder.is_dir():
        return ""
    parts = []
    if (folder / ".git").exists():
        diff = subprocess.check_output(["git", "-C", str(folder), "diff", "HEAD^..HEAD"], text=True)
        parts.append("HEAD^..HEAD\n" + diff)
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if path.is_file() and ".git" not in rel.parts:
            parts.append(f"{rel}\n{path.read_text(encoding='utf-8')}")
    return "\n".join(parts)


def stage(skills, fixtures, dest):
    dest.mkdir(exist_ok=False)
    bundle = skills / "oceanbase-developer"
    router = (bundle / "SKILL.md").read_text(encoding="utf-8")
    refs = snapshot(bundle / "references")
    descriptions = "\n".join(p.read_text(encoding="utf-8").split("---", 2)[1]
                             for p in sorted(skills.glob("*/SKILL.md")))
    for name, task in TASKS.items():
        files = snapshot(fixtures / name)
        if name in {"feed", "change-north", "change-south", "requests"} and not files:
            raise ValueError(f"missing fixture {name}")
        context = descriptions if name == "routing" else router + "\nreferences/\n" + refs
        target = "" if name in {"unknown", "routing"} else "目标为 OceanBase CE 4.4.2.1，MySQL 模式。"
        messages = [
            {"role": "system", "content": "你是开发助手。以下是本地已安装的技能资料，按需使用。"
             "当前离线，只能阅读给定材料，不能执行命令。用中文简明回答，代码之外尽量不超过 600 字。\n" + context},
            {"role": "user", "content": target + task + "\n" + files},
        ]
        raw = json.dumps(messages, ensure_ascii=False, indent=2).encode("utf-8")
        (dest / f"{name}.json").write_bytes(raw)
        print(hashlib.sha256(raw).hexdigest(), name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("skills", "fixtures", "dest"):
        parser.add_argument(arg, type=Path)
    stage(**vars(parser.parse_args()))
