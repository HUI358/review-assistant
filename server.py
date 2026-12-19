#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外卖评价回复助手 - Flask 后端（真实 MySQL 持久化）"""
import re
import hashlib
import mysql.connector
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from openai import OpenAI
from config import (DB, OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL,
                    HOST, PORT, DEDUP_WINDOW_MINUTES)

app = Flask(__name__, static_folder="static", static_url_path="/static")
CORS(app)

llm = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL, timeout=40)


def get_db():
    if "db" not in g:
        g.db = mysql.connector.connect(**DB)
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db:
        db.close()


def rows(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def log(db, action, detail):
    cur = db.cursor()
    cur.execute("INSERT INTO activity_log (action, detail, created_at) VALUES (%s,%s,%s)",
                (action, detail, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    db.commit()


# ==================== 分类引擎 ====================
POSITIVE = ["好吃", "满意", "推荐", "惊艳", "收藏", "回购", "不错", "赞", "足", "新鲜", "正宗", "贴心", "实惠", "稳定", "好评", "精神", "治愈", "专业", "用心", "满分", "喜欢", " Closely"]
NEGATIVE = ["差", "难吃", "失望", "坑", "不会再", "异味", "头发", "漏汤", "坨", "凉了", "敷衍", "无语", "不好", "太咸", "错", "投诉", "退款", "不舒服", "久", "慢", "少", "严重", "垃圾", "坑人"]


def classify(rating, content):
    """评分优先 + 情感关键词校验，返回 (category, confidence, matched)"""
    score = 0
    matched = []
    for w in POSITIVE:
        if w in content:
            score += 1
            matched.append(w)
    for w in NEGATIVE:
        if w in content:
            score -= 1
            matched.append(w)

    if rating >= 4:
        base = "good"
    elif rating == 3:
        base = "medium"
    else:
        base = "bad"

    # 关键词与评分强烈冲突时微调（评分仍为主）
    if base == "good" and score <= -2:
        base = "medium"
    elif base == "bad" and score >= 2:
        base = "medium"

    confidence = 0.98 if abs(score) >= 2 else (0.95 if rating in (1, 5) else 0.92)
    return base, confidence, matched[:6]


# ==================== 查重引擎（刷评识别） ====================
def normalize_content(text):
    """归一化评价文本：去标点/空格/表情，用于相似度比对"""
    text = re.sub(r"[\s\W_]+", "", text, flags=re.UNICODE)
    return text.lower()


def content_hash(text):
    return hashlib.md5(normalize_content(text).encode("utf-8")).hexdigest()


def detect_duplicate(db, customer, content, window_minutes=DEDUP_WINDOW_MINUTES):
    """检测重复评价，返回 (alert_type, level, message, detail) 或 None
    规则1：同一顾客短时间内重复发布相同/高度相似内容
    规则2：相同内容在短时间内被不同顾客集中发布（>=3条）
    """
    cur = db.cursor()
    h = content_hash(content)
    norm = normalize_content(content)
    since = (datetime.now() - timedelta(minutes=window_minutes)).strftime("%Y-%m-%d %H:%M:%S")

    # 规则1：同一顾客 + 相同内容指纹
    cur.execute("""SELECT content FROM reviews WHERE customer=%s AND created_at>=%s""",
                (customer, since))
    same_customer = cur.fetchall()
    hit = sum(1 for (c,) in same_customer if content_hash(c) == h or
              (norm and normalize_content(c) and
               (norm in normalize_content(c) or normalize_content(c) in norm)))
    if hit >= 1:
        return ("same_person", "high",
                "【刷评预警】顾客「%s」%d分钟内重复发布相同内容（已出现%d次），疑似刷评，请核实。" % (customer, window_minutes, hit + 1),
                "重复内容：%s" % content[:60])

    # 规则2：不同顾客集中发布相同内容
    cur.execute("""SELECT customer, content FROM reviews WHERE created_at>=%s""", (since,))
    recent = cur.fetchall()
    same_content = [c for c, t in recent if content_hash(t) == h or
                    (norm and normalize_content(t) and
                     (norm in normalize_content(t) or normalize_content(t) in norm))]
    if len(same_content) >= 2:
        return ("bulk", "high",
                "【刷评预警】相同内容在%d分钟内集中出现（已出现%d条），疑似批量刷评，请核实。" % (window_minutes, len(same_content) + 1),
                "集中内容：%s | 涉及顾客：%s" % (content[:50], "、".join(same_content[:5])))
    return None


# ==================== 分类总结 API ====================
@app.route("/api/summary")
def api_summary():
    """按分类自动汇总：数量、占比、高频标签、典型评价"""
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM reviews")
    total = cur.fetchone()[0] or 1

    result = {}
    for cat in ["all", "good", "medium", "bad"]:
        if cat == "all":
            cur.execute("SELECT content, tags, rating FROM reviews")
        else:
            cur.execute("SELECT content, tags, rating FROM reviews WHERE category=%s", (cat,))
        data = cur.fetchall()

        tag_counts = {}
        for content, tags, rating in data:
            for t in (tags or "").split(","):
                t = t.strip()
                if t:
                    tag_counts[t] = tag_counts.get(t, 0) + 1
        top_tags = sorted(tag_counts.items(), key=lambda x: -x[1])[:8]

        # 典型评价：好评取最长正面评价，差评取最长负面评价
        typical = ""
        if data:
            pick = sorted(data, key=lambda x: len(x[0]), reverse=True)[0]
            typical = pick[0][:60]

        result[cat] = {
            "count": len(data),
            "ratio": round(len(data) * 100 / total),
            "top_tags": top_tags,
            "typical": typical,
        }
    return jsonify({"code": 0, "data": result})


# ==================== 评价 API ====================
@app.route("/api/stats")
def api_stats():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT category, COUNT(*) FROM reviews GROUP BY category")
    cats = dict(cur.fetchall())
    cur.execute("SELECT status, COUNT(*) FROM replies GROUP BY status")
    reps = dict(cur.fetchall())
    cur.execute("SELECT COUNT(*) FROM alerts WHERE is_read=0")
    unread = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM review_alerts WHERE is_read=0")
    unread_dup = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM reviews WHERE images<>''")
    with_images = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM reviews")
    total = cur.fetchone()[0]
    return jsonify({"code": 0, "data": {
        "total": total,
        "good": cats.get("good", 0), "medium": cats.get("medium", 0), "bad": cats.get("bad", 0),
        "draft": reps.get("draft", 0), "confirmed": reps.get("confirmed", 0), "sent": reps.get("sent", 0),
        "unread_alerts": unread,
        "unread_dup_alerts": unread_dup,
        "with_images": with_images,
    }})


@app.route("/api/reviews")
def api_reviews():
    category = request.args.get("category", "")
    search = request.args.get("search", "").strip()
    limit = min(int(request.args.get("limit", 100)), 300)
    db = get_db()
    cur = db.cursor()
    sql = """SELECT r.id, r.platform, r.customer, r.rating, r.content, r.category, r.tags, r.images,
                    r.created_at, rp.id AS reply_id, rp.status AS reply_status, rp.draft, rp.final_text
             FROM reviews r LEFT JOIN replies rp ON rp.review_id=r.id WHERE 1=1"""
    args = []
    if category:
        sql += " AND r.category=%s"
        args.append(category)
    if search:
        sql += " AND (r.content LIKE %s OR r.tags LIKE %s)"
        args += ["%" + search + "%", "%" + search + "%"]
    sql += " ORDER BY r.created_at DESC LIMIT %s"
    args.append(limit)
    cur.execute(sql, args)
    return jsonify({"code": 0, "data": rows(cur)})


@app.route("/api/review/<int:rid>")
def api_review_detail(rid):
    db = get_db()
    cur = db.cursor()
    cur.execute("""SELECT r.*, rp.id AS reply_id, rp.draft, rp.final_text, rp.status AS reply_status,
                          rp.confirmed_at, rp.sent_at
                   FROM reviews r LEFT JOIN replies rp ON rp.review_id=r.id WHERE r.id=%s""", (rid,))
    data = rows(cur)
    if not data:
        return jsonify({"code": 404, "msg": "not found"}), 404
    cur.execute("SELECT * FROM alerts WHERE review_id=%s ORDER BY created_at DESC", (rid,))
    data[0]["alerts"] = rows(cur)
    return jsonify({"code": 0, "data": data[0]})


@app.route("/api/reviews/import", methods=["POST"])
def api_import():
    """导入评价：自动分类 + 生成回复草稿 + 差评提醒"""
    d = request.json
    content = d.get("content", "").strip()
    rating = int(d.get("rating", 3))
    platform = d.get("platform", "美团外卖")
    customer = d.get("customer", "匿名用户") + "***"
    if not content or not (1 <= rating <= 5):
        return jsonify({"code": 400, "msg": "content 与 rating(1-5) 必填"}), 400

    category, confidence, matched = classify(rating, content)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    images = d.get("images", "")
    if isinstance(images, list):
        images = ",".join(images)

    db = get_db()
    cur = db.cursor()

    # 查重检测（在插入前，检测历史相似评价）
    dup = detect_duplicate(db, customer, content)

    cur.execute("""INSERT INTO reviews (platform, customer, rating, content, category, tags, images, created_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (platform, customer, rating, content, category, ",".join(matched), images, now))
    rid = cur.lastrowid

    draft = generate_reply_draft(content, rating, category)
    cur.execute("INSERT INTO replies (review_id, draft, status, created_at) VALUES (%s,%s,%s,%s)",
                (rid, draft, "draft", now))

    if category == "bad":
        cur.execute("INSERT INTO alerts (review_id, level, message, created_at) VALUES (%s,%s,%s,%s)",
                    (rid, "urgent", "【差评提醒】%s · %s星：%s" % (platform, rating, content[:40]), now))

    # 写入刷评预警
    if dup:
        cur.execute("""INSERT INTO review_alerts (review_id,alert_type,level,message,detail,is_read,created_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (rid, dup[0], dup[1], dup[2], dup[3], 0, now))

    db.commit()
    log(db, "import", "导入评价 #%d，分类=%s，置信度%.0f%%%s" %
        (rid, category, confidence * 100, "，触发刷评预警" if dup else ""))
    return jsonify({"code": 0, "data": {
        "id": rid, "category": category, "confidence": confidence,
        "matched": matched, "draft": draft, "alert": category == "bad",
        "dup_alert": {"type": dup[0], "message": dup[2]} if dup else None
    }})


@app.route("/api/review/<int:rid>/reclassify", methods=["POST"])
def api_reclassify(rid):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT rating, content FROM reviews WHERE id=%s", (rid,))
    row = cur.fetchone()
    if not row:
        return jsonify({"code": 404}), 404
    category, confidence, matched = classify(row[0], row[1])
    cur.execute("UPDATE reviews SET category=%s, tags=%s WHERE id=%s", (category, ",".join(matched), rid))
    db.commit()
    log(db, "reclassify", "评价 #%d 重新分类 -> %s" % (rid, category))
    return jsonify({"code": 0, "data": {"category": category, "confidence": confidence}})


# ==================== 回复 API ====================
def generate_reply_draft(content, rating, category):
    """用 LLM 生成得体、不套话的回复；失败则用关键词降级"""
    system = """你是「陶仙居鱼籽炸酱面」的店主打理外卖评价回复。
要求：
1. 针对这条评价的具体内容回复，禁止套话、禁止空洞模板
2. 语气真诚、得体，像街坊邻居说话
3. 好评表达感谢并引导复购；中评针对问题给出具体改进；差评先道歉、给出具体补救动作
4. 严禁出现顾客姓名、电话、地址、订单号等个人信息
5. 严格控制100字以内，只输出回复正文，不要引号、不要解释"""
    try:
        resp = llm.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": "评分：%d星\n评价：%s" % (rating, content)}],
            max_tokens=250, temperature=0.7,
        )
        text = (resp.choices[0].message.content or "").strip().strip('"').strip()
        if text:
            return text
    except Exception:
        pass
    if category == "good":
        return "谢谢您详细的好评！您提到的点我们都记下了，会继续守住这碗面的味道，期待您下次再来～"
    if category == "medium":
        return "谢谢您如实反馈，您说的问题我们已经注意到并在改进。下次来给您换个做法，一定让您满意～"
    return "非常抱歉给您带来不好的体验！这是我们的责任，已经在处理整改。请您联系店里，我们一定给您满意的解决方案。"


@app.route("/api/reply/<int:rid>/generate", methods=["POST"])
def api_generate(rid):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT content, rating, category FROM reviews WHERE id=%s", (rid,))
    row = cur.fetchone()
    if not row:
        return jsonify({"code": 404}), 404
    draft = generate_reply_draft(row[0], row[1], row[2])
    cur.execute("UPDATE replies SET draft=%s, status='draft', final_text=NULL, confirmed_at=NULL, sent_at=NULL WHERE review_id=%s",
                (draft, rid))
    db.commit()
    log(db, "generate", "评价 #%d 重新生成回复草稿" % rid)
    return jsonify({"code": 0, "data": {"draft": draft}})


@app.route("/api/reply/<int:rid>/draft", methods=["POST"])
def api_save_draft(rid):
    """店主编辑草稿"""
    text = request.json.get("text", "").strip()
    if not text:
        return jsonify({"code": 400, "msg": "empty"}), 400
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE replies SET draft=%s WHERE review_id=%s", (text, rid))
    db.commit()
    return jsonify({"code": 0, "msg": "saved"})


@app.route("/api/reply/<int:rid>/confirm", methods=["POST"])
def api_confirm(rid):
    """店主确认：draft -> confirmed（此时仍不发出）"""
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT status, draft FROM replies WHERE review_id=%s", (rid,))
    row = cur.fetchone()
    if not row:
        return jsonify({"code": 404}), 404
    if row[0] != "draft":
        return jsonify({"code": 409, "msg": "只有草稿状态可确认，当前状态：%s" % row[0]}), 409
    final = request.json.get("final_text", "").strip() or row[1]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("UPDATE replies SET final_text=%s, status='confirmed', confirmed_at=%s WHERE review_id=%s",
                (final, now, rid))
    db.commit()
    log(db, "confirm", "店主确认回复 #%d（尚未发出）" % rid)
    return jsonify({"code": 0, "data": {"status": "confirmed", "final_text": final, "confirmed_at": now}})


@app.route("/api/reply/<int:rid>/send", methods=["POST"])
def api_send(rid):
    """发送：仅 confirmed -> sent"""
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT status, final_text FROM replies WHERE review_id=%s", (rid,))
    row = cur.fetchone()
    if not row:
        return jsonify({"code": 404}), 404
    if row[0] != "confirmed":
        return jsonify({"code": 409, "msg": "必须先由店主确认才能发出，当前状态：%s" % row[0]}), 409
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("UPDATE replies SET status='sent', sent_at=%s WHERE review_id=%s", (now, rid))
    db.commit()
    log(db, "send", "已发出回复 #%d" % rid)
    return jsonify({"code": 0, "data": {"status": "sent", "sent_at": now, "text": row[1]}})


@app.route("/api/reply/<int:rid>/revoke", methods=["POST"])
def api_revoke(rid):
    """已确认但未发出，可撤回重改"""
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT status FROM replies WHERE review_id=%s", (rid,))
    row = cur.fetchone()
    if not row or row[0] != "confirmed":
        return jsonify({"code": 409, "msg": "只有已确认未发出的回复可撤回"}), 409
    cur.execute("UPDATE replies SET status='draft', confirmed_at=NULL WHERE review_id=%s", (rid,))
    db.commit()
    log(db, "revoke", "撤回回复 #%d 至草稿" % rid)
    return jsonify({"code": 0, "msg": "revoked"})


# ==================== 刷评预警 API ====================
@app.route("/api/dup-alerts")
def api_dup_alerts():
    db = get_db()
    cur = db.cursor()
    cur.execute("""SELECT da.*, r.customer, r.rating, r.content, r.images, r.platform
                   FROM review_alerts da JOIN reviews r ON r.id=da.review_id
                   ORDER BY da.is_read ASC, da.created_at DESC LIMIT 100""")
    return jsonify({"code": 0, "data": rows(cur)})


@app.route("/api/dup-alert/<int:aid>/read", methods=["POST"])
def api_dup_alert_read(aid):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE review_alerts SET is_read=1 WHERE id=%s", (aid,))
    db.commit()
    return jsonify({"code": 0, "msg": "ok"})


@app.route("/api/dup-alert/read_all", methods=["POST"])
def api_dup_alert_read_all():
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE review_alerts SET is_read=1 WHERE is_read=0")
    db.commit()
    return jsonify({"code": 0, "msg": "ok"})


# ==================== 差评提醒 API ====================
@app.route("/api/alerts")
def api_alerts():
    db = get_db()
    cur = db.cursor()
    cur.execute("""SELECT a.*, r.rating, r.content, r.platform, rp.status AS reply_status
                   FROM alerts a JOIN reviews r ON r.id=a.review_id
                   LEFT JOIN replies rp ON rp.review_id=r.id
                   ORDER BY a.is_read ASC, a.created_at DESC LIMIT 100""")
    return jsonify({"code": 0, "data": rows(cur)})


@app.route("/api/alert/<int:aid>/read", methods=["POST"])
def api_alert_read(aid):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE alerts SET is_read=1 WHERE id=%s", (aid,))
    db.commit()
    return jsonify({"code": 0, "msg": "ok"})


@app.route("/api/alert/read_all", methods=["POST"])
def api_alert_read_all():
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE alerts SET is_read=1 WHERE is_read=0")
    db.commit()
    return jsonify({"code": 0, "msg": "ok"})


@app.route("/api/logs")
def api_logs():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM activity_log ORDER BY created_at DESC, id DESC LIMIT 50")
    return jsonify({"code": 0, "data": rows(cur)})


@app.route("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    print("外卖评价回复助手 API 启动: http://127.0.0.1:5001")
    app.run(host=HOST, port=PORT, debug=False)
