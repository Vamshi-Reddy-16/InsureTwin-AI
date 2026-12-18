# Contributing

1. Use synthetic data only and never commit `.env`, runtime databases, uploads,
   credentials, browser binaries or caches.
2. Preserve integer-paise financial invariants and the authoritative engine
   version documented in `docs/phase2-engine.md`.
3. Run `./scripts/run-all-tests.sh` and the relevant browser checks before a PR.
4. Keep Gemini/ADK evaluation optional and clearly separate live, mocked and
   deterministic results.
5. Use focused conventional commits and describe known limitations honestly.

The project currently targets the existing Python 3.12 Conda environment and
Node/npm toolchain documented in `README.md`.
