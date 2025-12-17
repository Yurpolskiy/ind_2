"""
Скрипт для запуска FastAPI сервера для обработки Stripe webhook'ов
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "payments.payments_api:app",
        host="localhost",
        port=4242,
        reload=True
    )

