from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.policy import ExpenseCategory


class HospitalLineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    line_item_id: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=200)
    category: ExpenseCategory
    amount_paise: int = Field(ge=0)
    includes_tax: bool = False


class HospitalEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estimate_id: str = Field(default="estimate-1", min_length=1, max_length=80)
    room_category: str = Field(default="Custom room", min_length=1, max_length=120)
    daily_room_cost_paise: int = Field(ge=0)
    chargeable_days: int = Field(ge=0, le=365)
    line_items: list[HospitalLineItem] = Field(min_length=1, max_length=100)
    currency: Literal["INR"] = "INR"

