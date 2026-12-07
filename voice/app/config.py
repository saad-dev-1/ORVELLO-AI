from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Call ------------------------------------------------------------------
    call_language: str = "en"             # en | ur — the language the agent opens the call in
    record_calls: bool = True             # stereo WAV of every call, stored in Laravel (the greeting says so)
    customer_language: str = "auto"       # auto = detect each reply and answer in that language | en | ur

    # --- LLM (LangGraph brain) -------------------------------------------------
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    # --- Text to speech -------------------------------------------------------
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = ""
    elevenlabs_model: str = "eleven_flash_v2_5"
    voice_gender: str = "male"          # male | female: the Urdu script matches the voice

    # --- Speech to text --------------------------------------------------------
    # auto = local faster-whisper when it loads, otherwise Whisper on Groq
    stt_provider: str = "auto"            # auto | faster-whisper | groq
    groq_stt_model: str = "whisper-large-v3"
    whisper_model: str = "small"          # tiny | base | small | medium | large-v3
    whisper_device: str = "cpu"           # cpu | cuda
    whisper_compute_type: str = "int8"    # int8 on CPU, float16 on GPU
    whisper_language: str = ""            # force one STT language (overrides CUSTOMER_LANGUAGE)
    whisper_preload: bool = True

    # --- Orvello (Laravel) ------------------------------------------------------
    orvello_api_url: str = "http://127.0.0.1:8000/api"
    orvello_dashboard_token: str = ""
    store_name: str = "Noor Lifestyle"
    store_name_spoken_ur: str = "نور لائف اسٹائل"  # how the Urdu agent says the store's name

    # --- Security -------------------------------------------------------------
    # Shared with the Next.js server, which signs short-lived call tokens.
    call_token_secret: str = ""
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def language(self) -> str:
        return "ur" if self.call_language.strip().lower() == "ur" else "en"

    @property
    def follow_customer_language(self) -> bool:
        return self.customer_language.strip().lower() == "auto" and not self.whisper_language.strip()

    @property
    def stt_language(self) -> str | None:
        """None = let Whisper detect the language of each reply."""
        if self.whisper_language.strip():
            return self.whisper_language.strip()
        return None if self.follow_customer_language else ("ur" if self.customer_language.strip() == "ur" else "en")

    @property
    def spoken_store_name(self) -> str:
        return self.store_name_spoken_ur if self.language == "ur" else self.store_name

    @property
    def llm_enabled(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def tts_enabled(self) -> bool:
        return bool(self.elevenlabs_api_key and self.elevenlabs_voice_id)


@lru_cache
def get_settings() -> Settings:
    return Settings()
