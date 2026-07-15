"""
Endpoints pour recevoir les webhooks entrants de Chariow.

- Vérification de signature HMAC-SHA256
- Traitement des événements: product.*, customer.*, order.*
- Réponse formatée selon le standard Chariow
"""
import json
from fastapi import APIRouter, Request, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.base import get_db
from app.core.logging import logger

router = APIRouter()


def _get_chariow_service(request: Request):
    """Récupère le service Chariow depuis l'état de l'application."""
    service = getattr(request.app.state, "chariow_api", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service Chariow API non initialisé"
        )
    return service


@router.post("/chariow")
async def receive_chariow_webhook(
    request: Request,
    db: Session = Depends(get_db),
    chariow_service=Depends(_get_chariow_service),
):
    """
    Reçoit un webhook entrant de Chariow.

    Headers attendus:
    - X-Chariow-Event: type d'événement (ex: product.created)
    - X-Chariow-Signature: signature HMAC-SHA256

    Body: payload JSON de l'événement
    """
    # Récupère les headers
    event_type = request.headers.get("X-Chariow-Event")
    signature = request.headers.get("X-Chariow-Signature", "")

    if not event_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Header X-Chariow-Event manquant"
        )

    # Lit le body brut pour la vérification de signature
    body = await request.body()

    # Vérifie la signature
    if not chariow_service.verify_webhook_signature(body, signature):
        logger.warning(f"🚫 Signature webhook invalide pour {event_type}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature webhook invalide"
        )

    # Parse le payload
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload JSON invalide"
        )

    logger.info(f"📩 Webhook Chariow reçu: {event_type} (id={payload.get('id')})")

    # Traite l'événement
    try:
        result = await chariow_service.handle_webhook(event_type, payload, db)

        if result.get("processed"):
            return {
                "message": "success",
                "data": result,
                "errors": []
            }
        else:
            return {
                "message": "ignored",
                "data": result,
                "errors": [result.get("reason", "unknown")]
            }

    except Exception as e:
        logger.error(f"❌ Erreur traitement webhook {event_type}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur traitement webhook: {str(e)}"
        )


@router.get("/chariow/health")
async def webhook_health(chariow_service=Depends(_get_chariow_service)):
    """Vérifie que le service webhook est opérationnel."""
    return {
        "message": "success",
        "data": {
            "status": "operational",
            "stats": chariow_service.get_stats(),
            "rate_limit": chariow_service.rate_limit,
        },
        "errors": []
    }
