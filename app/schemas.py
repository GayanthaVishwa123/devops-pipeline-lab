from datetime import datetime

from pydantic import BaseModel, ConfigDict, HttpUrl, TypeAdapter, field_validator


class LinkCreate(BaseModel):
    target_url: str

    @field_validator("target_url")
    @classmethod
    def validate_target_url(cls, value: str) -> str:
        return str(TypeAdapter(HttpUrl).validate_python(value))


class LinkResponse(BaseModel):
    short_code: str
    target_url: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LinkStats(LinkResponse):
    click_count: int
