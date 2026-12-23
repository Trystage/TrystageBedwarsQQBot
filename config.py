import os
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent

# WebSocket服务器配置
WEBSOCKET_HOST = "0.0.0.0"
WEBSOCKET_PORT = 11001

# 群组ID配置
ADMIN_GROUP_ID = 458136700
TARGET_GROUP_ID = 649523125
BACKUP_GROUP_ID = 171357599
TEST_GROUP_ID = 695789887

# 资源目录
RESOURCE_DIR = PROJECT_ROOT / "resource"
DATA_DIR = PROJECT_ROOT / "data"

# 资源文件路径
FONT_FILE = RESOURCE_DIR / "1.ttf"
BACKGROUND_IMAGE = RESOURCE_DIR / "1.png"
# 预先抠好的角色立绘（透明底）。存在时优先使用，省去运行时抠图。
HERO_IMAGE = RESOURCE_DIR / "2.png"

# API密钥文件路径
API_KEY_FILE = RESOURCE_DIR / "key"

# 玩家数据 API 地址。默认指向线上旧 API;指向自建新 API 时用环境变量覆盖,
# 例如 TBW_API_BASE_URL=http://localhost:50008/v1/player
API_BASE_URL = os.getenv("TBW_API_BASE_URL", "https://api.trystage.cn/v1/player")

# 缓存目录
CACHE_DIR = PROJECT_ROOT / "cache"

# 日志目录
LOGS_DIR = PROJECT_ROOT / "logs"