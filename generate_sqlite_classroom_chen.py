"""Render the two classroom Chen diagrams from the released SQLite database."""
from pathlib import Path
import math
import sqlite3

from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

RELEASE = Path(__file__).resolve().parent / "sqlite-classroom"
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
# Coordinates describe the printed diagram in points on a shared horizontal grid.
NODES = {
    "Products": (265,365), "Users": (1030,365), "Orders": (1745,365),
    "Favorites": (640,213), "Reviews": (2180,365),
    "WantedPosts": (605,525), "UserInterests": (1415,525),
    "WantedResponses": (1030,690),
}
# Each row gives the parent, child, referencing columns, name of the relationship
# and its routing. The line is printed behind its diamond and the two entities.
EDGES = [
    ("Products","Orders","product_id seller_id","对应订单",(1030,133),[(265,133)],[(1745,133)]),
    ("Products","Favorites","product_id","被收藏",(450,289),[],[]),
    ("Users","Favorites","user_id","拥有收藏",(835,289),[],[]),
    ("Users","Products","owner_id","发布商品",(647,365),[],[]),
    ("Orders","Reviews","order_id","获得评价",(1970,365),[],[]),
    ("Users","Orders","buyer_id","买入",(1390,289),[],[]),
    ("Users","Orders","seller_id","卖出",(1390,402),[],[]),
    ("Users","UserInterests","user_id","关注分类",(1220,446),[],[]),
    ("Users","WantedPosts","buyer_id","发布求购",(816,446),[],[]),
    ("WantedPosts","WantedResponses","wanted_post_id","收到应征",(818,608),[],[]),
    ("Users","WantedResponses","seller_id","提交应征",(1030,525),[],[]),
    ("Products","WantedResponses","product_id seller_id","用于应征",(605,690),[(265,690)],[]),
    ("WantedResponses","Orders","wanted_response_id","产生订单",(1415,690),[],[(1745,690)]),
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


SCALE = 2
W, H = 2360, 1810
INK, EDGE = "#171614", "#393734"
FONT_DIR = Path("C:/Windows/Fonts")


class Plate:
    """Typeset Chen shapes on a white page, using the original classroom serif style."""
    def __init__(self):
        self.image = Image.new("RGB", (W * SCALE, H * SCALE), "white")
        self.pen = ImageDraw.Draw(self.image)

    @staticmethod
    @lru_cache(maxsize=96)
    def font(size, latin, bold):
        file = ("timesbd.ttf" if bold else "times.ttf") if latin else ("STZHONGS.TTF" if bold else "simsun.ttc")
        return ImageFont.truetype(str(FONT_DIR / file), round(size * SCALE))

    def text(self, x, y, value, size, bold=False, color=INK, anchor="mm"):
        latin = value.isascii()
        font = self.font(size, latin, bold)
        self.pen.text((round(x*SCALE),round(y*SCALE)), value, font=font, fill=color,
                      anchor=anchor, stroke_width=int(bold and not latin), stroke_fill=color)
        return font.getlength(value)/SCALE

    def line(self, pts, weight=1.65, color=EDGE):
        self.pen.line([(round(x*SCALE),round(y*SCALE)) for x,y in pts],fill=color,
                      width=round(weight*SCALE),joint="curve")

    def box(self, x, y, label):
        length=self.font(29,label.isascii(),True).getlength(label)/SCALE
        w=max(116,length+28)
        box=tuple(round(v*SCALE) for v in (x-w/2,y-21,x+w/2,y+21))
        self.pen.rectangle(box,fill="white",outline=INK,width=round(2.5*SCALE))
        self.text(x,y,label,29,True)

    def relation(self, x, y, label):
        dx,dy=78,26
        pts=[(x-dx,y),(x,y-dy),(x+dx,y),(x,y+dy)]
        self.pen.polygon([(round(px*SCALE),round(py*SCALE)) for px,py in pts],fill="white")
        self.line(pts+[pts[0]],2.1,INK)
        self.text(x,y,label,20,True)

    def attr(self, x, y, name, dtype, primary, radius):
        a,b=radius,25
        bbox=tuple(round(v*SCALE) for v in (x-a,y-b,x+a,y+b))
        self.pen.ellipse(bbox,fill="white",outline=EDGE,width=round(1.7*SCALE))
        length=self.text(x,y-7,name,21,primary)
        if primary:self.line([(x-length/2,y+3),(x+length/2,y+3)],1.3,INK)
        self.text(x,y+11,dtype,15,color=EDGE)


def render(cols, fks, uniques, cn, panel_dir=None):
    page=Plate()
    name=lambda t: TABLES[t] if cn else t
    page.text(W/2,52,"校园集市 E-R 图",58,True)
    # Cardinalities sit beside the wire. Never break the wire underneath a numeral.
    def cardinality(center, end, label, entity_name=None):
        dx,dy=end[0]-center[0],end[1]-center[1]
        dist=math.hypot(dx,dy)
        ux,uy=dx/dist,dy/dist
        boundary=1/(abs(ux)/78+abs(uy)/26)
        half_width=max(58,(page.font(29,entity_name.isascii(),True).getlength(entity_name)/SCALE+28)/2) if entity_name else 0
        inset=min(half_width/abs(ux) if ux else math.inf,21/abs(uy) if uy else math.inf) if entity_name else 0
        along=min(boundary+112,(boundary+dist-inset)/2)
        x,y=center[0]+ux*along,center[1]+uy*along
        if abs(ux)<.35:x+=27
        else:y-=17
        page.text(x,y,label,22,True)

    for p,c,fields,verb,center,bends1,bends2 in EDGES:
        route=[NODES[p],*bends1,center,*bends2,NODES[c]]
        page.line(route)
        keys=tuple(fields.split())
        assert (p,c,keys) in fks
        mandatory=all(v['notnull'] or v['pk'] for v in cols[c] if v['name'] in keys)
        unique=any(set(key)<=set(keys) for key in uniques[c])
        cardinality(center,bends1[-1] if bends1 else NODES[p],"1" if mandatory else "0..1",None if bends1 else name(p))
        cardinality(center,bends2[0] if bends2 else NODES[c],"0..1" if unique else "0..N",None if bends2 else name(c))
    for _,_,_,verb,pos,_,_ in EDGES:page.relation(*pos,verb)
    for table,pos in NODES.items():page.box(*pos,name(table))

    def group(table,cx,cy,small=False):
        values=list(cols[table])
        # Use a true elliptical orbit: close neighbours near the two sides are
        # separated vertically, while neighbours near the top separate horizontally.
        rx, ry = (177,102) if small else (356,111)
        if len(values)==2:
            angles=[math.pi,0]
        else:
            angles=[-math.pi/2+i*2*math.pi/len(values) for i in range(len(values))]
        locations=[(v,cx+rx*math.cos(a),cy+ry*math.sin(a)) for v,a in zip(values,angles)]
        for _,x,y in locations:page.line([(cx,cy),(x,y)],1.45)
        page.box(cx,cy,name(table))
        for field,x,y in locations:
            k=field['name']
            label=(TABLES[table]+'编号' if k=='id' else FIELDS[k]) if cn else k
            if cn and k=='price_cents':label='预约价（分）' if table=='Orders' else '标价（分）'
            primary=bool(field['pk'])
            fw=page.font(21,label.isascii(),primary).getlength(label)/SCALE
            detail=field['type'] + (' · 可空' if not(primary or field['notnull']) else '')
            dw=page.font(15,detail.isascii(),False).getlength(detail)/SCALE
            page.attr(x,y,label,detail,primary,max(61,fw*.64+13,dw*.65+12))

    page.line([(96,764),(W-96,764)],1.15)
    page.text(W/2,797,'实体属性',29,True)
    for table,x,y in [('Products',592,982),('Orders',1768,982),('WantedPosts',592,1279),
                      ('WantedResponses',1768,1279)]:group(table,x,y)
    for table,x in [('Users',296),('Favorites',884),('UserInterests',1476),('Reviews',2064)]:
        group(table,x,1574,True)
    page.line([(96,1718),(W-96,1718)],1.15)
    page.text(W/2,1757,'矩形表示实体，菱形表示联系，椭圆表示属性。下划线标出主键，联合主键的各字段分别加线。',22)
    out=RELEASE/'图表'/('校园集市_E-R图_中文版.png' if cn else '校园集市_E-R图_答辩投影.png')
    page.image.save(out,optimize=True,dpi=(300,300))
    if panel_dir is not None:
        def crop(label,bounds):
            page.image.crop(tuple(int(i*SCALE) for i in bounds)).save(panel_dir/label,optimize=True)
        def make_report_relations():
            # Split the drawing at the optional source of an order. Repeated entity
            # names denote the same table in both panels of the printed figure.
            nonlocal page
            master=page
            page=Plate()
            def band(nodes,links):
                for p,c,fields,center,before,after in links:
                    key=tuple(fields.split())
                    assert (p,c,key) in fks
                    page.line([nodes[p],*before,center,*after,nodes[c]])
                    mandatory=all(v['notnull'] or v['pk'] for v in cols[c] if v['name'] in key)
                    unique=any(set(q)<=set(key) for q in uniques[c])
                    cardinality(center,before[-1] if before else nodes[p],'1' if mandatory else '0..1',None if before else TABLES[p])
                    cardinality(center,after[0] if after else nodes[c],'0..1' if unique else '0..N',None if after else TABLES[c])
                for p,c,fields,center,before,after in links:
                    label=next(v[3] for v in EDGES if v[:3]==(p,c,fields))
                    page.relation(*center,label)
                for t,pos in nodes.items():page.box(*pos,TABLES[t])
            band({'Users':(155,215),'Products':(680,135),'Favorites':(1110,135),
                  'Orders':(680,395),'Reviews':(1110,395),'UserInterests':(155,455)},[
                ('Users','Products','owner_id',(419,175),[],[]),
                ('Users','Favorites','user_id',(620,44),[(155,44)],[(1110,44)]),
                ('Products','Favorites','product_id',(901,135),[],[]),
                ('Products','Orders','product_id seller_id',(680,260),[],[]),
                ('Users','Orders','buyer_id',(450,277),[],[]),
                ('Users','Orders','seller_id',(399,370),[],[]),
                ('Orders','Reviews','order_id',(901,395),[],[]),
                ('Users','UserInterests','user_id',(155,335),[],[])])
            band({'Users':(155,587),'Products':(155,898),'WantedPosts':(680,587),
                  'WantedResponses':(680,898),'Orders':(1110,898)},[
                ('Users','WantedPosts','buyer_id',(419,587),[],[]),
                ('WantedPosts','WantedResponses','wanted_post_id',(680,739),[],[]),
                ('Users','WantedResponses','seller_id',(410,745),[],[]),
                ('Products','WantedResponses','product_id seller_id',(419,898),[],[]),
                ('WantedResponses','Orders','wanted_response_id',(901,898),[],[])])
            page.line([(80,510),(1184,510)],1,'#aaaaaa')
            crop('八表实体联系.png',(39,1,1226,950))
            page=master
        make_report_relations()
        # For A4 printing, place two large entities on separate lines, followed
        # by the two smaller entities. The attributes use the same artwork as the master.
        for output, rectangles in [
            ('八表实体属性.png',[(36,835,1148,1125),(1212,835,2324,1125),(36,1424,1150,1705)]),
            ('八表实体属性_求购.png',[(36,1132,1148,1421),(1212,1132,2324,1421),(1195,1424,2339,1705)])
        ]:
            parts=[page.image.crop(tuple(v*SCALE for v in box)) for box in rectangles]
            combined=Image.new('RGB',(max(im.width for im in parts),sum(im.height for im in parts)+32*SCALE),'white')
            y=0
            for im in parts:
                combined.paste(im,((combined.width-im.width)//2,y))
                y+=im.height+16*SCALE
            combined.save(panel_dir/output,optimize=True)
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
        panels = RELEASE.parent / "docs" / "配图"
        print(render(cols, fks, uniques, cn, panels if not cn else None))
