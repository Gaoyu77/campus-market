IF OBJECT_ID(N'dbo.UserInterests', N'U') IS NULL
    CREATE TABLE dbo.UserInterests (
        user_id NVARCHAR(40) NOT NULL REFERENCES dbo.Users(id),
        category NVARCHAR(30) NOT NULL,
        CONSTRAINT PK_UserInterests PRIMARY KEY (user_id, category),
        CONSTRAINT CK_UserInterests_category CHECK (
            category IN (N'教材书籍', N'数码电子', N'生活好物', N'运动出行', N'服饰配件')
        )
    );
