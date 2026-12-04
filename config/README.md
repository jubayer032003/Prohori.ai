# Configuration

Runtime policy is exposed as typed `PROHORI_*` settings in `backend/src/prohori/config/settings.py`; safe examples live in `.env.example`. Phase 3 will add per-service policy documents here when SLO evaluation is implemented. Until then, changing SLO environment values recomputes the active API configuration without editing domain code.
