import json
from pathlib import Path
from pydantic import BaseModel
from typing import Dict, Any

WORKSPACE_DIR = Path(__file__).parent.parent.parent.resolve()
DEFAULT_OUTPUT_DIR = WORKSPACE_DIR / "outputs"
DEFAULT_CACHE_DIR = WORKSPACE_DIR / "cache"
DEFAULT_MODELS_DIR = WORKSPACE_DIR / "models"
SETTINGS_FILE = WORKSPACE_DIR / "settings.json"

class AppSettings(BaseModel):
    output_dir: str = str(DEFAULT_OUTPUT_DIR)
    cache_dir: str = str(DEFAULT_CACHE_DIR)
    models_dir: str = str(DEFAULT_MODELS_DIR)
    default_format: str = "wav"
    default_quality: str = "max"

class ConfigManager:
    def __init__(self):
        self.settings = AppSettings()
        self.load_settings()
        self.ensure_directories()

    def load_settings(self):
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r") as f:
                    data = json.load(f)
                    self.settings = AppSettings(**data)
            except Exception as e:
                print(f"Error loading settings.json: {e}. Using defaults.")
                self.settings = AppSettings()
        else:
            self.save_settings()

    def save_settings(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.settings.model_dump(), f, indent=4)
        except Exception as e:
            print(f"Error saving settings.json: {e}")

    def update_settings(self, new_data: Dict[str, Any]):
        # Update settings field-by-field and validate
        updated = self.settings.model_dump()
        updated.update(new_data)
        
        # Validate using pydantic
        self.settings = AppSettings(**updated)
        self.save_settings()
        self.ensure_directories()

    def ensure_directories(self):
        # Create output, cache and model directories if they don't exist
        Path(self.settings.output_dir).mkdir(parents=True, exist_ok=True)
        Path(self.settings.cache_dir).mkdir(parents=True, exist_ok=True)
        Path(self.settings.models_dir).mkdir(parents=True, exist_ok=True)

    def get_output_path(self) -> Path:
        return Path(self.settings.output_dir)

    def get_cache_path(self) -> Path:
        return Path(self.settings.cache_dir)

    def get_models_path(self) -> Path:
        return Path(self.settings.models_dir)

# Global configuration instance
config_manager = ConfigManager()
