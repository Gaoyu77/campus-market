SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID('dbo.WantedPosts','U') IS NULL
BEGIN
    CREATE TABLE dbo.WantedPosts (
        id INT IDENTITY PRIMARY KEY,
        buyer_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
        title NVARCHAR(80) NOT NULL,
        category NVARCHAR(30) NOT NULL,
        campus NVARCHAR(20) NOT NULL,
        budget DECIMAL(8,2) NOT NULL,
        description NVARCHAR(500) NOT NULL,
        status VARCHAR(12) NOT NULL DEFAULT 'open',
        created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT CK_WantedPosts_budget CHECK (budget >= 0),
        CONSTRAINT CK_WantedPosts_campus CHECK (campus IN (N'东校区',N'西校区',N'南校区')),
        CONSTRAINT CK_WantedPosts_status CHECK (status IN ('open','reserved','fulfilled','closed'))
    );
    CREATE INDEX IX_WantedPosts_status_created ON dbo.WantedPosts(status,created_at DESC);
    CREATE INDEX IX_WantedPosts_buyer_created ON dbo.WantedPosts(buyer_id,created_at DESC);
END;

IF OBJECT_ID('dbo.WantedResponses','U') IS NULL
BEGIN
    CREATE TABLE dbo.WantedResponses (
        id INT IDENTITY PRIMARY KEY,
        wanted_post_id INT NOT NULL REFERENCES dbo.WantedPosts(id),
        product_id INT NOT NULL,
        seller_id NVARCHAR(40) NOT NULL,
        status VARCHAR(12) NOT NULL DEFAULT 'active',
        created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT CK_WantedResponses_status CHECK (status IN ('active','accepted','withdrawn','closed')),
        CONSTRAINT UQ_WantedResponses_post_product UNIQUE (wanted_post_id,product_id),
        CONSTRAINT FK_WantedResponses_ProductSeller FOREIGN KEY (product_id,seller_id)
            REFERENCES dbo.Products(id,owner_id)
    );
    CREATE INDEX IX_WantedResponses_post_status ON dbo.WantedResponses(wanted_post_id,status,created_at);
    CREATE INDEX IX_WantedResponses_seller ON dbo.WantedResponses(seller_id,created_at DESC);
END;

IF COL_LENGTH('dbo.Orders','wanted_response_id') IS NULL
    EXEC sp_executesql N'ALTER TABLE dbo.Orders ADD wanted_response_id INT NULL';
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name='FK_Orders_WantedResponse')
    EXEC sp_executesql N'ALTER TABLE dbo.Orders WITH CHECK ADD CONSTRAINT FK_Orders_WantedResponse FOREIGN KEY (wanted_response_id) REFERENCES dbo.WantedResponses(id)';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.Orders') AND name='IX_Orders_wanted_response')
    EXEC sp_executesql N'CREATE INDEX IX_Orders_wanted_response ON dbo.Orders(wanted_response_id,id) WHERE wanted_response_id IS NOT NULL';

COMMIT;
