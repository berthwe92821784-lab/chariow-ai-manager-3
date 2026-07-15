"""
Notification Service - Emails, notifications push et webhooks sortants.
"""
import asyncio
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from typing import Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import ChariowException
from ..core.logging import logger


class NotificationException(ChariowException):
    """Exception liée aux notifications."""
    pass


class NotificationService:
    """Service centralisé d'envoi de notifications (email, push, webhooks)."""

    def __init__(self, max_retries: int = 3, retry_backoff: float = 2.0):
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self._device_tokens: Dict[str, List[str]] = {}
        self._client = None
        self.history: List[Dict] = []
        self.stats = {
            "emails_sent": 0,
            "emails_failed": 0,
            "push_sent": 0,
            "webhooks_sent": 0,
            "webhooks_failed": 0,
        }

    async def _get_client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(timeout=15.0)
        return self._client

    async def close(self):
        """Ferme le client HTTP sous-jacent."""
        if self._client:
            await self._client.aclose()

    # ---------- Email ----------

    def _smtp_configured(self) -> bool:
        return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)

    async def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        html: bool = False,
        cc: Optional[List[str]] = None,
    ) -> bool:
        """Envoie un email via SMTP (exécuté dans un thread pour ne pas bloquer la boucle asyncio)."""
        if not self._smtp_configured():
            logger.warning("⚠️ SMTP non configuré, email non envoyé")
            self.stats["emails_failed"] += 1
            return False

        try:
            await asyncio.to_thread(self._send_smtp, to, subject, body, html, cc)
            self.stats["emails_sent"] += 1
            self._record("email", {"to": to, "subject": subject})
            return True
        except Exception as e:
            self.stats["emails_failed"] += 1
            logger.error(f"❌ Échec envoi email à {to}: {e}")
            return False

    def _send_smtp(self, to: str, subject: str, body: str, html: bool, cc: Optional[List[str]]):
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to
        if cc:
            msg["Cc"] = ", ".join(cc)

        msg.attach(MIMEText(body, "html" if html else "plain", "utf-8"))
        recipients = [to] + (cc or [])

        server_cls = smtplib.SMTP_SSL if settings.SMTP_PORT == 465 else smtplib.SMTP
        with server_cls(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            if settings.SMTP_PORT != 465:
                server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.EMAIL_FROM, recipients, msg.as_string())

    async def send_bulk_email(self, recipients: List[str], subject: str, body: str, html: bool = False) -> Dict[str, int]:
        """Envoie un email à plusieurs destinataires en parallèle (limité à 5 envois simultanés)."""
        semaphore = asyncio.Semaphore(5)

        async def _send_one(addr: str) -> bool:
            async with semaphore:
                return await self.send_email(addr, subject, body, html)

        results = await asyncio.gather(*[_send_one(r) for r in recipients])
        sent = sum(1 for r in results if r)
        return {"sent": sent, "failed": len(results) - sent}

    # ---------- Push notifications ----------

    def register_device(self, user_id: str, token: str):
        """Enregistre un token d'appareil pour un utilisateur."""
        self._device_tokens.setdefault(user_id, [])
        if token not in self._device_tokens[user_id]:
            self._device_tokens[user_id].append(token)

    def unregister_device(self, user_id: str, token: str):
        """Retire un token d'appareil enregistré."""
        if user_id in self._device_tokens and token in self._device_tokens[user_id]:
            self._device_tokens[user_id].remove(token)

    async def send_push(self, user_id: str, title: str, message: str, data: Optional[Dict] = None) -> bool:
        """
        Envoie une notification push à un utilisateur.
        Nécessite un provider push configuré (ex: FCM/APNs via un endpoint HTTP relais).
        Sans provider configuré, la notification est journalisée mais non délivrée.
        """
        tokens = self._device_tokens.get(user_id, [])
        if not tokens:
            logger.warning(f"⚠️ Aucun appareil enregistré pour l'utilisateur {user_id}")
            return False

        push_url = getattr(settings, "PUSH_PROVIDER_URL", None)
        if not push_url:
            logger.info(f"📵 Push provider non configuré — notification journalisée pour {user_id}: {title}")
            self._record("push", {"user_id": user_id, "title": title, "simulated": True})
            return False

        client = await self._get_client()
        try:
            resp = await client.post(push_url, json={"tokens": tokens, "title": title, "body": message, "data": data or {}})
            resp.raise_for_status()
            self.stats["push_sent"] += 1
            self._record("push", {"user_id": user_id, "title": title})
            return True
        except Exception as e:
            logger.error(f"❌ Échec envoi push à {user_id}: {e}")
            return False

    # ---------- Webhooks sortants ----------

    async def send_webhook(self, url: str, payload: Dict, headers: Optional[Dict] = None) -> bool:
        """Envoie un webhook sortant avec retries et backoff exponentiel."""
        client = await self._get_client()
        last_error = None

        for attempt in range(self.max_retries + 1):
            try:
                resp = await client.post(url, json=payload, headers=headers or {})
                resp.raise_for_status()
                self.stats["webhooks_sent"] += 1
                self._record("webhook", {"url": url, "attempt": attempt})
                return True
            except Exception as e:
                last_error = e
                if attempt < self.max_retries:
                    wait = self.retry_backoff ** attempt
                    logger.warning(f"⚠️ Webhook échoué (tentative {attempt + 1}), retry dans {wait:.1f}s: {e}")
                    await asyncio.sleep(wait)

        self.stats["webhooks_failed"] += 1
        logger.error(f"❌ Webhook définitivement échoué vers {url}: {last_error}")
        return False

    # ---------- Historique ----------

    def _record(self, kind: str, data: Dict):
        self.history.append({"kind": kind, "data": data, "timestamp": datetime.utcnow().isoformat()})
        if len(self.history) > 500:
            self.history = self.history[-500:]

    def get_history(self, limit: int = 100) -> List[Dict]:
        """Retourne l'historique récent des notifications envoyées."""
        return self.history[-limit:]

    def get_stats(self) -> Dict:
        """Retourne les statistiques d'utilisation du service."""
        return self.stats
