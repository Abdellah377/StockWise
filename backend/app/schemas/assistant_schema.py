from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)


class RecommendationCard(BaseModel):
    ingredient_name: str
    unit: str
    usable_stock: float
    predicted_demand: float | None = None
    recommended_quantity: float
    requested_delivery_date: str | None = None
    estimated_cost: float | None = None
    explanation: str = ""
    warnings: list[str] = []
    source: str = "purchasing_optimizer"


class DailyPoint(BaseModel):
    date: str
    quantity: float


class DemandForecastData(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    ingredient_name: str
    unit: str
    forecast_start_date: str
    weekly_total: float
    daily_predictions: list[DailyPoint]
    model_version: str
    provenance: str
    highest_day: DailyPoint | None = None


class DemandForecastComponent(BaseModel):
    type: Literal["demand_forecast"]
    id: str
    data: DemandForecastData


class ComparisonItem(BaseModel):
    ingredient_name: str
    unit: str
    weekly_total: float
    highest_day: DailyPoint | None = None
    daily_predictions: list[DailyPoint] = []


class DemandComparisonData(BaseModel):
    items: list[ComparisonItem]
    provenance: str


class DemandComparisonComponent(BaseModel):
    type: Literal["demand_comparison"]
    id: str
    data: DemandComparisonData


class InventoryItem(BaseModel):
    ingredient_name: str
    unit: str
    stock: float | None = None
    minimum: float | None = None
    low_stock: bool = False
    status: str = "ok"
    stock_recorded: bool = True
    lots: list[dict] = []
    note: str | None = None


class InventoryTableData(BaseModel):
    items: list[InventoryItem]
    simulation: bool = False
    title: str | None = None


class InventoryTableComponent(BaseModel):
    type: Literal["inventory_table"]
    id: str
    data: InventoryTableData


class StockRiskItem(BaseModel):
    ingredient_name: str
    unit: str
    stock: float
    weekly_demand: float
    shortage: float
    coverage: float | None = None
    status: str


class StockRiskData(BaseModel):
    items: list[StockRiskItem]
    simulation: bool


class StockRiskComponent(BaseModel):
    type: Literal["stock_risk"]
    id: str
    data: StockRiskData


class PurchasingItem(BaseModel):
    ingredient_name: str
    unit: str
    predicted_demand: float | None = None
    usable_stock: float | None = None
    safety_stock: float | None = None
    recommended_quantity: float | None = None
    purchase_needed: bool = False
    delivery_date: str | None = None
    estimated_cost: float | None = None
    supplier: str | None = None
    first_shortage_date: str | None = None
    explanation: str = ""
    warnings: list[str] = []


class PurchasingRecommendationData(PurchasingItem):
    simulation: bool = False


class PurchasingRecommendationComponent(BaseModel):
    type: Literal["purchasing_recommendation"]
    id: str
    data: PurchasingRecommendationData


class PurchasingSummary(BaseModel):
    ingredients_considered: int
    ingredients_calculated: int
    ingredients_skipped: int
    purchase_needed_count: int
    estimated_total_cost: float | None = None
    currency: str = "MAD"
    quantities_note: str | None = None


class PurchasingPlanData(BaseModel):
    items: list[PurchasingItem]
    summary: PurchasingSummary
    simulation: bool
    forecast_start_date: str
    delivery_date: str


class PurchasingPlanComponent(BaseModel):
    type: Literal["purchasing_plan"]
    id: str
    data: PurchasingPlanData


class ExpiringLotItem(BaseModel):
    ingredient_name: str | None = None
    unit: str | None = None
    lot_id: int | str | None = None
    quantity: float
    official_expiration: str
    estimated_quality_limit: str | None = None
    status: str
    days_left: int


class ExpiringLotsData(BaseModel):
    items: list[ExpiringLotItem]
    within_days: int
    simulation: bool = False


class ExpiringLotsComponent(BaseModel):
    type: Literal["expiring_lots"]
    id: str
    data: ExpiringLotsData


class SalesPoint(BaseModel):
    date: str
    total: float


class SalesTrendData(BaseModel):
    points: list[SalesPoint]
    total: float
    currency: str = "MAD"


class SalesTrendComponent(BaseModel):
    type: Literal["sales_trend"]
    id: str
    data: SalesTrendData


class PopularDishItem(BaseModel):
    dish_name: str
    quantity_sold: float
    revenue: float


class PopularDishesData(BaseModel):
    items: list[PopularDishItem]


class PopularDishesComponent(BaseModel):
    type: Literal["popular_dishes"]
    id: str
    data: PopularDishesData


class ConsumptionItem(BaseModel):
    ingredient_name: str
    unit: str
    real_quantity: float
    theoretical_quantity: float
    records: int


class ConsumptionSummaryData(BaseModel):
    items: list[ConsumptionItem]


class ConsumptionSummaryComponent(BaseModel):
    type: Literal["consumption_summary"]
    id: str
    data: ConsumptionSummaryData


class RecipeIngredient(BaseModel):
    ingredient_name: str
    quantity: float
    unit: str


class RecipeItem(BaseModel):
    dish_name: str
    recipe_name: str
    ingredients: list[RecipeIngredient]


class RecipesData(BaseModel):
    items: list[RecipeItem]


class RecipesComponent(BaseModel):
    type: Literal["recipes"]
    id: str
    data: RecipesData


class KpiItem(BaseModel):
    label: str
    value: float | int | str
    unit: str | None = None


class KpiSummaryData(BaseModel):
    items: list[KpiItem]
    note: str | None = None


class KpiSummaryComponent(BaseModel):
    type: Literal["kpi_summary"]
    id: str
    data: KpiSummaryData


AssistantComponent = Annotated[
    Union[
        DemandForecastComponent,
        DemandComparisonComponent,
        InventoryTableComponent,
        StockRiskComponent,
        PurchasingRecommendationComponent,
        PurchasingPlanComponent,
        ExpiringLotsComponent,
        SalesTrendComponent,
        PopularDishesComponent,
        ConsumptionSummaryComponent,
        RecipesComponent,
        KpiSummaryComponent,
    ],
    Field(discriminator="type"),
]


class AssistantChatResponse(BaseModel):
    conversation_id: str
    message_id: int | str
    reply: str
    components: list[AssistantComponent] = []
    simulation: bool = False
    suggestions: list[str] = []
    warnings: list[str] = []
    tools_used: list[str] = []
    recommendations: list[RecommendationCard] = []


class AssistantConversationSummary(BaseModel):
    id: str
    title: str
    created_at: str | None = None
    updated_at: str | None = None
    message_count: int = 0


class AssistantMessageRead(BaseModel):
    id: int
    role: str
    content: str
    components: list[dict] = []
    created_at: str | None = None


class AssistantConversationDetail(AssistantConversationSummary):
    context: dict = {}
    messages: list[AssistantMessageRead] = []


class AssistantConversationList(BaseModel):
    conversations: list[AssistantConversationSummary] = []
