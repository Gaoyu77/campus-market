-- SQLite 课堂练习。在网页编辑器中每次复制一题的 SELECT 至分号执行。

-- 1. 查出可以切换的演示用户
SELECT id, display_name
FROM Users
WHERE is_demo = 1
ORDER BY id;

-- 2. 找出东校区在售的闲置
SELECT id, title, price_cents / 100.0 AS 价格_元
FROM Products
WHERE campus = '东校区' AND status = 'on_sale'
ORDER BY price_cents, id;

-- 3. 查看小张发布的所有商品
SELECT id, title, status
FROM Products
WHERE owner_id = 'demo-2'
ORDER BY created_at DESC, id DESC;

-- 4. 列出尚未上传封面的商品
SELECT id, title FROM Products
WHERE image_data IS NULL
ORDER BY id;

-- 5. 查看最近五笔订单
SELECT id, product_id, status, price_cents / 100.0 AS 预约金额_元
FROM Orders
ORDER BY created_at DESC, id DESC LIMIT 5;

-- 6. 核算已完成订单的笔数和金额
SELECT COUNT(*) AS completed_count,
       COALESCE(SUM(price_cents), 0) / 100.0 AS 成交额_元
FROM Orders
WHERE status = 'completed';

-- 7. 查看小高收藏的商品和收藏时间
SELECT p.id, p.title, f.created_at
FROM Favorites AS f
JOIN Products AS p ON p.id = f.product_id
WHERE f.user_id = 'demo-gaoyu'
ORDER BY f.created_at DESC, p.id;

-- 8. 找出至少有两件在售商品的分类
SELECT category, COUNT(*) AS listings
FROM Products
WHERE status = 'on_sale'
GROUP BY category
HAVING COUNT(*) >= 2
ORDER BY listings DESC, category;

-- 9. 列出每笔订单的商品、买家和卖家
SELECT o.id, p.title, b.display_name AS buyer,
       s.display_name AS seller, o.status, o.price_cents / 100.0 AS 预约金额_元
FROM Orders AS o
JOIN Products AS p ON p.id = o.product_id
JOIN Users AS b ON b.id = o.buyer_id
JOIN Users AS s ON s.id = o.seller_id
ORDER BY o.id;

-- 10. 找出从未作为买家预约商品的用户
SELECT u.id, u.display_name
FROM Users AS u
WHERE NOT EXISTS (
    SELECT 1 FROM Orders AS o
    WHERE o.buyer_id = u.id
)
ORDER BY u.id;
