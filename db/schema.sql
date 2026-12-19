-- ============================================================
-- 外卖评价回复助手 · 数据库表结构（MySQL 8.0+）
-- 数据库：review_assistant
-- 用法：mysql -u root -p < db/schema.sql
-- 说明：本文件只建表结构，不插演示数据；演示数据见 seed_reviews.py
-- ============================================================

CREATE DATABASE IF NOT EXISTS review_assistant
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE review_assistant;

SET FOREIGN_KEY_CHECKS = 0;

-- 1. 评价主表
DROP TABLE IF EXISTS reviews;
CREATE TABLE reviews (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    platform    VARCHAR(50)  NOT NULL COMMENT '平台：美团外卖/饿了么/大众点评',
    customer    VARCHAR(100) NOT NULL COMMENT '已脱敏顾客昵称',
    rating      TINYINT      NOT NULL COMMENT '星级 1-5',
    content     TEXT         NOT NULL COMMENT '评价正文',
    category    VARCHAR(20)  NOT NULL COMMENT '分类 good/medium/bad',
    tags        VARCHAR(200) DEFAULT '' COMMENT '情感标签，逗号分隔',
    images      VARCHAR(500) DEFAULT '' COMMENT '配图文件名，逗号分隔',
    created_at  DATETIME     NOT NULL COMMENT '评价时间',
    INDEX idx_cat (category),
    INDEX idx_rating (rating)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='评价主表';

-- 2. 回复表（草稿→确认→发出 状态机）
DROP TABLE IF EXISTS replies;
CREATE TABLE replies (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    review_id    INT NOT NULL,
    draft        TEXT NOT NULL COMMENT 'LLM 生成/店主编辑的草稿',
    final_text   TEXT COMMENT '店主确认后的最终文本',
    status       VARCHAR(20) NOT NULL DEFAULT 'draft' COMMENT 'draft/confirmed/sent',
    created_at   DATETIME NOT NULL,
    confirmed_at DATETIME,
    sent_at      DATETIME,
    FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE,
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回复表';

-- 3. 差评提醒表
DROP TABLE IF EXISTS alerts;
CREATE TABLE alerts (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    review_id  INT NOT NULL,
    level      VARCHAR(20) NOT NULL COMMENT 'urgent',
    message    TEXT NOT NULL,
    is_read    TINYINT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL,
    FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='差评提醒表';

-- 4. 刷评预警表（重复内容识别）
DROP TABLE IF EXISTS review_alerts;
CREATE TABLE review_alerts (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    review_id   INT NOT NULL,
    alert_type  VARCHAR(30) NOT NULL COMMENT 'same_person/bulk',
    level       VARCHAR(20) NOT NULL COMMENT 'high',
    message     TEXT NOT NULL,
    detail      TEXT,
    is_read     TINYINT NOT NULL DEFAULT 0,
    created_at  DATETIME NOT NULL,
    FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE,
    INDEX idx_type (alert_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='刷评预警表';

-- 5. 操作日志表
DROP TABLE IF EXISTS activity_log;
CREATE TABLE activity_log (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    action     VARCHAR(50) NOT NULL COMMENT 'import/classify/generate/confirm/send/revoke',
    detail     TEXT,
    created_at DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='操作日志表';

SET FOREIGN_KEY_CHECKS = 1;

-- 验证：应输出 5 张表
SHOW TABLES;
