import os
import logging

import stripe
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException

from handlers.catalog_handler import on_success_payment

load_dotenv()

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
endpoint_secret = os.getenv("STRIPE_SECRET_WEBHOOK")

app = FastAPI()
logger = logging.getLogger(__name__)


@app.post("/stripe/webhook")
async def stripe_webhook(req: Request):
    payload = await req.body()
    sig_header = req.headers.get("Stripe-Signature")
    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=sig_header,
            secret=endpoint_secret,
        )
    except stripe.error.SignatureVerificationError as e:
        logger.error(f"Webhook provaluvsa, {e}")
        raise HTTPException(status_code=400, detail="Invalid signature")
    except ValueError as e:
        logger.error(f"Invalid payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        logger.info(f"Checkout session completed. Session ID: {session.get('id')}")
        logger.info(f"Metadata: {session.get('metadata')}")

        try:
            user_id = int(session["metadata"]["user_id"])
            tg_id = int(session["metadata"]["telegram_id"])
            total_amount = int(session["metadata"]["total_amount"])

            logger.info(
                f"Processing payment: user_id={user_id}, telegram_id={tg_id}, total_amount={total_amount}"
            )
            await on_success_payment(
                user_id=user_id, total_amount=total_amount, telegram_id=tg_id
            )
            logger.info(f"Payment processed successfully for user {user_id}")
        except KeyError as e:
            logger.error(f"Missing metadata field: {e}")
            raise HTTPException(
                status_code=400, detail=f"Missing required metadata: {e}"
            )
        except Exception as e:
            logger.error(f"Error processing payment: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Error processing payment")

    return {"status": "ok"}
