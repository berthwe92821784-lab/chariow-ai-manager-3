"""
Chariow API Service - Intégration avec la plateforme e-commerce Chariow.

- Client HTTP authentifié vers l'API Chariow (pagination cursor, rate limiting)
- Vérification de signature des webhooks entrants (HMAC-SHA256)
- Synchronisation des produits, commandes et clients vers la base locale
- Gestion intelligente du rate limit (lecture headers X-RateLimit-*)
- Retry avec backoff exponentiel sur 429 Too Many Requests
- Création/mise à jour de produits (publication depuis un agent IA)
"""
import hashlib
import hmac
import asyncio
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.exceptions import ChariowException
from ..core.logging import logger
from ..models.product import Product
from ..models.order import Order, OrderItem
from ..models.customer import Customer


class ChariowAPIException(ChariowException):
    """Exception liée à l'API Chariow."""
    pass


class ChariowRateLimitException(ChariowAPIException):
    """Exception spécifique au rate limit (429)."""
    pass


class ChariowAPIService:
    """Service d'intégration avec l'API Chariow (produits, commandes, clients, webhooks)."""

    def __init__(self):
        # Mode sandbox: utilise l'URL de test si activé
        if getattr(settings, "CHARIOW_SANDBOX_MODE", False):
            self.base_url = getattr(settings, "CHARIOW_API_BASE_TEST", settings.CHARIOW_API_BASE)
            logger.info(f"🧪 ChariowAPIService en mode SANDBOX: {self.base_url}")
        else:
            self.base_url = settings.CHARIOW_API_BASE
            logger.info(f"💳 ChariowAPIService en mode PRODUCTION: {self.base_url}")
        self.api_key = settings.CHARIOW_API_KEY
        self.webhook_secret = settings.CHARIOW_WEBHOOK_SECRET
        self._client = None
        self.stats = {
            "requests": 0,
            "errors": 0,
            "rate_limit_hits": 0,
            "retries_429": 0,
            "last_sync": None,
        }
        self.rate_limit = {
            "limit": 100,
            "remaining": 100,
            "reset": 0,
        }

    async def _get_client(self):
        if self._client is None:
            import httpx
            if not self.api_key:
                logger.warning("⚠️ CHARIOW_API_KEY non configurée")
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else "",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self):
        """Ferme le client HTTP sous-jacent."""
        if self._client:
            await self._client.aclose()

    # ---------- Rate Limit Management ----------

    def _update_rate_limit(self, headers: Dict):
        """Met à jour les informations de rate limit depuis les headers de réponse."""
        try:
            self.rate_limit["limit"] = int(headers.get("X-RateLimit-Limit", 100))
            self.rate_limit["remaining"] = int(headers.get("X-RateLimit-Remaining", 100))
            self.rate_limit["reset"] = int(headers.get("X-RateLimit-Reset", 0))
        except (ValueError, TypeError):
            pass

    def _should_wait_for_rate_limit(self) -> float:
        """Retourne le temps d'attente nécessaire avant la prochaine requête, ou 0 si OK."""
        if self.rate_limit["remaining"] > 5:
            return 0.0
        now = datetime.utcnow().timestamp()
        reset_time = self.rate_limit["reset"]
        if reset_time > now:
            wait = reset_time - now + 1
            logger.warning(f"⏳ Rate limit proche ({self.rate_limit['remaining']} restants), attente {wait:.1f}s")
            return wait
        return 0.0

    # ---------- Requêtes génériques avec retry 429 ----------

    async def _request(
        self,
        method: str,
        path: str,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        **kwargs
    ) -> Dict:
        """Effectue une requête API avec gestion du rate limit et retry sur 429."""
        client = await self._get_client()
        self.stats["requests"] += 1

        last_exception = None
        for attempt in range(max_retries + 1):
            wait_time = self._should_wait_for_rate_limit()
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            try:
                resp = await client.request(method, path, **kwargs)
                self._update_rate_limit(dict(resp.headers))

                if resp.status_code == 429:
                    self.stats["rate_limit_hits"] += 1
                    retry_after = int(resp.headers.get("Retry-After", retry_delay * (2 ** attempt)))
                    logger.warning(f"🚦 429 Too Many Requests (tentative {attempt + 1}/{max_retries + 1}), retry après {retry_after}s")
                    if attempt < max_retries:
                        await asyncio.sleep(retry_after)
                        self.stats["retries_429"] += 1
                        continue
                    raise ChariowRateLimitException(
                        f"Rate limit dépassé après {max_retries + 1} tentatives. Réessayez après {self.rate_limit['reset']}",
                        code="CHARIOW_RATE_LIMIT"
                    )

                resp.raise_for_status()
                return resp.json() if resp.content else {}

            except ChariowRateLimitException:
                raise
            except Exception as e:
                last_exception = e
                self.stats["errors"] += 1
                if attempt < max_retries:
                    wait = retry_delay * (2 ** attempt)
                    logger.warning(f"⚠️ Erreur API Chariow [{method} {path}] (tentative {attempt + 1}), retry dans {wait:.1f}s: {e}")
                    await asyncio.sleep(wait)
                else:
                    break

        logger.error(f"❌ Erreur API Chariow [{method} {path}] après {max_retries + 1} tentatives: {last_exception}")
        raise ChariowAPIException(f"Échec requête Chariow: {last_exception}", code="CHARIOW_API_ERROR")

    # ---------- Pagination par CURSOR ----------

    async def fetch_products(self, cursor: Optional[str] = None, per_page: int = 50) -> Dict:
        """Récupère une page de produits depuis Chariow (pagination cursor)."""
        params = {"per_page": per_page}
        if cursor:
            params["cursor"] = cursor
        return await self._request("GET", "/products", params=params)

    async def fetch_customers(self, cursor: Optional[str] = None, per_page: int = 50) -> Dict:
        """Récupère une page de clients depuis Chariow (pagination cursor)."""
        params = {"per_page": per_page}
        if cursor:
            params["cursor"] = cursor
        return await self._request("GET", "/customers", params=params)

    async def fetch_orders(self, cursor: Optional[str] = None, per_page: int = 50) -> Dict:
        """Récupère une page de commandes depuis Chariow (pagination cursor)."""
        params = {"per_page": per_page}
        if cursor:
            params["cursor"] = cursor
        return await self._request("GET", "/orders", params=params)

    # ---------- Création / mise à jour (publication depuis un agent IA) ----------

    async def create_product(self, payload: Dict) -> Dict:
        """Crée un nouveau produit sur Chariow à partir d'un payload préparé (ex: par ProductCreatorAgent)."""
        return await self._request("POST", "/products", json=payload)

    async def update_product(self, chariow_id: str, payload: Dict) -> Dict:
        """Met à jour un produit existant sur Chariow."""
        return await self._request("PATCH", f"/products/{chariow_id}", json=payload)

    # ---------- Upsert helpers ----------

    def _upsert_product(self, db: Session, item: Dict) -> Product:
        chariow_id = str(item.get("id"))
        product = db.query(Product).filter(Product.chariow_id == chariow_id).first()
        if not product:
            product = Product(chariow_id=chariow_id)
            db.add(product)

        product.name = item.get("name") or product.name or "Produit sans nom"
        product.base_price = item.get("price", item.get("base_price", product.base_price or 0.0))
        product.description = item.get("description", product.description)
        product.status = item.get("status", product.status or "active")
        product.sku = item.get("sku", product.sku)
        return product

    def _upsert_customer(self, db: Session, item: Dict) -> Customer:
        chariow_id = str(item.get("id"))
        customer = db.query(Customer).filter(Customer.chariow_id == chariow_id).first()
        if not customer:
            customer = Customer(chariow_id=chariow_id)
            db.add(customer)

        full_name = item.get("name", "")
        first_name, _, last_name = full_name.partition(" ")
        customer.email = item.get("email", customer.email)
        customer.first_name = item.get("first_name", first_name or customer.first_name)
        customer.last_name = item.get("last_name", last_name or customer.last_name)
        customer.phone = item.get("phone", customer.phone)
        return customer

    def _upsert_order(self, db: Session, item: Dict) -> Optional[Order]:
        chariow_customer_id = str(
            item.get("customer_id") or item.get("customer", {}).get("id", "")
        )
        customer = db.query(Customer).filter(Customer.chariow_id == chariow_customer_id).first()
        if not customer:
            logger.warning(
                f"⚠️ Commande Chariow {item.get('id')} ignorée: client {chariow_customer_id} introuvable "
                f"(synchronisez les clients avant les commandes)"
            )
            return None

        chariow_id = str(item.get("id"))
        order = db.query(Order).filter(Order.chariow_id == chariow_id).first()
        if not order:
            order = Order(chariow_id=chariow_id, customer_id=customer.id)
            db.add(order)

        total = item.get("total", item.get("total_amount", order.total_amount or 0.0))
        order.order_number = item.get("order_number", order.order_number or chariow_id)
        order.customer_id = customer.id
        order.subtotal = item.get("subtotal", total)
        order.total_amount = total
        order.status = item.get("status", order.status or "pending")
        order.payment_status = item.get("payment_status", order.payment_status or "pending")
        order.fulfillment_status = item.get("fulfillment_status", order.fulfillment_status or "unfulfilled")

        if "billing_address" in item:
            order.billing_address = item["billing_address"]
        if "shipping_address" in item:
            order.shipping_address = item["shipping_address"]

        # Gestion des lignes de commande (OrderItem)
        items_data = item.get("items", item.get("order_items", []))
        if items_data:
            db.query(OrderItem).filter(OrderItem.order_id == order.id).delete()
            for line in items_data:
                order_item = OrderItem(
                    order_id=order.id,
                    product_name=line.get("product_name", line.get("name", "Produit inconnu")),
                    sku=line.get("sku", ""),
                    quantity=line.get("quantity", 1),
                    unit_price=line.get("unit_price", line.get("price", 0.0)),
                    total_price=line.get("total_price", line.get("total", 0.0)),
                    tax_rate=line.get("tax_rate", 0.0),
                    meta_data=line.get("meta_data", {}),
                )
                product_sku = line.get("sku")
                if product_sku:
                    product = db.query(Product).filter(Product.sku == product_sku).first()
                    if product:
                        order_item.product_id = product.id
                db.add(order_item)

        return order

    # ---------- Synchronisation avec pagination cursor ----------

    async def sync_products(self, db: Session, per_page: int = 50) -> int:
        """Synchronise tous les produits Chariow vers la base locale (pagination cursor)."""
        synced = 0
        cursor = None
        while True:
            response = await self.fetch_products(cursor=cursor, per_page=per_page)
            items = response.get("data", [])
            if not items:
                break
            for item in items:
                self._upsert_product(db, item)
                synced += 1
            pagination = response.get("pagination", {})
            cursor = pagination.get("next_cursor")
            if not cursor or not pagination.get("has_more", False):
                break

        db.commit()
        self.stats["last_sync"] = datetime.utcnow().isoformat()
        logger.info(f"🔄 {synced} produits synchronisés depuis Chariow")
        return synced

    async def sync_customers(self, db: Session, per_page: int = 50) -> int:
        """Synchronise tous les clients Chariow vers la base locale (pagination cursor)."""
        synced = 0
        cursor = None
        while True:
            response = await self.fetch_customers(cursor=cursor, per_page=per_page)
            items = response.get("data", [])
            if not items:
                break
            for item in items:
                self._upsert_customer(db, item)
                synced += 1
            pagination = response.get("pagination", {})
            cursor = pagination.get("next_cursor")
            if not cursor or not pagination.get("has_more", False):
                break

        db.commit()
        logger.info(f"🔄 {synced} clients synchronisés depuis Chariow")
        return synced

    async def sync_orders(self, db: Session, per_page: int = 50) -> int:
        """Synchronise toutes les commandes Chariow vers la base locale (pagination cursor)."""
        synced = 0
        cursor = None
        while True:
            response = await self.fetch_orders(cursor=cursor, per_page=per_page)
            items = response.get("data", [])
            if not items:
                break
            for item in items:
                if self._upsert_order(db, item) is not None:
                    synced += 1
            pagination = response.get("pagination", {})
            cursor = pagination.get("next_cursor")
            if not cursor or not pagination.get("has_more", False):
                break

        db.commit()
        logger.info(f"🔄 {synced} commandes synchronisées depuis Chariow")
        return synced

    async def sync_all(self, db: Session) -> Dict[str, int]:
        """Synchronise clients, produits puis commandes (ordre requis par les clés étrangères)."""
        customers = await self.sync_customers(db)
        products = await self.sync_products(db)
        orders = await self.sync_orders(db)
        return {"customers": customers, "products": products, "orders": orders}

    # ---------- Webhooks ----------

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        """Vérifie la signature HMAC-SHA256 d'un webhook entrant."""
        if not self.webhook_secret:
            logger.warning("⚠️ CHARIOW_WEBHOOK_SECRET non configuré, vérification de signature ignorée")
            return True

        expected = hmac.new(
            self.webhook_secret.encode("utf-8"),
            payload,
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    async def handle_webhook(self, event_type: str, payload: Dict, db: Session) -> Dict:
        """Traite un événement webhook Chariow entrant."""
        logger.info(f"📩 Webhook Chariow reçu: {event_type}")

        handlers = {
            "product.created": lambda db, p: self._upsert_product(db, p),
            "product.updated": lambda db, p: self._upsert_product(db, p),
            "customer.created": lambda db, p: self._upsert_customer(db, p),
            "customer.updated": lambda db, p: self._upsert_customer(db, p),
            "order.created": lambda db, p: self._upsert_order(db, p),
            "order.updated": lambda db, p: self._upsert_order(db, p),
            "order.paid": lambda db, p: self._upsert_order(db, p),
            "order.cancelled": lambda db, p: self._upsert_order(db, p),
        }

        handler = handlers.get(event_type)
        if not handler:
            logger.warning(f"⚠️ Type d'événement webhook non géré: {event_type}")
            return {"processed": False, "event": event_type, "reason": "unknown_event_type"}

        result = handler(db, payload)
        if result is None and "order" in event_type:
            db.rollback()
            return {
                "processed": False,
                "event": event_type,
                "reason": "customer_not_found",
                "message": "Le client associé à la commande n'existe pas en base locale"
            }

        db.commit()
        return {"processed": True, "event": event_type, "entity_id": payload.get("id")}

    def get_stats(self) -> Dict:
        """Retourne les statistiques d'utilisation du service."""
        return {**self.stats, "rate_limit": self.rate_limit}
