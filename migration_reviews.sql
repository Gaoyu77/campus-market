SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID('dbo.Reviews','U') IS NULL
BEGIN
    CREATE TABLE dbo.Reviews (
        id INT IDENTITY PRIMARY KEY,
        order_id INT NOT NULL,
        rating TINYINT NOT NULL,
        comment NVARCHAR(500) NOT NULL DEFAULT N'',
        created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT FK_Reviews_Order FOREIGN KEY (order_id) REFERENCES dbo.Orders(id),
        CONSTRAINT UQ_Reviews_Order UNIQUE (order_id),
        CONSTRAINT CK_Reviews_rating CHECK (rating BETWEEN 1 AND 5)
    );
END;

COMMIT;
