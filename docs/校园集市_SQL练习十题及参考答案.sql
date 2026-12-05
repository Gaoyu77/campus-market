-- SQL Server / SSMS。先在数据库下拉框选择 CampusMarket 或已初始化的演示副本。
-- 选中一题按 F5；全文执行会依次显示十个结果集。

-- 1. 查出可以切换的演示用户
SELECT id, display_name
FROM dbo.Users
WHERE is_demo = 1
ORDER BY id;

-- 2. 找出东校区在售的闲置
SELECT id, title, price
FROM dbo.Products
WHERE campus = N'东校区' AND status = 'on_sale'
ORDER BY price, id;

-- 3. 查看小张发布的所有商品
SELECT id, title, status
FROM dbo.Products
WHERE owner_id = 'demo-2'
ORDER BY created_at DESC, id DESC;

-- 4. 列出尚未上传封面的商品
SELECT id, title FROM dbo.Products
WHERE image_data IS NULL
ORDER BY id;

-- 5. 查看最近五笔订单
SELECT TOP (5) id, product_id, status, price
FROM dbo.Orders
ORDER BY created_at DESC, id DESC;

-- 6. 核算已完成订单的笔数和金额
SELECT COUNT(*) AS completed_count,
       COALESCE(SUM(price), 0) AS amount
FROM dbo.Orders
WHERE status = 'completed';

-- 7. 查看小高收藏的商品和收藏时间
SELECT p.id, p.title, f.created_at
FROM dbo.Favorites AS f
JOIN dbo.Products AS p ON p.id = f.product_id
WHERE f.user_id = 'demo-gaoyu'
ORDER BY f.created_at DESC, p.id;

-- 8. 找出至少有两件在售商品的分类
SELECT category, COUNT(*) AS listings
FROM dbo.Products
WHERE status = 'on_sale'
GROUP BY category
HAVING COUNT(*) >= 2
ORDER BY listings DESC, category;

-- 9. 列出每笔订单的商品、买家和卖家
SELECT o.id, p.title, b.display_name AS buyer,
       s.display_name AS seller, o.status, o.price
FROM dbo.Orders AS o
JOIN dbo.Products AS p ON p.id = o.product_id
JOIN dbo.Users AS b ON b.id = o.buyer_id
JOIN dbo.Users AS s ON s.id = o.seller_id
ORDER BY o.id;

-- 10. 找出从未作为买家预约商品的用户
SELECT u.id, u.display_name
FROM dbo.Users AS u
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.Orders AS o
    WHERE o.buyer_id = u.id
)
ORDER BY u.id;
