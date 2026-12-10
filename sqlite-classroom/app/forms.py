from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, field_validator

class ProductInput(BaseModel):
    title: str = Field(min_length=1, max_length=45)
    category: str = Field(min_length=1, max_length=30)
    condition: Literal['全新未用', '几乎全新', '正常使用']
    price: Decimal = Field(ge=0, le=999999, decimal_places=2)
    campus: Literal['东校区', '西校区', '南校区']
    description: str = Field(min_length=1, max_length=1000)
    image_data: str | None = Field(default=None, max_length=14_000_000)

    @field_validator('title', 'description', 'category')
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('不能只填写空格')
        return value

    @field_validator('image_data')
    @classmethod
    def image_type(cls, value):
        if value is not None and not value.startswith(('data:image/jpeg;base64,', 'data:image/png;base64,', 'data:image/webp;base64,')):
            raise ValueError('图片须为 JPEG、PNG 或 WebP 数据')
        return value


class StatusInput(BaseModel):
    status: Literal['on_sale', 'off_shelf']

class WantedPostInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=30)
    campus: Literal['东校区', '西校区', '南校区']
    budget: Decimal = Field(ge=0, le=999999, decimal_places=2)
    description: str = Field(min_length=1, max_length=500)

    @field_validator('title', 'description', 'category')
    @classmethod
    def wanted_nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('不能只填写空格')
        return value


class WantedResponseInput(BaseModel):
    product_id: int = Field(gt=0)


class ReviewInput(BaseModel):
    rating: int = Field(ge=1, le=5, strict=True)
    comment: str = Field(default='', max_length=500)
