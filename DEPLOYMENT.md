# Deploying the preview

The [live preview](https://repomind-rvok.onrender.com) runs as a free Render Python web service linked directly to main. The service is configured for deploys on commit. GitHub Actions runs separately. Use [health](https://repomind-rvok.onrender.com/health) for readiness.

For an independent deployment, [start a Render Blueprint](https://render.com/deploy?repo=https://github.com/Dharti-Raval/repomind) from the public source or select New → Blueprint in the Render dashboard. Connect only the intended GitHub repository and choose main. Review render.yaml, the current plan and limits before applying. Cancel if a payment or upgrade is required.

One Python web service serves API and frontend under HTTPS. It builds the Potion encoder, binds the assigned port, logs import outcomes and probes /health. Qdrant runs inside the process. Large jobs need Python SQLite with FTS5 enabled and writable temporary space. Run tests/live_scale.py after deploy. No relational server, persistent disk or separate vector host is required. The alternative Blueprint configuration gates deployment on CI checks. See [Blueprint options](https://render.com/docs/blueprint-spec) and [free service constraints](https://render.com/docs/free). Free services can sleep after 15 minutes of inactivity and are subject to quotas. Cold starts and restarts lose the session. This is a preview configuration.

Use the service environment for optional providers as described in DEVELOPMENT.md. The public client uses anonymous hosted generation alongside semantic search. The local multi-GB CPU inference setup is excluded from the small instance. Enabling a paid provider without access controls risks unexpected charges. Protect the service and cap usage first.

## Verification and recovery
1. Check CI on the deployed commit and inspect build and service logs for readiness. Check GET /health for status ok.
2. Set BASE_URL to the actual HTTPS origin. Run python tests/browser.py from a development environment with Chrome. If chat is configured, set REQUIRE_CHAT=1.
3. Inspect resulting citation links and compare their commit and lines. Confirm the guide downloads. Test invalid URLs.
4. If deployment fails, keep the previous successful version active or use the platform rollback function. Review quotas, Python wheel availability, model download connectivity and memory. Repeat the smoke test after recovery.

Keep server chat and registry requests off for the free preview. No provider secrets are needed. Ensure browser connections to https://text.pollinations.ai/openai and https://api.apisfreellm.com/v1/chat/completions are permitted. For release verification set HOSTED_AI=1 and run the browser test against the public origin.
