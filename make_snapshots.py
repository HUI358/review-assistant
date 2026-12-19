#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 5 张关键截图用的静态快照 HTML（数据来自真实 MySQL）"""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:5001"
OUT = Path(__file__).parent / "snapshots"
OUT.mkdir(exist_ok=True)

html = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


def api(path):
    return json.load(urllib.request.urlopen(BASE + path))


stats = api("/api/stats")["data"]
reviews = api("/api/reviews?limit=300")["data"]
# 截图演示：把带图评价排到前面，便于展示配图效果（不影响真实页面）
reviews.sort(key=lambda r: (0 if r.get("images") else 1, r["id"]))
alerts = api("/api/alerts")["data"]
summary = api("/api/summary")["data"]
dup_alerts = api("/api/dup-alerts")["data"]

# mock fetch：/reviews 按 URL 中的 category 参数过滤，模拟点击查询后的结果
inject = """
<script>
const __SNAP = %s;
const __STATS = %s;
const __ALERTS = %s;
const __SUMMARY = %s;
const __DUP = %s;
window.fetch = function(url){
  url = String(url);
  if(url.indexOf('/dup-alerts')>=0) return Promise.resolve({json:()=>Promise.resolve({code:0,data:__DUP})});
  if(url.indexOf('/dup-alert/')>=0) return Promise.resolve({json:()=>Promise.resolve({code:0})});
  if(url.indexOf('/summary')>=0) return Promise.resolve({json:()=>Promise.resolve({code:0,data:__SUMMARY})});
  if(url.indexOf('/stats')>=0) return Promise.resolve({json:()=>Promise.resolve({code:0,data:__STATS})});
  if(url.indexOf('/reviews')>=0){
    let m = url.match(/category=([^&]+)/);
    let data = m ? __SNAP.filter(r=>r.category===m[1]) : __SNAP;
    return Promise.resolve({json:()=>Promise.resolve({code:0,data:data})});
  }
  if(url.indexOf('/alerts')>=0) return Promise.resolve({json:()=>Promise.resolve({code:0,data:__ALERTS})});
  return Promise.resolve({json:()=>Promise.resolve({code:0,data:{}})});
};
</script>
""" % (json.dumps(reviews, ensure_ascii=False), json.dumps(stats, ensure_ascii=False),
       json.dumps(alerts, ensure_ascii=False), json.dumps(summary, ensure_ascii=False),
       json.dumps(dup_alerts, ensure_ascii=False))

html_snap = html.replace("</head>", inject + "</head>")


def make(name, theme, cat="", expand_id=None, show_help=False, show_dup=False):
    x = html_snap.replace("localStorage.getItem('review-theme')||'light'", "'" + theme + "'")
    # 快照为 file:// 协议，图片改为相对路径
    x = x.replace('"/static/images/', '"../static/images/')
    x = x.replace("'/static/images/", "'../static/images/")
    if show_dup:
        x = x.replace('<div class="dup-panel" id="dupPanel"></div>',
                      '<div class="dup-panel show" id="dupPanel"></div>')
        # 初始化调用改为展开面板
        x = x.replace('loadDupAlerts()]);', 'loadDupAlerts(true)]);')
        x = x.replace('loadSummary(),loadDupAlerts()]);', 'loadSummary(),loadDupAlerts(true)]);')
    if cat:
        x = x.replace("let currentCat='', currentStatus='', expandedId=null",
                      "let currentCat='" + cat + "', currentStatus='', expandedId=" + str(expand_id or "null"))
        x = x.replace('<button class="cat active" data-cat="">', '<button class="cat" data-cat="">')
        x = x.replace('<button class="cat" data-cat="' + cat + '">',
                      '<button class="cat active" data-cat="' + cat + '">')
    elif expand_id:
        x = x.replace("let currentCat='', currentStatus='', expandedId=null",
                      "let currentCat='', currentStatus='', expandedId=" + str(expand_id))
    if show_help:
        x = x.replace('<div class="modal" id="helpModal">', '<div class="modal show" id="helpModal">')
    (OUT / (name + ".html")).write_text(x, encoding="utf-8")


# 找到一条草稿状态的评价用于展示回复流程
draft_id = next(r["id"] for r in reviews if r["reply_status"] == "draft")

make("01_light_overview", "light")
make("02_dark_overview", "dark")
make("03_bad_review_alert", "light", "bad")
make("04_confirm_workflow", "light", "", draft_id)
make("05_dark_bad_alert", "dark", "bad")
make("06_help_guide", "light", show_help=True)
make("07_dup_alert", "light", show_dup=True)

print("快照生成完成:")
for f in sorted(OUT.glob("*.html")):
    print("  " + f.name)
