
from pydantic import BaseModel, EmailStr, Field
from typing import Literal


class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    city: str
    address: str = ""
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: float = Field(default=500, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    address: str = ""
    budget: float = Field(default=500, gt=0)


class ProfileUpdate(BaseModel):
    name: str | None = None
    city: str | None = None
    address: str | None = None
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] | None = None
    budget: float | None = Field(default=None, gt=0)


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=-20, le=20)


class UpdateCartQuantityRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class RemoveFromCartRequest(BaseModel):
    dish_id: str


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    customer_confirmed: bool = False
    high_value_acknowledged: bool = False


class AgentChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1)
    retry: bool = False


class AgentToolCall(BaseModel):
    name: str
    arguments: dict = Field(default_factory=dict)
    status: str
    result: dict | list | str | None = None
    result_summary: str | None = None


class AgentChatResponse(BaseModel):
    conversation_id: str
    reply: str
    tool_calls: list[AgentToolCall] = Field(default_factory=list)
    cart: dict | None = None
    requires_confirmation: bool = False