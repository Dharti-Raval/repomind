# Deploying the preview

[Start a Render Blueprint](https://render.com/deploy?repo=https://github.com/Dharti-Raval/repomind) from the public source or select New → Blueprint in the Render dashboard. Connect only the intended GitHub repository and choose main. Review render.yaml, the current plan and limits before applying. Cancel if a payment or upgrade is required.

One Python web service serves API and frontend under HTTPS. It builds the Potion encoder, binds the assigned port, logs import outcomes and probes /health. Qdrant runs inside the process. No relational server, persistent disk or separate vector host is required. CI checks gate automatic deployment. See [Blueprint options](https://render.com/docs/blueprint-spec) and [free service constraints](https://render.com/docs/free). Free services can sleep after 15 minutes of inactivity and are subject to quotas. Cold starts and restarts lose the session. This is a preview configuration.

Use the service environment for optional providers as described in DEVELOPMENT.md. Default hosted behavior is semantic evidence search. The local multi-GB CPU inference setup is excluded from the small instance. Enabling a paid provider without access controls risks unexpected charges. Protect the service and cap usage first.

## Verification and recovery
1. Check CI on the deployed commit and inspect build and service logs for readiness. Check GET /health for status ok.
2. Set BASE_URL to the actual HTTPS origin. Run python tests/browser.py from a development environment with Chrome. If chat is configured, set REQUIRE_CHAT=1.
3. Inspect resulting citation links and compare their commit and lines. Confirm the guide downloads. Test invalid URLs.
4. If deployment fails, keep the previous successful version active or use the platform rollback function. Review quotas, Python wheel availability, model download connectivity and memory. Repeat the smoke test after recovery.

No public runtime is verified. See PROGRESS.md for access status.
