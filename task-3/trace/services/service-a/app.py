import os
import requests
from fastapi import FastAPI, HTTPException
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.propagate import inject, set_global_textmap
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

# Настройка провайдера трейсов
def init_tracer(service_name: str):
    resource = Resource(attributes={"service.name": service_name})
    provider = TracerProvider(resource=resource)
    
    # Отправка трейсов в Jaeger через OTLP
    otlp_exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger-collector:4317"),
        insecure=True
    )
    processor = BatchSpanProcessor(otlp_exporter)
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)
    set_global_textmap(TraceContextTextMapPropagator())

init_tracer("order-service")

# Инструментация фреймворков
app = FastAPI(title="Order Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)
RequestsInstrumentor().instrument()

tracer = trace.get_tracer(__name__)

SERVICE_B_URL = os.getenv("SERVICE_B_URL", "http://service-b:8081")

@app.get("/health")
async def health():
    return {"status": "ok", "service": "order-service"}

@app.get("/order/{order_id}")
async def get_order(order_id: str):
    """
    Endpoint для получения заказа.
    При вызове делает запрос к service-b для расчёта стоимости.
    Весь вызов попадает в один трейс.
    """
    with tracer.start_as_current_span("get_order") as span:
        span.set_attribute("order.id", order_id)
        span.add_event("order_processing_started")
        
        # Подготовка заголовков для propagation контекста трейсинга
        headers = {}
        inject(headers)
        
        # Вызов service-b с передачей контекста трейса
        try:
            response = requests.get(
                f"{SERVICE_B_URL}/calculate/{order_id}",
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            calculation_result = response.json()
        except requests.exceptions.RequestException as e:
            span.record_exception(e)
            span.set_attribute("error", True)
            raise HTTPException(status_code=502, detail=f"Failed to call calculation service: {str(e)}")
        
        span.add_event("calculation_completed", attributes={
            "calculation.price": calculation_result.get("price"),
            "calculation.duration_ms": calculation_result.get("duration_ms")
        })
        
        return {
            "order_id": order_id,
            "status": "processed",
            "calculation": calculation_result,
            "message": "Order processed successfully"
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)