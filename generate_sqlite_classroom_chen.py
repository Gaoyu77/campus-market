"""Render the two classroom Chen diagrams from the released SQLite database."""
from pathlib import Path
import math
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Ellipse, Polygon, Rectangle
from PIL import ImageFont


RELEASE = Path(__file__).resolve().parent / "sqlite-classroom"
W, H = 3000, 1570
INK = "#000000"
LINE, RULE = "#161616", "#444444"
FONTS = [Path("C:/Windows/Fonts/msyh.ttc"), Path("C:/Windows/Fonts/msyhbd.ttc")]
TABLES = {
    "Users": "用户", "Products": "商品", "Orders": "订单", "Favorites": "收藏",
    "WantedPosts": "求购帖", "WantedResponses": "求购应征", "Reviews": "订单评价",
    "UserInterests": "用户兴趣",
}
FIELDS = {
    "id": "编号", "display_name": "显示名称", "is_demo": "演示用户标记",
    "owner_id": "发布者编号", "title": "标题", "category": "类别", "condition": "成色",
    "price_cents": "价格（分）", "campus": "校区", "description": "描述", "image_data": "图片数据",
    "status": "状态", "created_at": "创建时间", "updated_at": "更新时间",
    "product_id": "商品编号", "buyer_id": "买家编号", "seller_id": "卖家编号",
    "wanted_response_id": "求购应征编号", "user_id": "用户编号", "budget_cents": "预算（分）",
    "wanted_post_id": "求购帖编号", "order_id": "订单编号", "rating": "评分", "comment": "评语",
}
NODES = {
    "Products": (140, 353), "Orders": (960, 353), "WantedResponses": (550, 1090),
    "Users": (550, 635), "Favorites": (530, 435), "WantedPosts": (328, 820),
    "UserInterests": (835, 790), "Reviews": (960, 195),
}
# The two point lists are bends before/after the relationship, in parent-to-child order.
EDGES = [
    ("Products", "Orders", "product_id seller_id", "交易商品", (560, 290), [], []),
    ("Products", "Favorites", "product_id", "被收藏", (336, 388), [], []),
    ("Users", "Favorites", "user_id", "添加收藏", (536, 531), [], []),
    ("Users", "Products", "owner_id", "发布商品", (333, 496), [], []),
    ("Orders", "Reviews", "order_id", "获得评价", (960, 271), [], []),
    ("Users", "Orders", "buyer_id", "购买", (726, 447), [(646, 527)], [(824, 396)]),
    ("Users", "Orders", "seller_id", "出售", (839, 539), [(710, 594)], [(949, 462)]),
    ("Users", "UserInterests", "user_id", "登记兴趣", (694, 712), [], []),
    ("Users", "WantedPosts", "buyer_id", "发布求购", (432, 732), [], []),
    ("WantedPosts", "WantedResponses", "wanted_post_id", "收到应征", (425, 947), [], []),
    ("Users", "WantedResponses", "seller_id", "提交应征", (550, 873), [], []),
    ("Products", "WantedResponses", "product_id seller_id", "提供商品", (146, 813),
     [(88, 527), (88, 678)], [(213, 971), (345, 1061)]),
    ("WantedResponses", "Orders", "wanted_response_id", "转为订单", (1046, 805),
     [(856, 1044), (1004, 939)], [(1083, 669), (1083, 496)]),
]


def schema(db):
    db.row_factory = sqlite3.Row
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert tables == TABLES.keys(), tables
    cols, fks, uniques = {}, {}, {}
    for table in tables:
        cols[table] = list(db.execute(f'PRAGMA table_info("{table}")'))
        unique = set()
        for idx in db.execute(f'PRAGMA index_list("{table}")'):
            if idx["unique"] and not idx["partial"]:
                unique.add(tuple(r["name"] for r in db.execute(f'PRAGMA index_info("{idx["name"]}")')))
        uniques[table] = unique
        grouped = {}
        for row in db.execute(f'PRAGMA foreign_key_list("{table}")'):
            grouped.setdefault(row["id"], []).append(row)
        for rows in grouped.values():
            rows.sort(key=lambda r: r["seq"])
            fields = tuple(r["from"] for r in rows)
            fks[rows[0]["table"], table, fields] = tuple(r["to"] for r in rows)
    assert set(fks) == {(p, c, tuple(s.split())) for p, c, s, *_ in EDGES}
    for child in ("Orders", "WantedResponses"):
        assert fks["Products", child, ("product_id", "seller_id")] == ("id", "owner_id")
    assert ("wanted_post_id", "product_id") in uniques["WantedResponses"]
    assert ("id", "owner_id") in uniques["Products"]
    assert ("order_id",) in uniques["Reviews"]
    assert all(("wanted_response_id",) != u for u in uniques["Orders"])
    active = db.execute("SELECT sql FROM sqlite_schema WHERE name='active_order'").fetchone()[0]
    assert "uniqueindexactive_orderonorders(product_id)wherestatus='reserved'" in "".join(active.lower().split())
    return cols, fks, uniques


