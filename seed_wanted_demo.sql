SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS (SELECT 1 FROM dbo.WantedPosts WHERE buyer_id='demo-gaoyu' AND title=N'【演示】求购数据库参考书')
    INSERT dbo.WantedPosts(buyer_id,title,category,campus,budget,description)
    VALUES ('demo-gaoyu',N'【演示】求购数据库参考书',N'教材书籍',N'东校区',50.00,N'希望书页完整，可在东校区面交。');
IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE owner_id='demo-2' AND title=N'【演示】数据库参考书')
    INSERT dbo.Products(owner_id,title,category,[condition],price,campus,description,status)
    VALUES ('demo-2',N'【演示】数据库参考书',N'教材书籍',N'正常使用',24.50,N'东校区',N'可应征小高同学发布的数据库教材求购。','on_sale');
COMMIT;
