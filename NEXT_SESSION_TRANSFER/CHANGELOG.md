# CHANGELOG

## [3.1.0-ULTIMATE] - 2026-07-15 - FUSION: Correctifs Chariow API (branche v3.1.0)

Un fork séparé (`chariow_ai_manager_v3_1_0.zip`) avait divergé après la session 3 pour durcir
uniquement l'intégration Chariow, sans les 6 agents ni les tests des sessions 4-5. Après analyse
de compatibilité, les améliorations suivantes ont été fusionnées manuellement dans le projet
principal (en conservant tous les agents, l'orchestrateur et les tests existants):

### Fusionné depuis la branche v3.1.0
- ✅ `ChariowAPIService`: pagination par `cursor`/`per_page` (conforme à l'API Chariow réelle,
  remplace `page`/`limit`)
- ✅ Gestion du rate limit: lecture des headers `X-RateLimit-*`, attente proactive avant la
  requête suivante
- ✅ Retry automatique avec backoff exponentiel sur 429, respect du header `Retry-After`,
  nouvelle exception `ChariowRateLimitException`
- ✅ Gestion complète des lignes de commande (`OrderItem`) dans `_upsert_order` et les webhooks
- ✅ Nouvel endpoint `api/v1/webhooks.py` (`POST /api/v1/webhooks/chariow`): vérification HMAC-
  SHA256, headers `X-Chariow-Event`/`X-Chariow-Signature`, réponse `{message, data, errors}`
- ✅ Config: `CHARIOW_SANDBOX_MODE`, `CHARIOW_API_BASE_TEST`, `DEFAULT_CURRENCY`
- ✅ Convention `stock_quantity = -1` (stock infini) pour les produits digitaux, appliquée au
  modèle `Product`/`ProductVariant`

### Corrigé pendant la fusion (bug non présent dans la branche source)
- 🐛 `ProductCreatorAgent._publish_to_chariow` **ne faisait jamais de vrai appel API** — même
  avec un `ChariowAPIService` injecté, il renvoyait systématiquement un résultat simulé codé en
  dur. Corrigé: appelle désormais réellement `ChariowAPIService.create_product()`, gère
  `ChariowAPIException` proprement, et ne reste simulé que si aucun service n'est injecté.
- ✅ `create_product`/`update_product` réintégrés dans `ChariowAPIService` (absents de la
  branche v3.1.0, nécessaires pour que la publication fonctionne réellement)
- ✅ `stock_quantity: 999999` → `-1` dans `_prepare_chariow_payload` (incohérence avec la
  nouvelle convention du modèle)
- ✅ 5 nouveaux tests dans `test_product_creator.py` couvrant la publication réelle (succès,
  échec API géré, absence de service = simulation, `stock_quantity` infini, mission complète
  avec `publish=True`)

### Non fusionné (regressions de la branche source, volontairement écartées)
- ❌ La branche v3.1.0 n'enregistrait pas l'orchestrateur/agents au démarrage — conservé tel
  quel dans le projet principal (fonctionnel)
- ❌ La branche v3.1.0 ne contenait que `ProductCreatorAgent` — les 6 agents des sessions 4-5
  (MarketResearch, Design, SEO, Marketing, SocialMedia, VideoCreator) et leurs tests sont
  conservés intégralement

## [3.0.0-ULTIMATE] - 2026-07-14 - SESSION 5 TERMINÉE

### 4 nouveaux agents spécialisés (Étape 5)
- ✅ `SEOAgent` (`backend/app/agents/seo_agent.py`): recherche de mots-clés (principaux,
  secondaires, longue traîne), génération de meta tags (title/description/OG, limites de
  caractères respectées), recommandation de structure de contenu (H1/H2, maillage interne)
- ✅ `MarketingAgent` (`backend/app/agents/marketing_agent.py`): copywriting (headline, body,
  CTA, éléments d'urgence), construction de funnel de conversion 4 étapes, génération de
  séquence email (4 emails avec sujet/preview/corps/CTA)
- ✅ `SocialMediaManagerAgent` (`backend/app/agents/social_media_manager.py`): calendrier
  éditorial (fréquence configurable), génération de publications, hashtags groupés
  (larges/niche/marque), horaires de publication recommandés par plateforme
- ✅ `VideoCreatorAgent` (`backend/app/agents/video_creator_agent.py`): génération de hooks
  (3 premières secondes), script scène par scène avec voix off et texte à l'écran, génération
  de sous-titres approximatifs (timing estimé à partir du nombre de mots)
- ✅ Tous suivent strictement le pattern établi par ProductCreatorAgent/MarketResearchAgent/
  DesignAgent: `BaseAgent` (`_setup`, `_generate_steps`, `_run`), `llm_service=None` optionnel
  avec repli local systématique (`"_fallback": True`), validation pondérée par score, aucune
  architecture parallèle

### Intégration
- ✅ Imports ajoutés dans `backend/app/agents/__init__.py`
- ✅ Les 4 agents sont instanciés, initialisés (mémoire) et enregistrés dans l'orchestrateur
  au démarrage (`backend/app/core/events.py`, lifespan), avec injection de `LLMService`
- ✅ `pytest`/`pytest-asyncio` ajoutés à `requirements.txt`

### Tests
- ✅ `tests/test_seo_agent.py`, `tests/test_marketing_agent.py`,
  `tests/test_social_media_manager.py`, `tests/test_video_creator_agent.py`
- ✅ Même convention que `test_product_creator.py`: `MockLLMService`, fixtures `agent`/
  `agent_no_llm`, classes `TestXAgent`, tests unitaires synchrones + tests `_run`/méthode
  pratique en `@pytest.mark.asyncio`
- ⚠️ Non exécutés à l'exécution dans cet environnement (pas d'accès réseau pour installer
  `pydantic`/`fastapi`/`pytest`) — seule la syntaxe est vérifiée (`py_compile`, 57 fichiers OK).
  À exécuter avec `pip install -r requirements.txt && pytest -v` avant la prochaine session.

## [3.0.0-ULTIMATE] - 2026-07-14 - SESSION 4 TERMINÉE

### Agents spécialisés (Étape 4)
- ✅ ProductCreatorAgent: auto-enregistré dans l'orchestrateur avec injection LLM + ChariowAPI
- ✅ MarketResearchAgent: 8 types de recherche (niche, concurrence, tendances, prix, audience, mots-clés, demande, gaps)
- ✅ DesignAgent: 12 types de designs, multi-plateformes, prompts Midjourney/DALL-E/Stable Diffusion, brand kit

### Architecture
- ✅ Orchestrateur singleton via `app.state.orchestrator`
- ✅ Injection de services dans agents au démarrage (lifespan)
- ✅ API endpoints utilisent `request.app.state.orchestrator`

### Tests
- ✅ 10 tests unitaires ProductCreatorAgent
- ✅ 9 tests d'intégration Orchestrateur

## [3.0.0-ULTIMATE] - 2026-07-14 - SESSION 3 TERMINÉE
- Services complets: HealthMonitor, LLM, ChariowAPI, Notifications, Scheduler

## [3.0.0-ULTIMATE] - 2026-07-14 - SESSION 2 TERMINÉE
- API FastAPI complète avec tous les endpoints v1

## [3.0.0-ULTIMATE] - 2026-07-13 - SESSION 1 TERMINÉE
- Core system, modèles, mémoire, BaseAgent, Orchestrateur
