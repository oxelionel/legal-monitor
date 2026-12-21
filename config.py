"""Configuração central do Legal Monitor.

Lê variáveis de ambiente (opcionalmente a partir de um arquivo ``.env`` na raiz
do projeto) sem depender de bibliotecas externas. Nenhuma credencial deve ser
escrita diretamente no código.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    """Carrega pares CHAVE=valor de um arquivo .env sem sobrescrever o ambiente."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

APP_NAME = "Legal Monitor"
APP_SLOGAN = "Inteligência jurídica. Monitoramento estratégico."
APP_VERSION = "1.0.0"

DATABASE_URL = os.environ.get(
    "LEGAL_MONITOR_DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'data' / 'legal_monitor.db').as_posix()}",
)
def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "sim"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


# Nome registrado na auditoria apenas para ações do sistema/scripts, sem login.
# As ações feitas na interface são registradas com o usuário logado.
DEFAULT_USER = os.environ.get("LEGAL_MONITOR_USER", "Sistema")
DEADLINE_ALERT_DAYS = _env_int("LEGAL_MONITOR_DEADLINE_ALERT_DAYS", 7)

# --- Login e papéis ---------------------------------------------------------
# Primeiro administrador: criado na primeira execução a partir destas variáveis
# (se definidas) ou pela tela inicial de configuração. Nunca há senha padrão
# embutida no código fora do modo demonstração explícito abaixo.
ADMIN_USERNAME = os.environ.get("LEGAL_MONITOR_ADMIN_USERNAME", "").strip()
ADMIN_PASSWORD = os.environ.get("LEGAL_MONITOR_ADMIN_PASSWORD", "")
ADMIN_DISPLAY_NAME = os.environ.get("LEGAL_MONITOR_ADMIN_DISPLAY_NAME", "").strip()
SESSION_TIMEOUT_MINUTES = max(5, _env_int("LEGAL_MONITOR_SESSION_TIMEOUT_MINUTES", 120))
LOGIN_MAX_ATTEMPTS = max(1, _env_int("LEGAL_MONITOR_LOGIN_MAX_ATTEMPTS", 5))
LOGIN_LOCKOUT_MINUTES = max(1, _env_int("LEGAL_MONITOR_LOGIN_LOCKOUT_MINUTES", 15))

# --- Modo demonstração (explícito; desligado por padrão) --------------------
# Com LEGAL_MONITOR_DEMO_MODE=true o sistema carrega dados fictícios e cria a
# conta pública de demonstração documentada no README (papel "usuario", sem
# acesso à administração). NUNCA ative em um banco com dados reais.
DEMO_MODE = _env_bool("LEGAL_MONITOR_DEMO_MODE", False)
DEMO_USERNAME = os.environ.get("LEGAL_MONITOR_DEMO_USERNAME", "demo").strip() or "demo"
DEMO_PASSWORD = os.environ.get("LEGAL_MONITOR_DEMO_PASSWORD", "demo1234")
# Compatibilidade: carregar a base fictícia em banco vazio só acontece no modo
# demonstração ou se esta variável for ligada explicitamente.
AUTO_SEED_DEMO = DEMO_MODE or _env_bool("LEGAL_MONITOR_AUTO_SEED_DEMO", False)

# Pasta dos backups do banco (criada sob demanda; fora do Git).
BACKUP_DIR = Path(os.environ.get("LEGAL_MONITOR_BACKUP_DIR", str(BASE_DIR / "backups")))
