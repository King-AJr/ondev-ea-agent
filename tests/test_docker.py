"""Tests for Module 12 — Docker & CI/CD.

Structural checks that don't require Docker to be running.
They verify the build artefacts are present and correctly shaped.
"""

from pathlib import Path

ROOT = Path(__file__).parent.parent


# ---------------------------------------------------------------------------
# Dockerfile
# ---------------------------------------------------------------------------


def test_dockerfile_exists() -> None:
    assert (ROOT / "Dockerfile").exists()


def test_dockerfile_has_two_stages() -> None:
    """Multi-stage build must have at least a builder and a runtime stage."""
    content = (ROOT / "Dockerfile").read_text()
    assert content.count("FROM") >= 2, "Expected at least 2 FROM statements (multi-stage)"


def test_dockerfile_exposes_port_8080() -> None:
    content = (ROOT / "Dockerfile").read_text()
    assert "EXPOSE 8080" in content


def test_dockerfile_has_healthcheck() -> None:
    content = (ROOT / "Dockerfile").read_text()
    assert "HEALTHCHECK" in content


def test_dockerfile_runs_uvicorn() -> None:
    content = (ROOT / "Dockerfile").read_text()
    assert "uvicorn" in content


# ---------------------------------------------------------------------------
# .dockerignore
# ---------------------------------------------------------------------------


def test_dockerignore_exists() -> None:
    assert (ROOT / ".dockerignore").exists()


def test_dockerignore_excludes_env_file() -> None:
    content = (ROOT / ".dockerignore").read_text()
    assert ".env" in content, ".env must be excluded so secrets are never baked into the image"


def test_dockerignore_excludes_venv() -> None:
    content = (ROOT / ".dockerignore").read_text()
    assert ".venv" in content


def test_dockerignore_excludes_data_dir() -> None:
    """SQLite databases are mounted as a volume — must not be baked in."""
    content = (ROOT / ".dockerignore").read_text()
    assert "data/" in content


# ---------------------------------------------------------------------------
# docker-compose.yml
# ---------------------------------------------------------------------------


def test_docker_compose_exists() -> None:
    assert (ROOT / "docker-compose.yml").exists()


def test_docker_compose_has_all_three_services() -> None:
    content = (ROOT / "docker-compose.yml").read_text()
    assert "app:" in content
    assert "prometheus:" in content
    assert "grafana:" in content


def test_docker_compose_app_uses_env_file() -> None:
    content = (ROOT / "docker-compose.yml").read_text()
    assert "env_file" in content, "API keys must be injected via env_file, not hard-coded"


def test_docker_compose_app_mounts_data_volume() -> None:
    content = (ROOT / "docker-compose.yml").read_text()
    assert "/app/data" in content


def test_docker_compose_prometheus_scrapes_app_container() -> None:
    content = (ROOT / "monitoring/prometheus.yml").read_text()
    assert "app:" in content, "Prometheus must scrape the 'app' service, not host.docker.internal"


# ---------------------------------------------------------------------------
# GitHub Actions
# ---------------------------------------------------------------------------


def test_ci_workflow_exists() -> None:
    assert (ROOT / ".github/workflows/ci.yml").exists()


def test_ci_workflow_has_lint_and_test_jobs() -> None:
    content = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "lint:" in content or "lint:" in content.replace(" ", "")
    assert "test:" in content or "test:" in content.replace(" ", "")


def test_ci_workflow_triggers_on_pull_request() -> None:
    content = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "pull_request" in content


def test_docker_workflow_exists() -> None:
    assert (ROOT / ".github/workflows/docker.yml").exists()


def test_docker_workflow_pushes_to_ghcr() -> None:
    content = (ROOT / ".github/workflows/docker.yml").read_text()
    assert "ghcr.io" in content


def test_docker_workflow_only_runs_on_main() -> None:
    content = (ROOT / ".github/workflows/docker.yml").read_text()
    assert "branches: [main]" in content


def test_docker_workflow_uses_github_token_not_custom_secret() -> None:
    """GITHUB_TOKEN is auto-injected — no extra secret should be required."""
    content = (ROOT / ".github/workflows/docker.yml").read_text()
    assert "GITHUB_TOKEN" in content
