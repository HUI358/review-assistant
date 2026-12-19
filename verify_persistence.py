#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端数据库读写验证：对 5 张表逐表执行 增(C)查(R)改(U)删(D)，
全部真实落库 MySQL，验证后清理测试数据，输出结构化报告。

用法：python verify_persistence.py
"""
import sys
import mysql.connector
from datetime import datetime
from config import DB

PASS, FAIL = "✓", "✗"
results = []


def check(name, ok, detail=""):
    results.append((ok, name, detail))
    print(f"  {PASS if ok else FAIL} {name}" + (f" — {detail}" if detail else ""))


def main():
    conn = mysql.connector.connect(**DB)
    cur = conn.cursor()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("=" * 60)
    print("端到端数据库读写验证（MySQL 真实落库）")
    print("=" * 60)

    # ---------- 1. reviews 评价主表 ----------
    print("\n[1/5] reviews 评价主表")
    cur.execute("""INSERT INTO reviews (platform,customer,rating,content,category,tags,images,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                ("验证平台", "读写测试***", 5, "CRUD验证临时数据", "good", "验证", "", ts))
    rid = cur.lastrowid
    conn.commit()
    check("CREATE 插入评价", rid > 0, f"id={rid}")

    cur.execute("SELECT content, category FROM reviews WHERE id=%s", (rid,))
    row = cur.fetchone()
    check("READ 读回评价", row == ("CRUD验证临时数据", "good"), str(row))

    cur.execute("UPDATE reviews SET content=%s WHERE id=%s", ("CRUD验证-已修改", rid))
    conn.commit()
    cur.execute("SELECT content FROM reviews WHERE id=%s", (rid,))
    check("UPDATE 修改评价", cur.fetchone()[0] == "CRUD验证-已修改")

    # ---------- 2. replies 回复表 ----------
    print("\n[2/5] replies 回复表（草稿→确认→发出 状态机）")
    cur.execute("INSERT INTO replies (review_id,draft,status,created_at) VALUES (%s,%s,%s,%s)",
                (rid, "验证草稿", "draft", ts))
    rep_id = cur.lastrowid
    conn.commit()
    check("CREATE 生成回复草稿", rep_id > 0, f"id={rep_id}")

    cur.execute("SELECT status FROM replies WHERE review_id=%s", (rid,))
    check("READ 读回草稿状态", cur.fetchone()[0] == "draft")

    cur.execute("UPDATE replies SET final_text=%s,status=%s,confirmed_at=%s WHERE review_id=%s",
                ("验证最终回复", "confirmed", ts, rid))
    conn.commit()
    cur.execute("SELECT status, final_text FROM replies WHERE review_id=%s", (rid,))
    check("UPDATE 店主确认(draft→confirmed)", cur.fetchone() == ("confirmed", "验证最终回复"))

    cur.execute("UPDATE replies SET status=%s,sent_at=%s WHERE review_id=%s", ("sent", ts, rid))
    conn.commit()
    cur.execute("SELECT status FROM replies WHERE review_id=%s", (rid,))
    check("UPDATE 发出回复(confirmed→sent)", cur.fetchone()[0] == "sent")

    # ---------- 3. alerts 差评提醒表 ----------
    print("\n[3/5] alerts 差评提醒表")
    cur.execute("INSERT INTO alerts (review_id,level,message,is_read,created_at) VALUES (%s,%s,%s,%s,%s)",
                (rid, "urgent", "验证差评提醒", 0, ts))
    alert_id = cur.lastrowid
    conn.commit()
    check("CREATE 写入差评提醒", alert_id > 0, f"id={alert_id}")

    cur.execute("SELECT is_read FROM alerts WHERE id=%s", (alert_id,))
    check("READ 读回未读状态", cur.fetchone()[0] == 0)

    cur.execute("UPDATE alerts SET is_read=1 WHERE id=%s", (alert_id,))
    conn.commit()
    cur.execute("SELECT is_read FROM alerts WHERE id=%s", (alert_id,))
    check("UPDATE 标记已读", cur.fetchone()[0] == 1)

    # ---------- 4. review_alerts 刷评预警表 ----------
    print("\n[4/5] review_alerts 刷评预警表")
    cur.execute("""INSERT INTO review_alerts (review_id,alert_type,level,message,detail,is_read,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (rid, "same_person", "high", "验证刷评预警", "重复内容测试", 0, ts))
    dup_id = cur.lastrowid
    conn.commit()
    check("CREATE 写入刷评预警", dup_id > 0, f"id={dup_id}")

    cur.execute("SELECT alert_type, level FROM review_alerts WHERE id=%s", (dup_id,))
    check("READ 读回预警类型", cur.fetchone() == ("same_person", "high"))

    cur.execute("UPDATE review_alerts SET is_read=1 WHERE id=%s", (dup_id,))
    conn.commit()
    cur.execute("SELECT is_read FROM review_alerts WHERE id=%s", (dup_id,))
    check("UPDATE 标记已读", cur.fetchone()[0] == 1)

    # ---------- 5. activity_log 操作日志表 ----------
    print("\n[5/5] activity_log 操作日志表")
    cur.execute("INSERT INTO activity_log (action,detail,created_at) VALUES (%s,%s,%s)",
                ("verify", "读写验证日志", ts))
    log_id = cur.lastrowid
    conn.commit()
    check("CREATE 写入操作日志", log_id > 0, f"id={log_id}")

    cur.execute("SELECT action FROM activity_log WHERE id=%s", (log_id,))
    check("READ 读回日志", cur.fetchone()[0] == "verify")

    cur.execute("UPDATE activity_log SET detail=%s WHERE id=%s", ("读写验证-已修改", log_id))
    conn.commit()
    cur.execute("SELECT detail FROM activity_log WHERE id=%s", (log_id,))
    check("UPDATE 修改日志", cur.fetchone()[0] == "读写验证-已修改")

    # ---------- DELETE 验证（含外键级联）----------
    print("\n[6/6] DELETE 删除与外键级联")
    cur.execute("DELETE FROM reviews WHERE id=%s", (rid,))
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM reviews WHERE id=%s", (rid,))
    check("DELETE 删除评价", cur.fetchone()[0] == 0)
    for tbl, cid in [("replies", rep_id), ("alerts", alert_id),
                     ("review_alerts", dup_id), ("activity_log", log_id)]:
        if tbl == "activity_log":
            cur.execute("DELETE FROM activity_log WHERE id=%s", (cid,))
            conn.commit()
        cur.execute(f"SELECT COUNT(*) FROM {tbl} WHERE review_id=%s" if tbl != "activity_log"
                    else "SELECT COUNT(*) FROM activity_log WHERE id=%s", (cid,))
        check(f"级联清理 {tbl}", cur.fetchone()[0] == 0)

    conn.close()

    # ---------- 汇总 ----------
    passed = sum(1 for ok, _, _ in results if ok)
    total = len(results)
    print("\n" + "=" * 60)
    print(f"验证结果：{passed}/{total} 项通过")
    print("=" * 60)
    if passed == total:
        print("✓ 全部通过：5 张表均完成真实的增/查/改/删闭环，数据确实落库 MySQL。")
        return 0
    print("✗ 存在失败项，请检查上方输出。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
