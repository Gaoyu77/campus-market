SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID('dbo.CK_Products_campus', 'C') IS NULL
    ALTER TABLE dbo.Products WITH CHECK ADD CONSTRAINT CK_Products_campus
        CHECK (campus IN (N'东校区',N'西校区',N'南校区'));
IF OBJECT_ID('dbo.CK_Products_condition', 'C') IS NULL
    ALTER TABLE dbo.Products WITH CHECK ADD CONSTRAINT CK_Products_condition
        CHECK ([condition] IN (N'全新未用',N'几乎全新',N'正常使用'));
-- 只校正原始种子中的特定旧记录，并保留已有交易历史。
UPDATE p SET status='off_shelf', description=N'书页完整，暂时下架。'
FROM dbo.Products AS p
WHERE owner_id='demo-8' AND title=N'汪曾祺《人间草木》'
  AND status='sold' AND description=N'书页完整，已经售出。'
  AND NOT EXISTS (SELECT 1 FROM dbo.Orders AS o WHERE o.product_id=p.id);
COMMIT;
