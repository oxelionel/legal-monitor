"""Autenticação e papéis do Legal Monitor.

Analogia rápida: pense numa portaria de prédio.
- A **senha** nunca fica escrita num papel: guardamos só uma "impressão
  digital" dela (hash scrypt com sal aleatório). Nem quem tem o banco
  consegue ler a senha original.
- O **papel** é o crachá: ``admin`` abre a sala da administração (usuários,
  regras, backup, dados de demonstração); ``usuario`` usa o sistema no dia a
  dia (clientes, publicações, triagem, prazos, relatórios).
- Errar a senha várias vezes **tranca a porta por alguns minutos**
  (bloqueio temporário), para dificultar tentativa automática de senhas.
- A **sessão** é o crachá de visitante com hora para expirar: depois do
  tempo configurado sem uso, é preciso entrar de novo.

Nenhuma dependência nova: só a biblioteca padrão do Python (``hashlib``).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import config
from database.models import User
from services import audit

ROLE_ADMIN = "admin"
ROLE_USER = "usuario"
ROLE_LABELS = {ROLE_ADMIN: "Administrador", ROLE_USER: "Usuário"}

MIN_PASSWORD_LENGTH = 8
_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")

# Parâmetros do scrypt (custo alto de propósito: testar senha errada em massa
# fica caro). Ficam gravados junto do hash para permitir ajuste futuro.
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SALT_BYTES = 16

# Hash descartável usado quando o usuário não existe, para o tempo de resposta
# não revelar se o login existe ou não.
_DUMMY_HASH = None


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(24))
    return _DUMMY_HASH


# --------------------------------------------------------------------- senhas
def hash_password(password: str) -> str:
    """Gera o hash forte da senha (scrypt + sal aleatório único por senha)."""
    salt = secrets.token_bytes(_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt,
        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_DKLEN,
    )
    return "scrypt${n}${r}${p}${salt}${hash}".format(
        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P,
        salt=base64.b64encode(salt).decode("ascii"),
        hash=base64.b64encode(derived).decode("ascii"),
    )


def verify_password(password: str, stored: str) -> bool:
    """Confere a senha contra o hash guardado, em tempo constante."""
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        derived = hashlib.scrypt(
            password.encode("utf-8"), salt=salt,
            n=int(n), r=int(r), p=int(p), dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(derived, expected)


def validate_password(password: str, username: str = "") -> None:
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise ValueError(f"A senha precisa ter pelo menos {MIN_PASSWORD_LENGTH} caracteres.")
    if username and password.strip().lower() == username.strip().lower():
        raise ValueError("A senha não pode ser igual ao nome de usuário.")


def normalize_username(username: str) -> str:
    return (username or "").strip().lower()


def validate_username(username: str) -> str:
    normalized = normalize_username(username)
    if not _USERNAME_RE.match(normalized):
        raise ValueError(
            "Nome de usuário inválido: use de 3 a 40 caracteres, só letras "
            "minúsculas, números, ponto, hífen ou sublinhado (ex.: maria.silva)."
        )
    return normalized


# --------------------------------------------------------------------- papéis
def is_admin(user: User | dict | None) -> bool:
    if user is None:
        return False
    role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    return role == ROLE_ADMIN


def require_admin(user: User | dict | None) -> None:
    """Barreira de serviço: configurações sensíveis exigem papel admin."""
    if not is_admin(user):
        raise PermissionError("Esta ação exige um usuário administrador.")


# --------------------------------------------------------------------- sessão
def session_expiry(now: datetime | None = None, timeout_minutes: int | None = None) -> datetime:
    now = now or datetime.now()
    minutes = timeout_minutes if timeout_minutes is not None else config.SESSION_TIMEOUT_MINUTES
    return now + timedelta(minutes=minutes)


def is_session_expired(expires_at: datetime | None, now: datetime | None = None) -> bool:
    if expires_at is None:
        return True
    return (now or datetime.now()) >= expires_at


# --------------------------------------------------------------------- CRUD
def has_any_user(session: Session) -> bool:
    return bool(session.scalar(select(func.count(User.id))))


def get_user(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(User.username == normalize_username(username)))


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).order_by(User.username)))


def create_user(
    session: Session,
    username: str,
    display_name: str,
    password: str,
    role: str = ROLE_USER,
    *,
    is_demo: bool = False,
    actor: str | None = None,
    skip_password_policy: bool = False,
) -> User:
    username = validate_username(username)
    if role not in ROLE_LABELS:
        raise ValueError(f"Papel desconhecido: {role}")
    if not (display_name or "").strip():
        raise ValueError("Informe o nome de exibição do usuário.")
    if not skip_password_policy:
        validate_password(password, username)
    if get_user(session, username) is not None:
        raise ValueError(f"Já existe um usuário com o login “{username}”.")
    user = User(
        username=username,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        is_demo=is_demo,
    )
    session.add(user)
    session.flush()
    audit.log(session, "CRIAÇÃO", "usuario",
              f"Usuário “{username}” criado com papel {ROLE_LABELS[role]}.",
              user.id, user=actor)
    return user


def _active_admins(session: Session) -> int:
    return session.scalar(
        select(func.count(User.id)).where(User.role == ROLE_ADMIN, User.is_active)
    ) or 0


def update_user(
    session: Session,
    user_id: int,
    *,
    display_name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    actor: str | None = None,
    actor_id: int | None = None,
) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise ValueError("Usuário não encontrado.")
    if role is not None and role not in ROLE_LABELS:
        raise ValueError(f"Papel desconhecido: {role}")
    losing_admin = user.role == ROLE_ADMIN and user.is_active and (
        (role is not None and role != ROLE_ADMIN) or is_active is False
    )
    if losing_admin and _active_admins(session) <= 1:
        raise ValueError("Não é possível remover o último administrador ativo do sistema.")
    if is_active is False and actor_id is not None and actor_id == user.id:
        raise ValueError("Você não pode desativar a própria conta.")
    changes = []
    if display_name is not None and display_name.strip() and display_name.strip() != user.display_name:
        user.display_name = display_name.strip()
        changes.append("nome")
    if role is not None and role != user.role:
        user.role = role
        changes.append(f"papel para {ROLE_LABELS[role]}")
    if is_active is not None and is_active != user.is_active:
        user.is_active = is_active
        if is_active:
            user.failed_attempts = 0
            user.locked_until = None
        changes.append("ativação" if is_active else "desativação")
    if changes:
        audit.log(session, "ALTERAÇÃO", "usuario",
                  f"Usuário “{user.username}” alterado ({', '.join(changes)}).",
                  user.id, user=actor)
    return user


def set_password(session: Session, user_id: int, new_password: str, *, actor: str | None = None) -> User:
    """Redefinição de senha por administrador (ou pelo próprio dono já conferido)."""
    user = session.get(User, user_id)
    if user is None:
        raise ValueError("Usuário não encontrado.")
    validate_password(new_password, user.username)
    user.password_hash = hash_password(new_password)
    user.failed_attempts = 0
    user.locked_until = None
    audit.log(session, "SEGURANÇA", "usuario",
              f"Senha do usuário “{user.username}” redefinida.", user.id, user=actor)
    return user


def change_own_password(session: Session, user_id: int, current_password: str, new_password: str) -> User:
    user = session.get(User, user_id)
    if user is None or not verify_password(current_password, user.password_hash):
        raise ValueError("Senha atual incorreta.")
    return set_password(session, user_id, new_password, actor=user.display_name)


# --------------------------------------------------------------------- login
@dataclass
class AuthResult:
    ok: bool
    user: User | None = None
    message: str = ""
    locked_until: datetime | None = None


_GENERIC_ERROR = "Usuário ou senha incorretos."


def authenticate(
    session: Session,
    username: str,
    password: str,
    *,
    now: datetime | None = None,
    max_attempts: int | None = None,
    lockout_minutes: int | None = None,
) -> AuthResult:
    """Tenta entrar. Mensagem de erro genérica; bloqueio após N erros seguidos."""
    now = now or datetime.now()
    max_attempts = max_attempts if max_attempts is not None else config.LOGIN_MAX_ATTEMPTS
    lockout_minutes = lockout_minutes if lockout_minutes is not None else config.LOGIN_LOCKOUT_MINUTES
    username = normalize_username(username)
    user = get_user(session, username) if username else None

    if user is None:
        verify_password(password or "", _dummy_hash())  # tempo parecido com usuário real
        audit.log(session, "SEGURANÇA", "usuario",
                  f"Tentativa de login com usuário inexistente (“{username or '—'}”).",
                  user=username or "desconhecido")
        return AuthResult(False, message=_GENERIC_ERROR)

    if user.locked_until is not None and user.locked_until > now:
        minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        return AuthResult(
            False, user=user, locked_until=user.locked_until,
            message=f"Conta temporariamente bloqueada por tentativas erradas. "
                    f"Tente de novo em cerca de {minutes} minuto(s) ou peça a um administrador.",
        )
    if user.locked_until is not None and user.locked_until <= now:
        user.locked_until = None
        user.failed_attempts = 0

    if not user.is_active:
        verify_password(password or "", user.password_hash)
        audit.log(session, "SEGURANÇA", "usuario",
                  f"Tentativa de login em conta desativada (“{username}”).",
                  user.id, user=username)
        return AuthResult(False, user=user, message=_GENERIC_ERROR)

    if not verify_password(password or "", user.password_hash):
        user.failed_attempts = (user.failed_attempts or 0) + 1
        locked = user.failed_attempts >= max_attempts
        if locked:
            user.locked_until = now + timedelta(minutes=lockout_minutes)
        audit.log(session, "SEGURANÇA", "usuario",
                  f"Senha incorreta para “{username}” "
                  f"(tentativa {user.failed_attempts} de {max_attempts})"
                  + (f"; conta bloqueada por {lockout_minutes} minuto(s)." if locked else "."),
                  user.id, user=username)
        if locked:
            return AuthResult(
                False, user=user, locked_until=user.locked_until,
                message=f"Muitas tentativas erradas. Conta bloqueada por {lockout_minutes} minuto(s).",
            )
        return AuthResult(False, user=user, message=_GENERIC_ERROR)

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    audit.log(session, "LOGIN", "usuario",
              f"Login realizado por {user.display_name} ({ROLE_LABELS.get(user.role, user.role)}).",
              user.id, user=user.display_name)
    return AuthResult(True, user=user, message="Login realizado.")


def log_logout(session: Session, user: dict | User) -> None:
    name = user.get("display_name") if isinstance(user, dict) else user.display_name
    uid = user.get("id") if isinstance(user, dict) else user.id
    audit.log(session, "LOGOUT", "usuario", f"Logout de {name}.", uid, user=name)


# ------------------------------------------------------- primeiro admin / demo
def ensure_first_admin(
    session: Session,
    username: str,
    password: str,
    display_name: str = "",
) -> User | None:
    """Cria o primeiro administrador — só se ainda não existir nenhum usuário.

    Usado tanto pelas variáveis de ambiente quanto pela tela inicial de
    configuração. Nunca sobrescreve contas existentes.
    """
    if has_any_user(session):
        return None
    return create_user(
        session, username, display_name or username, password,
        role=ROLE_ADMIN, actor="Configuração inicial",
    )


def ensure_demo_user(session: Session) -> User:
    """Conta pública de demonstração (papel comum). Só chamar no modo demo."""
    existing = get_user(session, config.DEMO_USERNAME)
    if existing is not None:
        return existing
    return create_user(
        session, config.DEMO_USERNAME, "Visitante (demonstração)",
        config.DEMO_PASSWORD, role=ROLE_USER, is_demo=True,
        actor="Modo demonstração", skip_password_policy=True,
    )
