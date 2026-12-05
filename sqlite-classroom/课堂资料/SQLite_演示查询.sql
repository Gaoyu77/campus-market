-- 在网页中每次复制并执行一条 SELECT。

-- 1. 课堂讲义 · 商品与订单联查
SELECT p.id AS 商品号, p.status AS 商品状态,
       o.id AS 订单号, o.status AS 订单状态,
       o.buyer_id AS 买家, o.price_cents / 100.0 AS 预约金额_元
FROM Products AS p LEFT JOIN Orders AS o ON o.product_id = p.id
WHERE p.id = (SELECT MAX(id) FROM Products
              WHERE owner_id = 'demo-2' AND title = '【课堂演示】数据库复习讲义')
ORDER BY o.id DESC;

-- 2. 全部商品
SELECT id, title, owner_id, price_cents / 100.0 AS 价格_元, status
FROM Products ORDER BY id DESC;

-- 3. 最近订单
SELECT id, product_id, buyer_id, seller_id, status,
       price_cents / 100.0 AS 预约金额_元, created_at, updated_at
FROM Orders ORDER BY id DESC;

-- 4. 用户收藏
SELECT f.user_id, u.display_name, f.product_id, p.title, f.created_at
FROM Favorites f JOIN Users u ON u.id = f.user_id
JOIN Products p ON p.id = f.product_id ORDER BY f.created_at DESC;

-- 5. 成交笔数与金额
SELECT COUNT(*) AS 完成笔数, COALESCE(SUM(price_cents), 0) / 100.0 AS 成交额_元
FROM Orders WHERE status = 'completed';

-- 6. 四张表的建表语句
SELECT name, sql FROM sqlite_master
WHERE type='table' AND name IN ('Users','Products','Orders','Favorites')
ORDER BY name;
