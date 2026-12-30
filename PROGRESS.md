# Release work
The seven modules are integrated. Live public imports, CPU chat with semantic search, source navigation, guides and package lookups have run locally. See TESTING.md for coverage. The authenticated GitHub account was checked before publication.

Published main to https://github.com/Dharti-Raval/repomind and verified the initial push and GitHub Actions checks. A live self-import exposed overbroad redaction. After correction, the URL validation query returned mind/github.py line 14 first. All 26 local cases pass.

[Public preview](https://repomind-rvok.onrender.com) deployed on the free Render web plan from main. Verified HTTPS health and a full Chrome smoke test against the hosted client. The preview uses an in-process vector index and evidence mode. Generative chat and registry checks were verified locally. Hosted chat remains unconfigured. See DEVELOPMENT.md for provider setup.
