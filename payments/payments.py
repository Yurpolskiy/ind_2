import os
import logging
import dotenv
import stripe
from dotenv import load_dotenv

load_dotenv()

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
logger = logging.getLogger(__name__)


def create_checkout_session(
    line_items: list[dict],
    success_url: str,
    telegram_id: int,
    cancel_url: str,
    user_id: int,
    total_amount: int,
) -> str:

    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=line_items,
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={
                "user_id": str(user_id),
                "telegram_id": str(telegram_id),
                "total_amount": str(total_amount),
            },
        )
        logger.info(
            f"Checkout session created successfully: {session.id}, URL: {session.url}"
        )
        return session.url
    except stripe.error.StripeError as e:
        logger.error(f"Stripe error creating checkout session: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error creating checkout session: {e}", exc_info=True)
        raise
