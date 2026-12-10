# Dependency credits

All packages below were used during implementation or verification. Runtime needs no external AI API, model, SDK, database, or paid service. Python 3.14.4 and its standard library provide JSON, dates, concurrency, HTTP utility code, and testing helpers.

| Package | Version | Use | Upstream |
|---|---|---|---|
| fastapi | 0.166.0 | Runtime | https://github.com/fastapi/fastapi |
| uvicorn | 0.56.0 | Runtime | https://uvicorn.dev/ |
| starlette | 1.10.0 | Runtime | https://github.com/Kludex/starlette |
| pydantic | 2.14.4 | Runtime | https://github.com/pydantic/pydantic |
| pydantic-core | 2.50.5 | Runtime | https://github.com/pydantic |
| annotated-doc | 0.0.7 | Runtime | https://github.com/fastapi/annotated-doc |
| annotated-types | 0.8.0 | Runtime | https://github.com/annotated-types/annotated-types |
| anyio | 4.16.0 | Runtime | https://github.com/agronholm/anyio |
| click | 8.5.1 | Runtime | https://github.com/pallets/click/ |
| h11 | 0.16.0 | Runtime | https://github.com/python-hyper/h11 |
| idna | 3.21 | Runtime | https://github.com/kjd/idna |
| opentelemetry-api | 1.46.1 | Runtime | https://github.com/open-telemetry/opentelemetry-python/tree/main/opentelemetry-api |
| typing-extensions | 4.16.0 | Runtime | https://pypi.org/project/typing-extensions/ |
| typing-inspection | 0.4.5 | Runtime | https://github.com/pydantic/typing-inspection |
| pytest | 9.2.0 | Testing / formatting | https://docs.pytest.org/en/latest/ |
| httpx | 0.29.0 | Testing / formatting | https://github.com/encode/httpx |
| httpcore | 1.0.9 | Testing / formatting | https://www.encode.io/httpcore/ |
| certifi | 2026.11.20 | Testing / formatting | https://github.com/certifi/python-certifi |
| iniconfig | 2.3.1 | Testing / formatting | https://github.com/pytest-dev/iniconfig |
| packaging | 26.4 | Testing / formatting | https://github.com/pypa/packaging |
| pluggy | 1.7.0 | Testing / formatting | https://github.com/pytest-dev/pluggy |
| pygments | 2.21.0 | Testing / formatting | https://pygments.org |
| black | 25.12.0 | Testing / formatting | https://pypi.org/project/black/ |
| mypy-extensions | 1.2.0 | Testing / formatting | https://github.com/python/mypy_extensions |
| pathspec | 1.1.1 | Testing / formatting | https://github.com/cpburnz/python-pathspec |
| platformdirs | 4.14.10 | Testing / formatting | https://github.com/tox-dev/platformdirs |
| pytokens | 0.4.1 | Testing / formatting | https://github.com/tusharsadhwani/pytokens |

The container uses the Docker Official Python image (Debian slim base); image tag and digest are pinned in Dockerfile. The image itself has not been executed in the current environment. Git/GitHub preserve and host the genuine project history. Poppler extracted/rendered the supplied PDFs for review; it is not a service dependency.

AI assistance: the baseline README disclosed **ChatGPT**. **OpenAI Codex / ChatGPT Work** assisted with implementation, tests, specification review and documentation. The team used **Claude** for an independent read-only technical audit after Phase 1. Claude did not implement these fixes; Codex reproduced the reported findings, checked them against the original specifications and implemented the justified changes. No runtime AI provider was called. The registered team must add any other tools it used outside this session.

The organizers’ two PDFs and Night 0 were used only as local specification/replay sources. They are not bundled or committed. No external project implementation, hidden tests, external training dataset, or pretrained model was imported.
