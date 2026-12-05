from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/hireloop"
    supabase_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_secret: str = ""
    cors_origins: str = "http://localhost:5173"

    # AI (see services/llm.py). ollama = free local model for testing.
    llm_provider: str = "ollama"  # ollama | openai_compat
    llm_model: str = "qwen3.5:4b"
    llm_base_url: str = "http://localhost:11434"  # openai_compat: e.g. https://api.openai.com/v1
    llm_api_key: str = ""
    llm_timeout_seconds: float = 300
    llm_max_output_tokens: int = 8192  # includes "thinking" tokens on reasoning models
    llm_reasoning_effort: str = "low"  # openai_compat reasoning models (gpt-oss); "" = don't send

    # Run the background worker as a thread inside the API (one service = cheapest hosting).
    run_worker_in_api: bool = True

    # Job feed (build step 4b): company boards always; Adzuna only when both keys are set
    job_fetch_enabled: bool = True
    job_fetch_interval_hours: float = 6
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    # The free Adzuna plan has a small call allowance: one run a day, 2 searches x 2 pages = 4 calls,
    # and a hard monthly cap counted in background_jobs.
    adzuna_pages: int = 2  # per search, 50 jobs per page
    adzuna_interval_hours: float = 24
    adzuna_max_calls_per_month: int = 100

    # File storage. Without a service role key, files go to a local folder (dev only).
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "resumes"
    local_storage_dir: str = ".storage"
    # Local-storage download links are signed with this; any long random string (dev default is fine locally).
    file_link_secret: str = "dev-only-file-link-secret-change-me"

    # Tailoring (build step 6): free plan limit, enforced on the server only (core rule 6).
    free_tailors_per_month: int = 3
    generated_files_hours: float = 1  # generated PDF/.tex are deleted after this; rebuilt on the next view
    # Folder with pdflatex, if it isn't on the PATH of the process (e.g. MiKTeX installed after the terminal opened).
    latex_bin_dir: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
