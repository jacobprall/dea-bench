import os
from dotenv import load_dotenv

load_dotenv(override=True)


class Config:
    @staticmethod
    def get_setting(key: str, default: str | None = None) -> str | None:
        env_val = os.environ.get(key.upper())
        if env_val is not None:
            return env_val
        return default

    @property
    def setup_timeout_sec(self) -> float:
        return float(self.get_setting("setup_timeout_sec", "120.0"))

    @property
    def default_agent_timeout_sec(self) -> float:
        return float(self.get_setting("default_agent_timeout_sec", "180.0"))

    @property
    def default_test_timeout_sec(self) -> float:
        return float(self.get_setting("default_test_timeout_sec", "60.0"))

    @property
    def cleanup_timeout_sec(self) -> float:
        return float(self.get_setting("cleanup_timeout_sec", "30.0"))

    @property
    def postgres_host(self) -> str:
        return self.get_setting("postgres_host", "postgres")

    @property
    def postgres_port(self) -> int:
        return int(self.get_setting("postgres_port", "5432"))

    @property
    def postgres_user(self) -> str:
        return self.get_setting("postgres_user", "dea_bench")

    @property
    def postgres_password(self) -> str:
        return self.get_setting("postgres_password", "dea_bench")

    @property
    def postgres_db(self) -> str:
        return self.get_setting("postgres_db", "dea_bench")

    @property
    def file_diff_exclude_paths(self) -> list[str]:
        exclude_paths_str = self.get_setting(
            "file_diff_exclude_paths", "/tmp,/logs,/var,/target,/build,/node_modules"
        )
        if exclude_paths_str:
            return [path.strip() for path in exclude_paths_str.split(",") if path.strip()]
        return []

    @property
    def use_dynamic_logging(self) -> bool:
        return self.get_setting("use_dynamic_logging", "true").lower() in (
            "true", "1", "yes", "on"
        )


config = Config()
