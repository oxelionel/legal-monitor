"""Tela de entrada: login, primeira configuração e sessão.

O fluxo é o da portaria: sem crachá válido (sessão dentro do prazo), ninguém
passa daqui — nenhuma página do sistema é montada antes do login.
"""
from __future__ import annotations

import streamlit as st

import config
from database.db import session_scope
from modules import ui
from services import audit, auth

SESSION_KEY = "auth_user"
EXPIRY_KEY = "auth_expires_at"


def current_user() -> dict | None:
    user = st.session_state.get(SESSION_KEY)
    if not user:
        return None
    expires_at = st.session_state.get(EXPIRY_KEY)
    if auth.is_session_expired(expires_at):
        _clear_session()
        st.session_state["_session_expired"] = True
        return None
    # Uso renova o prazo: a expiração conta o tempo parado, não o tempo total.
    st.session_state[EXPIRY_KEY] = auth.session_expiry()
    audit.set_current_user(user["display_name"])
    return user


def _clear_session() -> None:
    st.session_state.pop(SESSION_KEY, None)
    st.session_state.pop(EXPIRY_KEY, None)
    audit.set_current_user(None)


def _start_session(user) -> None:
    st.session_state[SESSION_KEY] = {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_demo": user.is_demo,
    }
    st.session_state[EXPIRY_KEY] = auth.session_expiry()
    audit.set_current_user(user.display_name)


def logout() -> None:
    user = st.session_state.get(SESSION_KEY)
    if user:
        with session_scope() as s:
            auth.log_logout(s, user)
    _clear_session()
    ui.notify("Você saiu do sistema.", "info")
    st.rerun()


def sidebar_user_box(user: dict) -> None:
    role = auth.ROLE_LABELS.get(user["role"], user["role"])
    st.sidebar.markdown(
        f'<div class="lm-sidebar-foot" style="text-align:left">'
        f'👤 <b>{ui.esc(user["display_name"])}</b><br>'
        f'{ui.esc(user["username"])} · {ui.esc(role)}</div>',
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Sair (logout)", icon=":material/logout:", width="stretch"):
        logout()


def _centered():
    _, middle, _ = st.columns([1, 1.4, 1])
    return middle


def _demo_notice() -> None:
    if config.DEMO_MODE:
        st.warning(
            "**Modo demonstração ativo** — dados fictícios. "
            f"Entre com o usuário `{config.DEMO_USERNAME}` e a senha `{config.DEMO_PASSWORD}`. "
            "Nunca use este modo com dados reais.",
            icon="⚠️",
        )


def render_login() -> None:
    with _centered():
        st.markdown(f"### 🔐 Entrar no {config.APP_NAME}")
        st.caption("Acesso restrito a usuários cadastrados pelo administrador do escritório.")
        _demo_notice()
        if st.session_state.pop("_session_expired", False):
            st.info("Sua sessão expirou por tempo sem uso. Entre de novo para continuar.")
        with st.form("login_form"):
            username = st.text_input("Usuário", autocomplete="username")
            password = st.text_input("Senha", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Entrar", type="primary", width="stretch")
        if submitted:
            with session_scope() as s:
                result = auth.authenticate(s, username, password)
                user = result.user
                snapshot = None
                if result.ok and user is not None:
                    snapshot = (user.id, user.username, user.display_name, user.role, user.is_demo)
            if result.ok and snapshot:
                class _U:  # dados já lidos; a sessão do banco já fechou
                    pass
                u = _U()
                u.id, u.username, u.display_name, u.role, u.is_demo = snapshot
                _start_session(u)
                st.rerun()
            else:
                st.error(result.message)
        st.caption(
            f"Após {config.LOGIN_MAX_ATTEMPTS} senhas erradas seguidas, a conta fica "
            f"bloqueada por {config.LOGIN_LOCKOUT_MINUTES} minutos. Esqueceu a senha? "
            "Peça a um administrador para redefinir em Configurações → Usuários."
        )


def render_first_setup() -> None:
    """Primeira execução sem usuários e sem admin definido no ambiente."""
    with _centered():
        st.markdown(f"### 👋 Primeira configuração do {config.APP_NAME}")
        st.write(
            "Ainda não existe nenhum usuário. Crie agora a conta do **administrador** "
            "(a pessoa que vai cadastrar os demais usuários). Guarde a senha em local "
            "seguro: ela não fica escrita em lugar nenhum do sistema."
        )
        _demo_notice()
        with st.form("first_admin_form"):
            display_name = st.text_input("Seu nome (como vai aparecer no histórico)")
            username = st.text_input("Nome de usuário para entrar (ex.: maria.silva)")
            password = st.text_input("Senha", type="password", autocomplete="new-password",
                                     help=f"Pelo menos {auth.MIN_PASSWORD_LENGTH} caracteres; "
                                          "frases longas são mais seguras e fáceis de lembrar.")
            confirm = st.text_input("Repita a senha", type="password", autocomplete="new-password")
            submitted = st.form_submit_button("Criar administrador e entrar", type="primary", width="stretch")
        if submitted:
            if password != confirm:
                st.error("As senhas não conferem. Tente de novo.")
                return
            try:
                with session_scope() as s:
                    user = auth.ensure_first_admin(s, username, password, display_name)
                    snapshot = None if user is None else (
                        user.id, user.username, user.display_name, user.role, user.is_demo)
            except ValueError as exc:
                st.error(str(exc))
                return
            if snapshot is None:
                st.info("Um administrador já foi criado. Faça login.")
                st.rerun()
            class _U:
                pass
            u = _U()
            u.id, u.username, u.display_name, u.role, u.is_demo = snapshot
            _start_session(u)
            ui.notify("Administrador criado. Bem-vindo(a)!")
            st.rerun()
        st.caption(
            "Prefere automatizar? Defina `LEGAL_MONITOR_ADMIN_USERNAME` e "
            "`LEGAL_MONITOR_ADMIN_PASSWORD` no arquivo `.env` antes da primeira "
            "execução (veja o INSTALACAO.md)."
        )


def require_login() -> dict:
    """Devolve o usuário logado ou mostra login/configuração e para aqui."""
    user = current_user()
    if user:
        return user
    with session_scope() as s:
        any_user = auth.has_any_user(s)
    if any_user:
        render_login()
    else:
        render_first_setup()
    st.stop()
    raise AssertionError("st.stop() deveria interromper")  # pragma: no cover
