from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # "auto": use Claude when ANTHROPIC_API_KEY is set, otherwise the demo adapter
    # "claude": require Claude (returns 503 if no key)
    # "demo": never call a model
    classifier_backend: str = "auto"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-6"
    max_image_bytes: int = 5 * 1024 * 1024

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
