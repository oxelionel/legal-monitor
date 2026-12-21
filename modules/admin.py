"""Administração (só papel admin): usuários e backup do banco.

Também concentra a troca da própria senha, disponível para qualquer usuário
logado. As regras de verdade ficam em services/auth.py e services/backup.py;
aqui é só a tela — e mesmo que alguém force a tela, os serviços conferem.
"""
from __future__ import annotations

import streamlit as st

import config
from database.db import session_scope
from modules import ui
from services import audit, auth
from services import backup as backup_service


def render_own_password(user: dict) -> None:
    st.markdown("#### Minha senha")
    with st.form("own_password_form"):
        current = st.text_input("Senha atual", type="password", autocomplete="current-password")
        new = st.text_input("Nova senha", type="password", autocomplete="new-password",
                            help=f"Pelo menos {auth.MIN_PASSWORD_LENGTH} caracteres.")
        confirm = st.text_input("Repita a nova senha", type="password", autocomplete="new-password")
        submitted = st.form_submit_button("Trocar minha senha")
    if submitted:
        if new != confirm:
            st.error("As senhas novas não conferem.")
            return
        try:
            with session_scope() as s:
                auth.change_own_password(s, user["id"], current, new)
            ui.notify("Senha trocada com sucesso.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def render_users(user: dict) -> None:
    auth.require_admin(user)
    st.markdown("#### Usuários")
    st.caption(
        "**Administrador** gerencia usuários, regras de classificação, backup e dados de "
        "demonstração. **Usuário** usa o sistema no dia a dia. Desativar uma conta impede "
        "o login sem apagar o histórico dela."
    )
    with session_scope() as s:
        rows = [(u.id, u.username, u.display_name, u.role, u.is_active, u.is_demo,
                 u.last_login_at, u.locked_until) for u in auth.list_users(s)]
    for uid, username, display, role, active, is_demo, last_login, locked in rows:
        c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 1.4])
        badges = ui.badge(auth.ROLE_LABELS.get(role, role), "navy" if role == auth.ROLE_ADMIN else "blue")
        if not active:
            badges += " " + ui.badge("Desativado", "red")
        if is_demo:
            badges += " " + ui.demo_badge(True)
        c1.markdown(f"**{ui.esc(display)}** · `{ui.esc(username)}`<br>{badges}", unsafe_allow_html=True)
        c2.caption(f"Último login: {ui.fmt_date(last_login, with_time=True)}")
        new_role = c3.selectbox(
            "Papel", [auth.ROLE_USER, auth.ROLE_ADMIN],
            index=1 if role == auth.ROLE_ADMIN else 0,
            format_func=auth.ROLE_LABELS.get, key=f"role_{uid}", label_visibility="collapsed",
        )
        if new_role != role:
            try:
                with session_scope() as s:
                    auth.update_user(s, uid, role=new_role, actor=user["display_name"], actor_id=user["id"])
                ui.notify(f"Papel de {username} atualizado.")
                st.rerun()
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
        if c4.button("Desativar" if active else "Reativar", key=f"toggle_{uid}",
                     disabled=uid == user["id"] and active):
            try:
                with session_scope() as s:
                    auth.update_user(s, uid, is_active=not active,
                                     actor=user["display_name"], actor_id=user["id"])
                ui.notify(f"Usuário {username} {'desativado' if active else 'reativado'}.")
                st.rerun()
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
        with st.expander(f"Redefinir senha de {username}"):
            with st.form(f"reset_pw_{uid}"):
                new_pw = st.text_input("Nova senha", type="password", autocomplete="new-password",
                                       key=f"reset_pw_value_{uid}")
                if st.form_submit_button("Redefinir senha"):
                    try:
                        with session_scope() as s:
                            auth.set_password(s, uid, new_pw, actor=user["display_name"])
                        ui.notify(f"Senha de {username} redefinida. Avise a pessoa por um canal seguro.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

    st.markdown("##### Cadastrar novo usuário")
    with st.form("new_user_form"):
        c1, c2 = st.columns(2)
        display = c1.text_input("Nome de exibição")
        username = c2.text_input("Nome de usuário (ex.: joao.pedro)")
        c3, c4 = st.columns(2)
        role = c3.selectbox("Papel", [auth.ROLE_USER, auth.ROLE_ADMIN], format_func=auth.ROLE_LABELS.get)
        password = c4.text_input("Senha inicial", type="password", autocomplete="new-password",
                                 help="A pessoa pode trocar depois em Configurações → Minha senha.")
        submitted = st.form_submit_button("Criar usuário", type="primary")
    if submitted:
        try:
            with session_scope() as s:
                auth.create_user(s, username, display, password, role, actor=user["display_name"])
            ui.notify(f"Usuário {username} criado.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def render_backup(user: dict) -> None:
    auth.require_admin(user)
    st.markdown("#### Backup do banco de dados")
    st.write(
        "O backup é uma cópia completa e conferida de tudo (clientes, publicações, "
        "prazos, usuários e histórico). Crie com frequência e **guarde uma cópia fora "
        "deste computador** (nuvem do escritório ou pendrive guardado com segurança) — "
        "backup só no mesmo disco não protege contra perda do computador."
    )
    if st.button("Criar backup agora", type="primary", icon=":material/backup:"):
        try:
            path = backup_service.create_backup()
            with session_scope() as s:
                audit.log(s, "SISTEMA", "sistema", f"Backup do banco criado ({path.name}).")
            ui.notify(f"Backup criado e conferido: {path.name}")
            st.rerun()
        except (ValueError, FileNotFoundError, RuntimeError) as exc:
            st.error(str(exc))
    backups = backup_service.list_backups()
    if not backups:
        st.caption("Nenhum backup ainda nesta pasta.")
    for path in backups[:10]:
        c1, c2 = st.columns([3, 1])
        c1.caption(f"{path.name} · {path.stat().st_size / 1024:.0f} KB")
        c2.download_button("Baixar", data=path.read_bytes(), file_name=path.name,
                           mime="application/octet-stream", key=f"dl_{path.name}")
    st.caption(
        "Para **restaurar** um backup, pare o sistema e rode no terminal: "
        "`python scripts/backup.py restaurar backups/<arquivo>.db` "
        "(passo a passo no INSTALACAO.md). A restauração guarda antes uma cópia "
        "de segurança do banco atual."
    )
    st.caption(f"Pasta de backups: `{config.BACKUP_DIR}`")
