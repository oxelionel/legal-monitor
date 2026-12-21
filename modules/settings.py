"""Configurações: minha senha, usuários e backup (admin), demonstração e ambiente."""
from __future__ import annotations

import streamlit as st
from sqlalchemy import func, select

import config
from data.demo_data import has_demo_data, load_demo_data, remove_demo_data
from database.db import session_scope
from database.models import AuditLog, Client, Deadline, Match, Publication
from modules import admin, login, ui
from services import audit, auth


def render() -> None:
    user = login.current_user() or {}
    is_admin = auth.is_admin(user)
    ui.page_header("Configurações", "Sua conta, usuários, backup, base de demonstração e ambiente.", "Sistema")

    if user:
        admin.render_own_password(user)
    if is_admin:
        st.divider()
        admin.render_users(user)
        st.divider()
        admin.render_backup(user)
    else:
        st.info("Usuários, backup e dados de demonstração são gerenciados por um administrador.")

    with session_scope() as s:
        demo = has_demo_data(s)
        counts = {label: s.scalar(select(func.count()).select_from(model)) or 0
                  for label, model in [("Clientes", Client), ("Publicações", Publication), ("Correspondências", Match),
                                       ("Possíveis prazos", Deadline), ("Registros de auditoria", AuditLog)]}
        demo_counts = {
            "Clientes": s.scalar(select(func.count(Client.id)).where(Client.is_demo)) or 0,
            "Publicações": s.scalar(select(func.count(Publication.id)).where(Publication.is_demo)) or 0,
            "Possíveis prazos": s.scalar(select(func.count(Deadline.id)).where(Deadline.is_demo)) or 0,
        }

    st.divider()
    st.markdown("#### Dados demonstrativos")
    ui.callout("A base de demonstração contém <b>apenas registros fictícios</b> (clientes, órgãos, números e textos "
               "inventados), identificados com o selo " + ui.demo_badge(True) + " e com a fonte “Dados de "
               "demonstração”. Ela <b>não representa publicações oficiais reais</b>. As datas são geradas em relação "
               "ao dia da carga.", "demo")
    ui.kpi_grid([dict(label=f"{k} (demo)", value=v, icon="file", tone="orange") for k, v in demo_counts.items()])

    c1, c2 = st.columns(2)
    with c1:
        label = "Restaurar dados demonstrativos" if demo else "Carregar dados demonstrativos"
        st.write("Recria a base fictícia do zero. Registros reais (não demonstrativos) **não** são afetados.")
        if st.button(label, type="primary", icon=":material/restart_alt:", disabled=not is_admin):
            with session_scope() as s:
                result = load_demo_data(s)
            ui.notify(f"Base de demonstração carregada: {result['clients']} clientes, {result['publications']} "
                      f"publicações, {result['matches']} correspondências e {result['deadlines']} possíveis prazos.")
            st.rerun()
    with c2:
        st.write("Remove todos os registros demonstrativos e seu histórico, mantendo os dados reais.")
        confirm = st.checkbox("Confirmo a remoção dos dados demonstrativos", disabled=not (demo and is_admin))
        if st.button("Remover dados demonstrativos", disabled=not (demo and confirm and is_admin), icon=":material/delete_sweep:"):
            with session_scope() as s:
                remove_demo_data(s)
                audit.log(s, "SISTEMA", "sistema", "Dados demonstrativos removidos.")
            ui.notify("Dados demonstrativos removidos.")
            st.rerun()
    st.caption("A base fictícia só é carregada automaticamente no modo demonstração "
               "(`LEGAL_MONITOR_DEMO_MODE=true` no `.env`). Nunca ative esse modo com dados reais.")

    st.markdown("#### Ambiente")
    db_url = config.DATABASE_URL
    shown = db_url.split("///")[-1] if db_url.startswith("sqlite") else db_url.split("@")[-1]
    ui.kv([("Versão", config.APP_VERSION), ("Banco de dados", ui.esc(shown)),
           ("Você está logado como", ui.esc(user.get("display_name", "—"))),
           ("Seu papel", ui.esc(auth.ROLE_LABELS.get(user.get("role", ""), "—"))),
           ("Modo demonstração", "ATIVO (dados fictícios)" if config.DEMO_MODE else "desligado"),
           ("Sessão expira após", f"{config.SESSION_TIMEOUT_MINUTES} min sem uso"),
           ("Antecedência de alerta", f"{config.DEADLINE_ALERT_DAYS} dias")])
    ui.kv([(k, str(v)) for k, v in counts.items()])
