from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class ExtractRequest(BaseModel):
    url: HttpUrl
    output_format: Literal["markdown", "html"] = "markdown"
    wait_until: Literal["load", "domcontentloaded", "networkidle"] = "domcontentloaded"
    timeout_ms: int = Field(default=30000, ge=1000, le=120000)


class ExtractResponse(BaseModel):
    url: str
    title: str
    status_code: int | None
    output_format: Literal["markdown", "html"]
    content: str
