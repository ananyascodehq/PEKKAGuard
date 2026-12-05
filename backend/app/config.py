from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    db_path: str = "pekka_guard.db"
    jwt_secret: str = "change-me-demo-secret-at-least-32-bytes-long"
    jwt_expire_minutes: int = 480
    operator_token: str = ""  # the human's key for approvals, settings, agent and dev routes
    dev_routes_enabled: bool = False
    audit_key: str = ""  # seals the audit chain; empty = kept in <db_path>.key

    # real delivery (tools/delivery.py): everything stays in sandbox/outbox unless switched on
    real_delivery: bool = False
    real_recipients: str = ""      # the only addresses email can really reach
    smtp_user: str = ""
    smtp_app_password: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 465
    slack_webhook_url: str = ""

    max_body_bytes: int = 256_000
    query_timeout_seconds: float = 2.0
    llm_total_timeout_seconds: float = 20.0  # all parts of one document

    guard_enabled: bool = True
    internal_domains: str = "ourcompany.com"
    trusted_paths: str = "docs/*"  # internal docs; everything else read is untrusted
    approval_timeout_seconds: int = 60
    agent_step_delay_seconds: float = 0.6  # demo agent pause between tool calls, so the dashboard can follow

    llm_enabled: bool = True
    ollama_url: str = "http://127.0.0.1:11434"  # not "localhost": avoids a slow IPv6 retry on Windows
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 2.0

    eval_results_path: str = "eval/results.json"  # written by scripts/run_eval.py

    sandbox_dir: Path = BASE_DIR / "sandbox"
    policies_dir: Path = BASE_DIR / "policies"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def eval_file(self) -> Path:
        p = Path(self.eval_results_path)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def db_file(self) -> Path:
        p = Path(self.db_path)
        return p if p.is_absolute() else BASE_DIR / p


settings = Settings()
