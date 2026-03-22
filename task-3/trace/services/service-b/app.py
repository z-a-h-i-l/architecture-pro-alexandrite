import os
import time
import random
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# Настройка провайдера трейсов
def init_tracer(service_name: str):
    resource = Resource(attributes={"service.name": service_name})
    provider = TracerProvider(resource=resource)
    
    otlp_exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger-collector:4317"),
        insecure=True
    )
    processor = BatchSpanProcessor(otlp_exporter)
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)

init_tracer("calculation-service")

# Инструментация
app = FastAPI(title="Calculation Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)

tracer = trace.get_tracer(__name__)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "calculation-service"}

@app.get("/calculate/{order_id}")
async def calculate_price(order_id: str):
    """
    Endpoint для расчёта стоимости заказа.
    Имитирует сложную бизнес-логику с задержкой.
    """
    with tracer.start_as_current_span("calculate_price") as span:
        span.set_attribute("order.id", order_id)
        span.add_event("calculation_started")
        
        # Имитация этапов расчёта
        with tracer.start_as_current_span("load_3d_model") as load_span:
            load_span.set_attribute("model.format", "stl")
            time.sleep(random.uniform(0.1, 0.3))  # Имитация загрузки
            
        with tracer.start_as_current_span("analyze_geometry") as analyze_span:
            polycount = random.randint(1000, 50000)
            analyze_span.set_attribute("model.polycount", polycount)
            time.sleep(random.uniform(0.2, 0.5))  # Имитация анализа
            
        with tracer.start_as_current_span("calculate_materials") as calc_span:
            material_cost = round(polycount * 0.001 * random.uniform(0.8, 1.2), 2)
            calc_span.set_attribute("calculation.material_cost", material_cost)
            time.sleep(random.uniform(0.1, 0.2))
        
        total_price = round(material_cost + random.uniform(5, 20), 2)
        duration_ms = int(time.time() * 1000) % 10000  # mock duration
        
        span.set_attribute("calculation.total_price", total_price)
        span.add_event("calculation_completed", attributes={
            "price": total_price,
            "currency": "RUB"
        })
        
        return {
            "order_id": order_id,
            "price": total_price,
            "currency": "RUB",
            "duration_ms": duration_ms,
            "details": {
                "polycount": polycount,
                "material_cost": material_cost
            }
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8081)