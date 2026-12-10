SELECT w.id AS 求购号, w.title AS 求购物品, w.status AS 求购状态,
       r.id AS 应征号, r.status AS 应征状态, p.title AS 应征商品,
       p.status AS 商品状态, o.id AS 订单号, o.status AS 订单状态,
       o.price_cents / 100.0 AS 预约价_元, v.rating AS 评分, v.comment AS 评语
FROM WantedPosts w
LEFT JOIN WantedResponses r ON r.wanted_post_id=w.id
LEFT JOIN Products p ON p.id=r.product_id
LEFT JOIN Orders o ON o.wanted_response_id=r.id
LEFT JOIN Reviews v ON v.order_id=o.id
ORDER BY w.id DESC, r.id DESC, o.id DESC;
