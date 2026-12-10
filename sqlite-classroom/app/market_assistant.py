"""Translate a buyer's request into editable catalogue filters."""
import json
import os
import re
from pathlib import Path
from typing import Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

router = APIRouter()
CATEGORIES = {
    '教材书籍': ('教材', '课本', '书籍', '讲义', '习题册'),
    '数码电子': ('数码', '耳机', '键盘', '鼠标', '计算器'),
    '生活好物': ('台灯', '水杯'),
    '运动出行': ('自行车', '球拍', '篮球', '羽毛球'),
    '服饰配件': ('服饰', '背包'),
}
CAMPUSES = ('东校区', '南校区', '西校区')
DIGITS = str.maketrans('零〇一二两三四五六七八九', '001223456789')
UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000}
DIGIT = r'[0-9零〇一二两三四五六七八九]'
MONEY = re.compile(
    rf'(?P<whole>\d+(?:\.\d+)?|[零〇一二两三四五六七八九十百千万]+(?:点{DIGIT}+)?)'
    rf'(?:\s*[元块]钱?(?:(?P<change>{DIGIT})(?:(?P<unit>[角毛分])|(?=$|[\s，,。！？!?；;、的]|以内|以下|之内))'
    rf'(?:(?P<fen>{DIGIT})分)?)?)?'
)
BUDGET_PREFIX = re.compile(r'(?:预算(?:上限)?(?:是|为|在)?\s*(?:不超过|最多)?|不超过|最多|低于|上限)\s*[¥￥]?\s*$')
BUDGET_SUFFIX = re.compile(r'\s*(?:以内|以下|之内)')


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=240, pattern=r'\S')


class Filters(BaseModel):
    model_config = ConfigDict(extra='forbid')
    keyword: str = Field(max_length=100)
    campus: Literal['', '东校区', '南校区', '西校区']
    category: Literal['', '教材书籍', '数码电子', '生活好物', '运动出行', '服饰配件']
    max_price: float | None = Field(ge=0, le=999999, allow_inf_nan=False)


def money_value(amount):
    whole = amount['whole'].translate(DIGITS)
    if not any(ch in UNITS for ch in whole):
        value = float(whole.replace('点', '.'))
    else:
        integer, _, decimal = whole.partition('点')
        total = section = digit = 0
        for ch in integer:
            if ch == '万':
                total += (section + digit) * 10000
                section = digit = 0
            elif ch in UNITS:
                section += (digit or 1) * UNITS[ch]
                digit = 0
            else:
                digit = int(ch)
        # 口语中“两百五”是 250，“两百零五”是 205。
        if len(integer) >= 2 and integer[-1].isdigit() and integer[-2] in '百千万':
            digit *= UNITS[integer[-2]] // 10
        value = total + section + digit + float('0.' + decimal)
    if amount['change']:
        change = int(amount['change'].translate(DIGITS))
        cents = change if amount['unit'] == '分' else 10 * change
        cents += int((amount['fen'] or '0').translate(DIGITS))
        value = round(value + cents / 100, 2)
    return value


def extract_budget(text):
    for amount in MONEY.finditer(text):
        before, after = text[:amount.start()], text[amount.end():]
        prefix = BUDGET_PREFIX.search(before)
        suffix = BUDGET_SUFFIX.match(after)
        if prefix or suffix:
            before = before[:prefix.start()] if prefix else before
            after = after[suffix.end():] if suffix else after
            before = re.sub(r'(?:有没有|有)$', '', before)
            value = money_value(amount)
            return before + ' ' + after, value if value <= 999999 else None
    return text, None


def local_filters(text):
    campus = next((name for name in CAMPUSES if name in text), '')
    category = next((name for name, words in CATEGORIES.items()
                     if name in text or any(w in text for w in words)), '')
    keyword, price = extract_budget(text)
    if campus:
        keyword = re.sub(r'(?:我想在|我(?:现在)?在|在)?' + campus + r'的?', ' ', keyword)
    if category:
        keyword = keyword.replace(category, ' ')
    keyword = re.sub(r'^(?:[\s，,。！？!?、；;：:]|请问|请帮我|帮我|我想|想要|想买个?|想找个?|求购|购买|买个?|'
                     r'找找|找一下|找|有没有|要|的|一[本副个台辆套部把双件支只盏对])+', '', keyword)
    keyword = re.sub(r'(?:吗|呢|有没有|[\s，,。.！？!?、；;：:])+$', '', keyword)
    if category == '教材书籍':
        keyword = re.sub(r'(?:教材|课本|书籍)$', '', keyword)
    return Filters(keyword=keyword.strip()[:100], category=category, campus=campus, max_price=price)


def deepseek_filters(text, key):
    instructions = ('把用户的找物需求抽取为 JSON 对象，只有 keyword、campus、category、max_price 四个字段。'
                    'keyword 是适合商品标题子串匹配的核心词，例如数据库教材取数据库。'
                    'campus 可取东校区、西校区、南校区。category 可取' + '、'.join(CATEGORIES) +
                    '。未知文本字段填空字符串，最高预算 max_price 单位为元，未知填 null。')
    payload = {'model': os.environ.get('DEEPSEEK_MODEL') or 'deepseek-flash',
               'messages': [{'role': 'system', 'content': instructions}, {'role': 'user', 'content': text}],
               'response_format': {'type': 'json_object'}, 'thinking': {'type': 'disabled'}, 'max_tokens': 256}
    request = Request('https://api.deepseek.com/chat/completions', json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    with urlopen(request, timeout=7) as response:
        content = json.load(response)['choices'][0]['message']['content']
    return Filters.model_validate_json(content)


@router.post('/api/assistant/parse')
def parse_question(question: Question):
    key = os.getenv('DEEPSEEK_API_KEY', '').strip()
    if key:
        try:
            return {'mode': 'deepseek', 'filters': deepseek_filters(question.text, key)}
        except (OSError, URLError, ValueError, KeyError, IndexError, TypeError, ValidationError):
            return {'mode': 'fallback', 'filters': local_filters(question.text)}
    return {'mode': 'local', 'filters': local_filters(question.text)}


@router.get('/market-assistant.js', include_in_schema=False)
def assistant_script():
    return FileResponse(Path(__file__).with_name('market-assistant.js'), media_type='text/javascript')