def width(value, size, bold=False):
    return ImageFont.truetype(str(FONTS[bold]), round(size * 4)).getlength(value) / 4


def render(cols, fks, uniques, cn):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, W), ylim=(H, 0), aspect="equal")
    ax.axis("off")

    def text(x, y, value, size=20, bold=False, color=INK, align="center", mask=False):
        bg = dict(facecolor="white", edgecolor="none", pad=1.25) if mask else None
        ax.text(x, y, value, va="center", ha=align, color=color, bbox=bg, zorder=4,
                fontproperties=FontProperties(fname=str(FONTS[bold]), size=size * .72))

    def wire(points, color=LINE, thick=1.65):
        x, y = zip(*points)
        ax.plot(x, y, color=color, linewidth=thick * .72, solid_capstyle="round", zorder=1)

    def tbl(name):
        return TABLES[name] if cn else name

    def entity(x, y, name):
        label = tbl(name)
        w = max(103, width(label, 24, True) + 32)
        ax.add_patch(Rectangle((x-w/2, y-24), w, 48, facecolor="white", edgecolor=INK,
                               linewidth=1.9, zorder=3))
        text(x, y-1, label, 24, True, INK)
        return w

    def diamond(x, y, label):
        ax.add_patch(Polygon([(x-66,y), (x,y-28), (x+66,y), (x,y+28)],
                             facecolor="white", edgecolor=INK, lw=1.4, zorder=3))
        text(x, y-1, label, 18, True, INK)

    def toward(a, b, length):
        dx, dy = b[0] - a[0], b[1] - a[1]
        factor = length / math.hypot(dx, dy)
        return a[0]+dx*factor, a[1]+dy*factor

    def relation_endpoint(center, path, table, cardinality):
        # Anchor the cardinality to the relationship side of each leg. This stays
        # unambiguous where several relationships converge on the same entity.
        a, b = center, path[0]
        length = math.dist(a, b)
        dx, dy = abs(a[0]-b[0])/length, abs(a[1]-b[1])/length
        border = 1 / (dx/66 + dy/28)
        extent = min((width(tbl(table), 24, True)+32)/2/dx if dx else math.inf,
                     24/dy if dy else math.inf) if len(path) == 1 else 0
        middle = border + .47 * (length-border-extent)
        p, q = toward(a, b, middle)
        # A vertical leg needs a side label so the text does not obscure the line.
        if dx < .35:
            p += 9
            text(p, q, cardinality, 17, True, INK, align="left", mask=True)
        else:
            text(p, q-1, cardinality, 17, True, INK, mask=True)

    text(43, 56, "校园集市 E-R 图", 53, True, align="left")
    text(2955, 62, "SQLite   /   8 个实体   ·   13 个联系   ·   48 个属性", 26, color=INK, align="right")
    wire([(43, 103), (2957, 103)], INK, 2.2)
    text(43, 145, "实体与联系", 31, True, align="left")
    text(1167, 145, "实体属性", 31, True, align="left")
    text(2957, 145, "同名矩形对应左图实体    ·    属性名下划线表示主键    ·    可空字段单独标注",
         19, color=INK, align="right")
    wire([(1136, 129), (1136, 1525)], RULE, 1.3)
    for parent, child, fields, label, center, before, after in EDGES:
        fields = tuple(fields.split())
        assert (parent, child, fields) in fks
        path = [NODES[parent], *before, center, *after, NODES[child]]
        wire(path)
        diamond(*center, label)
        required = all(col["notnull"] or col["pk"] for col in cols[child] if col["name"] in fields)
        unique_fk = any(set(u) <= set(fields) for u in uniques[child])
        relation_endpoint(center, list(reversed([NODES[parent], *before])), parent,
                          "1" if required else "0..1")
        relation_endpoint(center, [*after, NODES[child]], child, "0..1" if unique_fk else "0..N")
    for name, (x,y) in NODES.items():
        entity(x, y, name)

    def attributes(table, left, right, top, bottom):
        values = cols[table]
        mid = (left + right) / 2
        # Two opposed fans keep every oval directly connected to its entity,
        # with the SQLite column order running left-to-right across each row.
        cut = (len(values)+1)//2
        rows = [values[:cut], values[cut:]]
        cy = (top+bottom)/2
        rect_width = entity(mid, cy, table)
        for sign, items in zip((-1, 1), rows):
            n = len(items)
            spacing = min((right-left-8)/n, 228)
            for i, col in enumerate(items):
                x = mid + (i-(n-1)/2)*spacing
                y = cy + sign*100
                key, primary = col["name"], bool(col["pk"])
                label = (TABLES[table]+"编号" if key=="id" else FIELDS[key]) if cn else key
                if cn and table=="Orders" and key=="price_cents":
                    label = "成交价（分）"
                if cn and table=="Products" and key=="price_cents":
                    label = "标价（分）"
                size = 22
                oval_w = min(spacing-6, max(124, width(label,size,primary)*1.15 + 27))
                while width(label,size,primary) > .84*oval_w:
                    size -= .5
                detail = col["type"] + (" · 可空" if not (primary or col["notnull"]) else "")
                oval_w = max(oval_w, width(detail,17)+23)
                assert oval_w <= spacing-2, (table, key, oval_w, spacing)
                # Exclusive ports at each entity and ellipse edge avoid wire crossings.
                port = mid + (i-(n-1)/2) * min(23, (rect_width-16)/max(1,n-1))
                wire([(port, cy+sign*24), (x, y-sign*33)], LINE, 1.4)
                ax.add_patch(Ellipse((x,y),oval_w,66, facecolor="white", edgecolor=INK,
                                     lw=1.05, zorder=3))
                text(x, y-11, label, size, primary)
                if primary:
                    half = width(label, size, True)/2
                    ax.plot([x-half,x+half], [y+2,y+2], color=INK, lw=1.05, zorder=5)
                text(x, y+15, detail, 17, color=INK)

    rows = [("Products", "Orders"), ("WantedPosts", "WantedResponses"),
            ("Users", "Reviews"), ("Favorites", "UserInterests")]
    for i, tables in enumerate(rows):
        top, bottom = 172+i*340, 502+i*340
        for (left, right), table in zip([(1167,2042),(2082,2957)], tables):
            attributes(table, left, right, top, bottom)
        if i < len(rows)-1:
            wire([(1167,bottom+5),(2957,bottom+5)], RULE, 1)
    wire([(43,1159),(1106,1159)], RULE, 1.3)
    text(43,1199,"读图与约束",26,True,align="left")
    notes = [
        "矩形表示实体，菱形表示联系，椭圆表示属性。每个联系对应一组外键。",
        "连线一侧的数字表示每条对端记录可关联的本端记录数。1 为恰好一条，",
        "0..1 为零或一条，0..N 为零到多条。例如，一笔订单最多关联一条评价。",
        "“交易商品”和“提供商品”均按商品编号、卖家编号共同关联商品及其发布者。",
        "同一求购帖对同一商品仅可应征一次。一件商品同时最多有一笔预订中订单。",
        "收藏的用户、商品共同构成主键。用户兴趣的用户、类别共同构成主键。",
    ]
    for i, line in enumerate(notes):
        text(43,1244+i*44,line,22,color=INK,align="left")
    fn = "校园集市_E-R图_中文版.png" if cn else "校园集市_E-R图_答辩投影.png"
    out = RELEASE / "图表" / fn
    fig.savefig(out, dpi=200, facecolor="white")
    plt.close(fig)
    return out


if __name__ == "__main__":
    with sqlite3.connect((RELEASE/"data"/"CampusMarket.sqlite3").as_uri()+"?mode=ro", uri=True) as db:
        cols, fks, uniques = schema(db)
        with sqlite3.connect(":memory:") as fresh:
            fresh.executescript((RELEASE/"app"/"schema.sql").read_text(encoding="utf-8-sig"))
            expected = schema(fresh)
            assert (cols, fks, uniques) == expected, "Packaged database and schema.sql differ"
    print(f"{len(cols)} entities, {sum(map(len,cols.values()))} attributes, {len(fks)} relationships")
    for cn in (False,True):
        print(render(cols, fks, uniques, cn))
