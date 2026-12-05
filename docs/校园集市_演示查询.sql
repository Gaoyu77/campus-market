-- SSMS 中选择网页 /api/health 返回的数据库。脚本只读取数据。
-- 先发布“【课堂演示】数据库复习讲义”，然后执行全文。每次状态变化后按 F5。
-- 同名的最新记录适合连续演示。若有多人同时使用，可把下一行 NULL 换成本场实际商品编号。
DECLARE @id int = NULL;
IF @id IS NULL
    SELECT TOP (1) @id = id FROM dbo.Products
    WHERE owner_id = 'demo-2' AND title = N'【课堂演示】数据库复习讲义'
    ORDER BY id DESC;
SELECT DB_NAME() AS 当前数据库, @id AS 本次商品编号;

-- 1  发布、调价、下架和重新上架
SELECT id, owner_id, title, price, campus, status
FROM dbo.Products
WHERE id = @id;
-- 2  买家收藏并刷新后查看
SELECT f.user_id, u.display_name, f.product_id,
       f.created_at
FROM dbo.Favorites AS f
JOIN dbo.Users AS u ON u.id = f.user_id
WHERE f.product_id = @id;
-- 3  第一次预约、取消、再次预约、卖家确认后分别执行
SELECT p.id AS product_id, p.status AS listing,
       o.id AS order_id, o.status AS order_state,
       o.buyer_id, o.seller_id, o.price
FROM dbo.Products AS p
JOIN dbo.Orders AS o ON o.product_id = p.id
WHERE p.id = @id
ORDER BY o.id;
-- 4  核对网页的全库成交概览
SELECT COUNT(*) AS completed_count,
       COALESCE(SUM(price), 0) AS amount
FROM dbo.Orders
WHERE status = 'completed';
-- 5  核对有效预约唯一索引及四张表的外键
SELECT name, is_unique, filter_definition
FROM sys.indexes
WHERE object_id = OBJECT_ID('dbo.Orders')
  AND has_filter = 1;
SELECT OBJECT_NAME(parent_object_id) AS child_table,
       OBJECT_NAME(referenced_object_id) AS parent_table
FROM sys.foreign_keys
ORDER BY child_table, parent_table;
