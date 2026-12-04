import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.trusted_proxy import TrustedProxyMiddleware
from app.core.observability import install_observability
from app.core.tracing import install_tracing
from app.core.database_tracing import uninstall_database_tracing
from app.db.database import engine
from app.api import expenses, financial_documents, financial_reports, payment_assistance
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.groups import router as groups_router
from app.api.balances import router as balances_router
from app.api.settlements import router as settlements_router
from app.api.payments import router as payments_router
from app.api.payment_requests import router as payment_requests_router
from app.api.notifications import router as notifications_router
from app.core.redis_client import initialize_redis, close_redis
from starlette.concurrency import run_in_threadpool


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        initialize_redis()

        yield

    finally:
        try:
            await run_in_threadpool(close_redis)

        finally:
            provider = getattr(
                app.state,
                "tracer_provider",
                None,
            )

            if provider is not None:
                try:
                    uninstall_database_tracing(engine)
                finally:
                    provider.shutdown()

app = FastAPI(
    title=settings.APP_NAME,
    description="Shared Expense and Payment Reconciliation Platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

install_observability(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.TRUSTED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(groups_router)
app.include_router(expenses.router)
app.include_router(balances_router)
app.include_router(settlements_router)
app.include_router(payments_router)
app.include_router(payment_requests_router)
app.include_router(notifications_router)
app.include_router(financial_reports.router)
app.include_router(financial_documents.router)
app.include_router(payment_assistance.router)


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ledgersplit-api",
    }


install_tracing(app)
if os.environ.get("LEDGERSPLIT_REQUIRE_PROXY") == "true":
    app.add_middleware(
        TrustedProxyMiddleware,
        token=os.environ["LEDGERSPLIT_PROXY_TOKEN"],
        allow_direct_metrics=os.getenv("LEDGERSPLIT_ALLOW_DIRECT_METRICS", "true") == "true",
    )
