PRAGMA foreign_keys = ON;
CREATE TABLE Users (
    id TEXT PRIMARY KEY NOT NULL,
    display_name TEXT NOT NULL,
    is_demo INTEGER NOT NULL CHECK (is_demo IN (0, 1))
);
CREATE TABLE Products (
    id INTEGER PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES Users(id),
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 45),
    category TEXT NOT NULL,
    condition TEXT NOT NULL CHECK (condition IN ('全新未用','几乎全新','正常使用')),
    price_cents INTEGER NOT NULL CHECK (typeof(price_cents)='integer' AND price_cents BETWEEN 0 AND 99999900),
    campus TEXT NOT NULL CHECK (campus IN ('东校区','西校区','南校区')),
    description TEXT NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 1000),
    image_data TEXT,
    status TEXT NOT NULL DEFAULT 'on_sale' CHECK (status IN ('on_sale','off_shelf','reserved','sold')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime')),
    UNIQUE (id, owner_id)
);
CREATE TABLE Orders (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL,
    buyer_id TEXT NOT NULL REFERENCES Users(id),
    seller_id TEXT NOT NULL REFERENCES Users(id),
    price_cents INTEGER NOT NULL CHECK (typeof(price_cents)='integer' AND price_cents >= 0),
    status TEXT NOT NULL CHECK (status IN ('reserved','cancelled','completed')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime')),
    CHECK (buyer_id <> seller_id),
    FOREIGN KEY(product_id, seller_id) REFERENCES Products(id, owner_id)
);
CREATE UNIQUE INDEX active_order ON Orders(product_id) WHERE status='reserved';
CREATE INDEX product_owner ON Products(owner_id, created_at DESC);
CREATE INDEX product_status ON Products(status, created_at DESC);
CREATE TABLE Favorites (
    user_id TEXT NOT NULL REFERENCES Users(id),
    product_id INTEGER NOT NULL REFERENCES Products(id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime')),
    PRIMARY KEY(user_id, product_id)
);

CREATE TABLE WantedPosts (
 id INTEGER PRIMARY KEY, buyer_id TEXT NOT NULL REFERENCES Users(id),
 title TEXT NOT NULL, category TEXT NOT NULL, campus TEXT NOT NULL,
 budget_cents INTEGER NOT NULL CHECK(typeof(budget_cents)='integer' AND budget_cents BETWEEN 0 AND 99999900),
 description TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','reserved','fulfilled','closed')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime'))
);
CREATE TABLE WantedResponses (
 id INTEGER PRIMARY KEY, wanted_post_id INTEGER NOT NULL REFERENCES WantedPosts(id),
 product_id INTEGER NOT NULL, seller_id TEXT NOT NULL REFERENCES Users(id),
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','accepted','closed')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime')),
 UNIQUE(wanted_post_id,product_id), FOREIGN KEY(product_id,seller_id) REFERENCES Products(id,owner_id)
);
ALTER TABLE Orders ADD COLUMN wanted_response_id INTEGER REFERENCES WantedResponses(id);
CREATE TABLE Reviews (
 id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL UNIQUE REFERENCES Orders(id),
 rating INTEGER NOT NULL CHECK(typeof(rating)='integer' AND rating BETWEEN 1 AND 5),
 comment TEXT NOT NULL DEFAULT '' CHECK(length(comment)<=500),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now','localtime'))
);
CREATE TABLE UserInterests (
 user_id TEXT NOT NULL REFERENCES Users(id),
 category TEXT NOT NULL CHECK(category IN ('教材书籍','数码电子','生活好物','运动出行','服饰配件')),
 PRIMARY KEY(user_id,category)
);
