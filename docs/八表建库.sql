-- 在 SSMS 的同一查询窗口完整执行。仅创建新库，遇到同名库即停止后续建表。
USE master;
GO
BEGIN TRY
    EXEC(N'CREATE DATABASE [CampusMarket_Report_Demo]');
END TRY
BEGIN CATCH
    DECLARE @message NVARCHAR(2048) = ERROR_MESSAGE();
    RAISERROR(N'%s', 16, 1, @message);
    SET NOEXEC ON;
END CATCH;
GO
USE [CampusMarket_Report_Demo];
GO
SET ANSI_NULLS, ANSI_PADDING, ANSI_WARNINGS, ARITHABORT ON;
SET QUOTED_IDENTIFIER, CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
GO
CREATE TABLE dbo.Users (
    id NVARCHAR(40) NOT NULL PRIMARY KEY,
    display_name NVARCHAR(50) NOT NULL,
    is_demo BIT NOT NULL DEFAULT 0
);
GO
CREATE TABLE dbo.Products (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    owner_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    title NVARCHAR(45) NOT NULL CHECK (LEN(LTRIM(RTRIM(title))) > 0),
    category NVARCHAR(30) NOT NULL,
    [condition] NVARCHAR(20) NOT NULL CHECK ([condition] IN (N'全新未用',N'几乎全新',N'正常使用')),
    price DECIMAL(8,2) NOT NULL CHECK (price >= 0 AND price <= 999999),
    campus NVARCHAR(20) NOT NULL CHECK (campus IN (N'东校区',N'西校区',N'南校区')),
    description NVARCHAR(1000) NOT NULL CHECK (LEN(LTRIM(RTRIM(description))) > 0),
    image_data NVARCHAR(MAX) NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'on_sale'
        CHECK (status IN ('on_sale','off_shelf','reserved','sold')),
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_Products_id_owner UNIQUE (id,owner_id)
);
CREATE INDEX IX_Products_status_created ON dbo.Products(status,created_at DESC);
CREATE INDEX IX_Products_owner ON dbo.Products(owner_id,created_at DESC);
GO
CREATE TABLE dbo.Favorites (
    user_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    product_id INT NOT NULL REFERENCES dbo.Products(id),
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT PK_Favorites PRIMARY KEY (user_id,product_id)
);
GO
CREATE TABLE dbo.UserInterests (
    user_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    category NVARCHAR(30) NOT NULL CHECK (
        category IN (N'教材书籍',N'数码电子',N'生活好物',N'运动出行',N'服饰配件')),
    CONSTRAINT PK_UserInterests PRIMARY KEY (user_id,category)
);
GO
CREATE TABLE dbo.WantedPosts (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    buyer_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    title NVARCHAR(80) NOT NULL,
    category NVARCHAR(30) NOT NULL,
    campus NVARCHAR(20) NOT NULL CHECK (campus IN (N'东校区',N'西校区',N'南校区')),
    budget DECIMAL(8,2) NOT NULL CHECK (budget >= 0),
    description NVARCHAR(500) NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','reserved','fulfilled','closed')),
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME()
);
CREATE INDEX IX_WantedPosts_status_created ON dbo.WantedPosts(status,created_at DESC);
CREATE INDEX IX_WantedPosts_buyer_created ON dbo.WantedPosts(buyer_id,created_at DESC);
GO
CREATE TABLE dbo.WantedResponses (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    wanted_post_id INT NOT NULL REFERENCES dbo.WantedPosts(id),
    product_id INT NOT NULL,
    seller_id NVARCHAR(40) NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active','accepted','withdrawn','closed')),
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_WantedResponses_post_product UNIQUE (wanted_post_id,product_id),
    FOREIGN KEY (product_id,seller_id) REFERENCES dbo.Products(id,owner_id)
);
CREATE INDEX IX_WantedResponses_post_status ON dbo.WantedResponses(wanted_post_id,status,created_at);
CREATE INDEX IX_WantedResponses_seller ON dbo.WantedResponses(seller_id,created_at DESC);
GO
CREATE TABLE dbo.Orders (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    product_id INT NOT NULL REFERENCES dbo.Products(id),
    buyer_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    seller_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
    price DECIMAL(8,2) NOT NULL CHECK (price >= 0),
    status VARCHAR(12) NOT NULL CHECK (status IN ('reserved','cancelled','completed')),
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    updated_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    wanted_response_id INT NULL REFERENCES dbo.WantedResponses(id),
    CHECK (buyer_id <> seller_id),
    FOREIGN KEY (product_id,seller_id) REFERENCES dbo.Products(id,owner_id)
);
CREATE UNIQUE INDEX UX_Orders_active_product ON dbo.Orders(product_id) WHERE status='reserved';
CREATE INDEX IX_Orders_wanted_response ON dbo.Orders(wanted_response_id,id)
    WHERE wanted_response_id IS NOT NULL;
GO
CREATE TABLE dbo.Reviews (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES dbo.Orders(id),
    rating TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment NVARCHAR(500) NOT NULL DEFAULT N'',
    created_at DATETIME2(7) NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_Reviews_Order UNIQUE (order_id)
);
GO
SET NOEXEC OFF;
