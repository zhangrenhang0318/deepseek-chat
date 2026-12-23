from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = (
        "mysql+pymysql://deepseek:deepseek@localhost:3307/deepseek_chat?charset=utf8mb4"
    )

    # 上游模型服务（默认火山方舟 Ark 的 OpenAI 兼容接口）
    deepseek_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    deepseek_api_key: str = ""
    deepseek_flash_api_key: str = ""
    deepseek_flash_model: str = "deepseek-v4-1-flash-261214"
    deepseek_pro_api_key: str = ""
    deepseek_pro_model: str = "deepseek-v4-pro-ga-260813"

    # 联网搜索数据源（必应 RSS）
    search_base_url: str = "https://cn.bing.com/search"

    jwt_secret: str = "please-change-me-in-env-at-least-32-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def model_credentials(self, model: str) -> tuple[str, str]:
        """根据前端模型标识返回 (上游模型名, API Key)。"""
        if model == "deepseek-v4-pro":
            return (
                self.deepseek_pro_model,
                self.deepseek_pro_api_key or self.deepseek_api_key,
            )
        return (
            self.deepseek_flash_model,
            self.deepseek_flash_api_key or self.deepseek_api_key,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
