#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外卖评价回复助手 - 建库 + 50条演示评价 + 针对性回复草稿
红线：模拟评价仅为演示数据，系统不生成评价、不刷好评；回复不含顾客个人信息。
"""
import mysql.connector
from datetime import datetime, timedelta

DB = dict(host="127.0.0.1", port=3306, user="root", password="", charset="utf8mb4")

# (评分, 评价内容, 针对性回复草稿)
ITEMS = [
    # ===== 好评 25 条 (4-5星) =====
    (5, "鱼籽给得真的足，满满一层铺在面上，每一口都能咬到，酱香浓郁，面条也劲道，已收藏！", "谢谢您细致的评价！鱼籽是我们每天现拆的，能吃到饱满颗粒感就是我们要的效果。下次来可以试试加一份溏心蛋，和炸酱更搭～"),
    (5, "分量太实在了，一个人吃到撑，价格还很亲民，打工人的宝藏食堂。", "看到您吃得满足我们就放心了！分量一直是我们坚持的，宁可少赚也不让客人空着肚子走。欢迎常来～"),
    (5, "包装很用心，汤汁一点没洒，送到手还是热乎的，细节好评。", "您注意到包装细节我们特别开心！我们用了防漏汤盒加保温袋，就怕外卖在路上洒了、凉了。您的反馈我们转给打包同事了～"),
    (5, "炸酱味道很正宗，就是小时候家里做的那个味，鱼籽新鲜没有腥味。", "这句'小时候家里的味道'是对我们最大的肯定！炸酱是师傅按老配方慢慢炒的，鱼籽每天新鲜到店。谢谢您～"),
    (4, "味道不错，配送也快，比预计早了十分钟，就是面条稍微有点软。", "谢谢反馈！面条变软可能是路上时间偏长，我们已经和平台沟通优化出餐节奏。下次点单可以备注'面硬一点'，我们给您单独煮～"),
    (5, "回购第三次了，每次品质都稳定，鱼籽炸酱面闭眼点不踩雷。", "第三次回购太感谢了！稳定出品比偶尔惊艳更难，我们一直盯着每一锅炸酱的火候。您的支持是我们坚持的动力～"),
    (5, "老板人很好，特意打电话确认忌口，面里没放香菜，很贴心。", "您记得就好！忌口备注我们都会单独看，香菜、葱花这些都能按您的要求来。下次直接备注就行～"),
    (4, "口味很好，就是店里座位有点少，高峰期要等位。", "谢谢您的建议！高峰期等位确实影响体验，我们正在和隔壁协调增加外摆座位，也会优化翻台节奏。感谢耐心～"),
    (5, "鱼籽爆浆的感觉太爽了，配上蒜瓣解腻，绝配！", "懂行的吃法！生蒜配鱼籽炸酱面是我们老客的隐藏菜单，您一下就找到了。下次可以试试加一勺我们的自制醋，更香～"),
    (5, "外卖小哥送达很快，面还是滚烫的，炸酱没有坨，专业！", "感谢认可！我们出餐和打包是卡着骑手取餐时间做的，就是为了保证到手还热乎。给您也请给骑手一个好评吧～"),
    (4, "整体满意，分量足味道好，唯一希望辣度能再分级一下。", "收到！我们现在是固定辣度，确实不够灵活。已经在测试'微辣/中辣/特辣'三档，上线后第一时间通知您来尝～"),
    (5, "早餐时段点的，清汤面很舒服，鱼籽点睛之笔，一天精神都好了。", "早餐吃这碗确实舒服！我们早汤用的是老母鸡吊的，不添加浓汤宝。您愿意早上来一碗，我们特别高兴～"),
    (5, "价格实惠，料给得足，学生党表示会无限回购。", "学生朋友我们特别欢迎！性价比是我们给您的承诺，凭学生证到店还有加面优惠，下次别错过～"),
    (4, "面和酱分开包装的设计很好，自己拌匀口感最佳，就是拌起来有点费劲。", "您说得对，分开装是为了不让面坨。我们准备加配一次性拌面勺，下次订单里会随餐附上，拌起来省力些～"),
    (5, "炸酱里肉丁很大颗，能吃出是真材实料，不是那种糊糊的酱。", "您尝出来了！我们的炸酱是带皮五花肉切丁现炒的，一颗颗都有嚼头。这份用心被您看见，谢谢～"),
    (5, "服务态度特别好，问了几个问题都耐心回答，体验满分。", "谢谢您！我们要求每个小伙伴都把客人当邻居对待， answers 快不快不重要，耐心最重要。欢迎再来唠～"),
    (4, "味道赞，就是周末中午人太多，等了二十分钟。", "周末高峰期确实让您久等了，抱歉！我们已调整备餐量并增加临时工位，争取把等待压到十分钟以内～"),
    (5, "鱼籽新鲜，颗粒饱满，一点不腥，处理得很干净。", "鱼籽处理我们下了功夫，要反复清洗去膜才能去腥。您能吃到鲜甜，说明这道工序没白费～"),
    (5, "第一次点就惊艳了，已经推荐给同事，办公室一起团购。", "谢谢帮我们安利！办公室团购我们可以安排集中配送和发票，下次直接联系店里就行，给您留好位置～"),
    (4, "面好吃，汤头也浓，就是配送费稍微贵了点。", "谢谢建议！配送费是平台按距离收的，我们也在和平台谈补贴，争取给老客减一些。到店自取的话可以省下这笔～"),
    (5, "深夜加班点了这碗面，热乎下肚特别治愈，感谢。", "深夜那碗面能治愈您，我们也很欣慰。夜宵时段我们延长到23点，加班晚了随时来一碗～"),
    (5, "老顾客了，看着店铺一步步变好，品质始终在线。", "一路走来谢谢您的陪伴！从街边小桌到现在的店面，靠的都是像您这样的老客支持。我们会继续守住这碗面的味道～"),
    (4, "口味不错，希望多出几种新口味，比如番茄鱼籽。", "好主意！番茄鱼籽我们已经在小范围试做了，酸甜口配鱼籽很清爽。等配方稳定了第一时间上新，请您来试吃～"),
    (5, "赠品的小菜很爽口，解腻刚好，细节打动人。", "那碟小菜是我们自家腌的萝卜皮，每天现拌。您喜欢的话下次可以单加一份，我们给您多放点～"),
    (5, "整体无可挑剔，鱼籽炸酱面已经是我在这里的必点。", "'必点'两个字让我们特别有成就感！我们会一直把这道招牌守住，下次来给您留个靠窗的位置～"),

    # ===== 中评 12 条 (3星) =====
    (3, "味道还行，就是今天面煮得偏软，和上次吃的不一样。", "谢谢您如实反馈！面煮软了是我们出餐节奏没把控好，已经跟后厨强调按备注时间煮。下次来我们给您重新煮一碗，算我们的～"),
    (3, "分量比以前少了一点，不知道是不是错觉。", "不是错觉，我们最近调整了克重，抱歉没提前说明。已经在恢复原来的分量，老客的口味我们不敢动。下次给您补上～"),
    (3, "等餐时间有点久，面都快坨了，但味道本身不错。", "抱歉让您久等！我们已经把出餐和骑手取餐的时间错开重排，避免面在锅里等。下次超时您直接联系我们，马上处理～"),
    (3, "招牌面好吃，但小菜有点咸了，配着吃不太舒服。", "谢谢提醒！那批萝卜皮确实盐放多了，我们已经调整配比。下次下单备注'小菜少盐'，我们单独给您拌一份～"),
    (3, "口味中等吧，可能是我吃不惯鱼籽，但服务挺好的。", "能理解，鱼籽的味道确实因人而异。您要是想换口味，我们的清汤面和炸酱拌面也很受欢迎，下次可以试试～"),
    (3, "送来的面有点凉了，微波炉热了一下还行。", "抱歉！保温环节确实没做好，我们已经给每个外卖袋加了保温衬。下次如果到手不热，请直接联系我们，我们马上补做～"),
    (3, "价格小涨了，希望品质也能跟上。", "谢谢您的提醒！这次调价主要是食材成本上涨，我们没有降低用料标准。您随时可以来店里尝，品质有没有变化您说了算～"),
    (3, "环境一般，但面确实好吃，主要是来吃面的。", "您实在！我们把心思都花在面上了，店里环境确实简陋了些。正在重新布置，下次来应该会亮堂不少～"),
    (3, "鱼籽量还行，但今天炸酱有点咸，可能是手抖了。", "被您发现了，确实是师傅今天手抖了。我们已经重新校准了配比，下次咸了您直接说，我们给您换一份～"),
    (3, "第一次吃感觉一般，没有传说中那么惊艳。", "谢谢您愿意尝试！口味这东西很主观，您可能更偏爱清淡些。我们家的招牌是重口炸酱，下次可以试试清汤系列～"),
    (3, "包装严实，但筷子少给了一双，两个人吃有点尴尬。", "我们的疏忽！已经在打包台加了'按人数配餐具'的提醒。下次备注几位用餐，我们给您配齐～"),
    (3, "面不错，就是停车位不好找，绕了很久。", "附近确实车位紧张，抱歉让您绕路。门口巷子里有个小停车场，下次来可以停那边，我们也能帮您看着～"),

    # ===== 差评 13 条 (1-2星) =====
    (2, "面里居然有根头发，太影响食欲了，不会再来了。", "非常抱歉出现这样的问题！这是我们的严重失误，已经让当班同事全部重新检查卫生流程。您的这单我们全额退款，请您联系店里处理，给您造成的不便我们深感抱歉。"),
    (1, "等了一个多小时都没送到，电话也打不通，饿到不行。", "实在对不起！今天配送出了严重延误，是我们的责任。我们已经和平台核实这单并申请全额退款，也在整改配送对接流程。请您联系店里，我们一定给您一个交代。"),
    (2, "鱼籽有异味，感觉不新鲜，吃了两口就扔了。", "非常抱歉！鱼籽出现异味绝不应该，我们已经把当天批次全部下架送检。这单我们全额退款，请您停止食用并联系店里，我们一定查清楚原因。"),
    (2, "外卖漏汤严重，盒子外面全是汤，打开就没食欲了。", "实在抱歉！防漏包装没做好，让您好心情全没了。这单我们退款重做，已经更换了密封盒并加封口膜。请您联系店里，我们马上补送一份。"),
    (1, "态度很差，问个问题爱答不理的，感觉很敷衍。", "看到这条我们很惭愧，无论多忙都不该这样对您。已经当班复盘并要求全员整改服务态度。请您联系店里，我们当面给您道歉并补偿。"),
    (2, "面都坨成一团了，根本没法吃，性价比极低。", "非常抱歉！面坨成这样说明出餐和配送衔接出了问题，这单我们全额退款。已经调整打包方式，汤面分装。请您联系店里处理退款。"),
    (2, "价格不便宜，料却很少，感觉被坑了。", "抱歉让您有这种感受！我们坚持用料实在，如果这单分量确实不足，一定是装盘出了问题。请您联系店里，我们核实后给您补送或退款。"),
    (1, "送错餐了，我点的是鱼籽炸酱面，送来的是清汤面。", "实在对不起！装错餐是我们的低级错误，已经复盘当班流程。这单我们全额退款并重新给您送一份正确的，请您联系店里，我们马上处理。"),
    (2, "吃完后肚子不舒服，怀疑食材有问题。", "非常担心您的情况！我们已经暂停使用当天同批次食材并送检。请您及时就医并保留就医记录，所有费用我们承担。请务必联系店里，我们全程跟进。"),
    (2, "备注了不要葱，结果还是放了一大把，很无语。", "抱歉！备注没看到是我们流程的疏漏，已经加了双人核对。这单我们给您退款，下次备注会贴在打包盒上。请您联系店里处理。"),
    (1, "客服不回消息，问题拖了三天没人管。", "实在抱歉让您等了这么久！客服响应确实出了问题，我们已经增派人手并规定2小时内必回。请您联系店里，店长亲自为您处理这单。"),
    (2, "面和图片完全不一样，实物差太多了。", "抱歉让您失望！图片是实拍，但品控没跟上导致出品不稳定。我们已经重新规范装盘标准。这单给您退款，请联系店里处理，也欢迎您到店当面看我们的出品。"),
    (2, "汤底太咸了，喝了两口就放下了，不太健康。", "谢谢您的反馈！这次汤底咸度确实超标了，我们已经重新校准配方并加强出餐前试味。这单给您退款，也欢迎您下次来尝我们调整后的味道。"),
]

# 部分评价配图（索引 -> 图片文件），好评展示诱人美食，差评展示真实问题
REVIEW_IMAGES = {
    # 好评：鱼籽特写 / 分量实拍 / 汤面实拍
    0: ["good_roen.jpg"], 5: ["good_roen.jpg"], 21: ["good_roen.jpg"], 24: ["good_roen.jpg"],
    1: ["good_portion.jpg"], 14: ["good_portion.jpg"], 27: ["good_portion.jpg"],
    11: ["good_soup.jpg"], 23: ["good_soup.jpg"],
    # 差评：漏汤 / 面坨 / 送错餐
    40: ["bad_leak.jpg"], 42: ["bad_clump.jpg"], 44: ["bad_wrong.jpg"], 48: ["bad_wrong.jpg"],
}

# 模拟"重复内容"评价用于演示查重预警：
# (顾客, 评分, 内容, 类型) —— 同一人重复发 / 不同人批量发相同内容
DUPLICATE_ITEMS = [
    ("刷评小号甲***", 5, "鱼籽给得真的足，满满一层铺在面上，每一口都能咬到，酱香浓郁，面条也劲道，已收藏！", "same_person"),
    ("刷评小号甲***", 5, "鱼籽给得真的足，满满一层铺在面上，每一口都能咬到，酱香浓郁，面条也劲道，已收藏！", "same_person"),
    ("刷评小号乙***", 5, "味道不错，配送也快，比预计早了十分钟，就是面条稍微有点软。", "bulk"),
    ("刷评小号丙***", 5, "味道不错，配送也快，比预计早了十分钟，就是面条稍微有点软。", "bulk"),
    ("刷评小号丁***", 5, "味道不错，配送也快，比预计早了十分钟，就是面条稍微有点软。", "bulk"),
]

PLATFORMS = ["美团外卖", "饿了么", "大众点评"]
CUSTOMERS = ["吃货小张", "王女士", "李先生", "小陈同学", "美美", "老顾客阿杰", "匿名用户", "小周", "一碗面", "甜甜圈", "加班达人", "パン好き", "小李飞刀", "喵星人", "爱吃的猫", "豆豆", "小太阳", "追光者", "Air", "橘子汽水", "沉默的鱼", "小张", " loki", "半糖", "夏日清风", "小胖", "阿May", "Kevin", "小柚子", "追面人", "小丸子", "一个食客", "慢慢来", "小鹿", "橙子", "小黑", "团子", "小新", "雨后天晴", "吃饭吧", "小宇", "喵喵", "大白", "小灰", "一颗糖", "小飞机", "小火车", "小鱼干", "小可爱", "小蜜蜂"]

def main():
    conn = mysql.connector.connect(**DB)
    cur = conn.cursor()

    cur.execute("DROP DATABASE IF EXISTS review_assistant")
    cur.execute("CREATE DATABASE review_assistant DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cur.execute("USE review_assistant")

    cur.execute("""
    CREATE TABLE reviews (
        id INT AUTO_INCREMENT PRIMARY KEY,
        platform VARCHAR(50) NOT NULL,
        customer VARCHAR(100) NOT NULL,
        rating TINYINT NOT NULL,
        content TEXT NOT NULL,
        category VARCHAR(20) NOT NULL,
        tags VARCHAR(200) DEFAULT '',
        images VARCHAR(500) DEFAULT '',
        created_at DATETIME NOT NULL,
        INDEX idx_cat (category),
        INDEX idx_rating (rating)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
    CREATE TABLE replies (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        draft TEXT NOT NULL,
        final_text TEXT,
        status VARCHAR(20) NOT NULL DEFAULT 'draft',
        created_at DATETIME NOT NULL,
        confirmed_at DATETIME,
        sent_at DATETIME,
        FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE,
        INDEX idx_status (status)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
    CREATE TABLE alerts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        level VARCHAR(20) NOT NULL,
        message TEXT NOT NULL,
        is_read TINYINT NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL,
        FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
    CREATE TABLE review_alerts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        alert_type VARCHAR(30) NOT NULL,
        level VARCHAR(20) NOT NULL,
        message TEXT NOT NULL,
        detail TEXT,
        is_read TINYINT NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL,
        FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE,
        INDEX idx_type (alert_type)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
    CREATE TABLE activity_log (
        id INT AUTO_INCREMENT PRIMARY KEY,
        action VARCHAR(50) NOT NULL,
        detail TEXT,
        created_at DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    now = datetime.now()
    counts = {"good": 0, "medium": 0, "bad": 0}

    for i, (rating, content, draft) in enumerate(ITEMS):
        category = "good" if rating >= 4 else ("medium" if rating == 3 else "bad")
        counts[category] += 1

        # 标签提取
        tag_map = {
            "鱼籽": "鱼籽", "分量": "分量", "包装": "包装", "配送": "配送", "味道": "口味",
            "服务": "服务", "态度": "服务", "价格": "价格", "热": "保温", "凉": "保温",
            "面": "面条", "汤": "汤底", "等": "等待", "卫生": "卫生", "头发": "卫生",
        }
        tags = sorted({v for k, v in tag_map.items() if k in content})

        created = now - timedelta(minutes=len(ITEMS) * 3 - i * 3)
        customer = CUSTOMERS[i % len(CUSTOMERS)] + "***"

        images = ",".join(REVIEW_IMAGES.get(i, []))
        cur.execute(
            "INSERT INTO reviews (platform, customer, rating, content, category, tags, images, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (PLATFORMS[i % 3], customer, rating, content, category, ",".join(tags), images, created)
        )
        review_id = cur.lastrowid

        cur.execute(
            "INSERT INTO replies (review_id, draft, status, created_at) VALUES (%s,%s,%s,%s)",
            (review_id, draft, "draft", created)
        )

        if category == "bad":
            cur.execute(
                "INSERT INTO alerts (review_id, level, message, created_at) VALUES (%s,%s,%s,%s)",
                (review_id, "urgent", "【差评提醒】%s · %s星：%s" % (PLATFORMS[i % 3], rating, content[:40]), created)
            )

        cur.execute(
            "INSERT INTO activity_log (action, detail, created_at) VALUES (%s,%s,%s)",
            ("import", "导入评价 #%d，分类=%s" % (review_id, category), created)
        )

    # ===== 插入模拟重复评价，并生成查重预警 =====
    dup_count = 0
    for j, (customer, rating, content, dtype) in enumerate(DUPLICATE_ITEMS):
        created = now - timedelta(minutes=35 - j * 2)
        category = "good" if rating >= 4 else ("medium" if rating == 3 else "bad")
        cur.execute(
            "INSERT INTO reviews (platform, customer, rating, content, category, tags, images, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            ("美团外卖", customer, rating, content, category, "重复内容", "", created)
        )
        rid = cur.lastrowid
        cur.execute("INSERT INTO replies (review_id,draft,status,created_at) VALUES (%s,%s,%s,%s)",
                    (rid, "感谢您的反馈，我们会继续做好每一碗面～", "draft", created))
        dup_count += 1

        # 生成查重预警（同一人重复 / 批量相似）
        if dtype == "same_person":
            msg = "【刷评预警】同一顾客「%s」短时间内重复发布相同内容（第%d次），疑似刷评，建议核实。" % (customer, j + 1)
            detail = "重复内容：%s" % content[:50]
            cur.execute("INSERT INTO review_alerts (review_id,alert_type,level,message,detail,is_read,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (rid, "same_person", "high", msg, detail, 0, created))
        else:
            msg = "【刷评预警】相同内容在短时间内集中出现（第%d条），疑似批量刷评，建议核实。" % (j - 1)
            detail = "集中内容：%s" % content[:50]
            cur.execute("INSERT INTO review_alerts (review_id,alert_type,level,message,detail,is_read,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (rid, "bulk", "high", msg, detail, 0, created))

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM reviews"); total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM replies"); replies = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM alerts"); alerts = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM review_alerts"); ralerts = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM reviews WHERE images<>''"); withimg = cur.fetchone()[0]
    conn.close()
    print("数据库 review_assistant 建库完成")
    print(f"评价 {total} 条：好评 {counts['good']} / 中评 {counts['medium']} / 差评 {counts['bad']}")
    print(f"回复草稿 {replies} 条，差评提醒 {alerts} 条")
    print(f"带图评价 {withimg} 条，刷评预警 {ralerts} 条（模拟重复评价 {dup_count} 条）")

if __name__ == "__main__":
    main()
