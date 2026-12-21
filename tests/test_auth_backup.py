"""Testes de login, papéis, sessão, auditoria por usuário e backup."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from database import db
from database.models import AuditLog, Client
from services import audit, auth, backup


@pytest.fixture()
def admin(session):
    return auth.create_user(session, "maria.admin", "Maria Administradora",
                            "senha-forte-da-maria", auth.ROLE_ADMIN)


@pytest.fixture()
def comum(session):
    return auth.create_user(session, "joao.comum", "João Comum",
                            "senha-forte-do-joao", auth.ROLE_USER)


# --------------------------------------------------------------------- hash
def test_senha_guardada_so_como_hash_com_sal():
    h1 = auth.hash_password("minha-senha-secreta")
    h2 = auth.hash_password("minha-senha-secreta")
    assert "minha-senha-secreta" not in h1
    assert h1.startswith("scrypt$")
    assert h1 != h2  # sal aleatório: mesma senha, hashes diferentes
    assert auth.verify_password("minha-senha-secreta", h1)
    assert not auth.verify_password("senha-errada", h1)
    assert not auth.verify_password("minha-senha-secreta", "hash-invalido")


def test_politica_de_senha_e_usuario(session):
    with pytest.raises(ValueError):
        auth.create_user(session, "curto", "Curto", "123", auth.ROLE_USER)
    with pytest.raises(ValueError):
        auth.create_user(session, "nome inválido!", "X", "senha-longa-ok", auth.ROLE_USER)
    with pytest.raises(ValueError):
        auth.create_user(session, "igualzinho", "X", "igualzinho", auth.ROLE_USER)


def test_usuario_duplicado_bloqueado(session, comum):
    with pytest.raises(ValueError):
        auth.create_user(session, "JOAO.COMUM", "Outro João", "outra-senha-ok", auth.ROLE_USER)


# --------------------------------------------------------------------- login
def test_login_correto_e_errado(session, comum):
    ok = auth.authenticate(session, "joao.comum", "senha-forte-do-joao")
    assert ok.ok and ok.user.id == comum.id and ok.user.last_login_at is not None
    errado = auth.authenticate(session, "joao.comum", "senha-errada")
    assert not errado.ok and "incorretos" in errado.message
    inexistente = auth.authenticate(session, "ninguem", "tanto-faz-123")
    assert not inexistente.ok and inexistente.message == errado.message  # não revela se existe


def test_bloqueio_apos_tentativas_e_desbloqueio(session, comum):
    agora = datetime(2026, 12, 21, 10, 0, 0)
    for _ in range(4):
        r = auth.authenticate(session, "joao.comum", "errada-errada", now=agora,
                              max_attempts=5, lockout_minutes=15)
        assert not r.ok and r.locked_until is None
    r = auth.authenticate(session, "joao.comum", "errada-errada", now=agora,
                          max_attempts=5, lockout_minutes=15)
    assert not r.ok and r.locked_until == agora + timedelta(minutes=15)
    # mesmo com a senha certa, durante o bloqueio não entra
    r = auth.authenticate(session, "joao.comum", "senha-forte-do-joao",
                          now=agora + timedelta(minutes=5), max_attempts=5, lockout_minutes=15)
    assert not r.ok and "bloqueada" in r.message
    # passado o bloqueio, entra e zera o contador
    r = auth.authenticate(session, "joao.comum", "senha-forte-do-joao",
                          now=agora + timedelta(minutes=16), max_attempts=5, lockout_minutes=15)
    assert r.ok and r.user.failed_attempts == 0 and r.user.locked_until is None


def test_usuario_desativado_nao_entra(session, admin, comum):
    auth.update_user(session, comum.id, is_active=False, actor="Maria", actor_id=admin.id)
    r = auth.authenticate(session, "joao.comum", "senha-forte-do-joao")
    assert not r.ok


def test_sucesso_zera_contador_de_erros(session, comum):
    auth.authenticate(session, "joao.comum", "errada-errada")
    auth.authenticate(session, "joao.comum", "errada-errada")
    r = auth.authenticate(session, "joao.comum", "senha-forte-do-joao")
    assert r.ok and r.user.failed_attempts == 0


# --------------------------------------------------------------------- papéis
def test_papeis_admin_e_usuario(session, admin, comum):
    assert auth.is_admin(admin) and not auth.is_admin(comum)
    assert auth.is_admin({"role": "admin"}) and not auth.is_admin(None)
    auth.require_admin(admin)
    with pytest.raises(PermissionError):
        auth.require_admin(comum)
    with pytest.raises(PermissionError):
        auth.require_admin(None)


def test_ultimo_admin_nao_pode_ser_removido(session, admin, comum):
    with pytest.raises(ValueError):
        auth.update_user(session, admin.id, role=auth.ROLE_USER, actor_id=comum.id)
    with pytest.raises(ValueError):
        auth.update_user(session, admin.id, is_active=False, actor_id=comum.id)
    # com um segundo admin, a troca passa a ser permitida
    auth.update_user(session, comum.id, role=auth.ROLE_ADMIN, actor_id=admin.id)
    auth.update_user(session, admin.id, role=auth.ROLE_USER, actor_id=comum.id)
    assert not auth.is_admin(session.get(type(admin), admin.id))


def test_primeiro_admin_so_uma_vez(session):
    assert not auth.has_any_user(session)
    criado = auth.ensure_first_admin(session, "chefe", "senha-do-chefe-ok", "Chefe")
    assert criado is not None and criado.role == auth.ROLE_ADMIN
    assert auth.ensure_first_admin(session, "outro", "outra-senha-ok") is None


def test_conta_demo_e_usuario_comum(session):
    demo = auth.ensure_demo_user(session)
    assert demo.is_demo and demo.role == auth.ROLE_USER and not auth.is_admin(demo)
    assert auth.ensure_demo_user(session).id == demo.id  # não duplica
    r = auth.authenticate(session, demo.username, "demo1234")
    assert r.ok


def test_trocar_e_redefinir_senha(session, admin, comum):
    with pytest.raises(ValueError):
        auth.change_own_password(session, comum.id, "senha-atual-errada", "nova-senha-ok")
    auth.change_own_password(session, comum.id, "senha-forte-do-joao", "nova-senha-do-joao")
    assert auth.authenticate(session, "joao.comum", "nova-senha-do-joao").ok
    auth.set_password(session, comum.id, "senha-redefinida-ok", actor="Maria")
    assert auth.authenticate(session, "joao.comum", "senha-redefinida-ok").ok


# --------------------------------------------------------------------- sessão
def test_sessao_expira():
    inicio = datetime(2026, 12, 21, 10, 0, 0)
    expira = auth.session_expiry(inicio, timeout_minutes=120)
    assert expira == inicio + timedelta(hours=2)
    assert not auth.is_session_expired(expira, inicio + timedelta(minutes=119))
    assert auth.is_session_expired(expira, inicio + timedelta(minutes=121))
    assert auth.is_session_expired(None, inicio)


# ------------------------------------------------------------------ auditoria
def test_auditoria_registra_usuario_logado(session, admin, comum):
    audit.set_current_user(comum.display_name)
    try:
        audit.log(session, "CRIAÇÃO", "cliente", "Cliente de teste cadastrado.", 1)
    finally:
        audit.set_current_user(None)
    entrada = session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert entrada.user == "João Comum"
    # login e tentativa errada também ficam registrados, com quem tentou
    auth.authenticate(session, "joao.comum", "senha-errada")
    auth.authenticate(session, "joao.comum", "senha-forte-do-joao")
    acoes = [e.action for e in session.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert "SEGURANÇA" in acoes and "LOGIN" in acoes
    login_entry = session.scalars(
        select(AuditLog).where(AuditLog.action == "LOGIN")).first()
    assert login_entry.user == "João Comum"


# --------------------------------------------------------------------- backup
def _seed_client(session):
    session.add(Client(name="Cliente Backup Ltda", name_normalized="cliente backup ltda",
                       client_type="Pessoa jurídica"))
    session.commit()


def test_backup_cria_copia_integra_com_os_dados(session, db_url, tmp_path):
    _seed_client(session)
    db_path = db_url.removeprefix("sqlite:///")
    destino = backup.create_backup(tmp_path / "backups", db_path=db_path)
    assert destino.exists() and destino in backup.list_backups(tmp_path / "backups")
    conn = sqlite3.connect(destino)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        nomes = [r[0] for r in conn.execute("SELECT name FROM clients")]
        assert nomes == ["Cliente Backup Ltda"]
        tabelas = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert "users" in tabelas
    finally:
        conn.close()


def test_restauracao_volta_os_dados_e_guarda_copia_de_seguranca(session, db_url, tmp_path):
    _seed_client(session)
    db_path = db_url.removeprefix("sqlite:///")
    destino = backup.create_backup(tmp_path / "backups", db_path=db_path)
    # apaga o cliente no banco "atual" e restaura o backup por cima
    session.query(Client).delete()
    session.commit()
    session.close()
    db.get_engine().dispose()
    seguranca = backup.restore_backup(destino, db_path=db_path, safety_dir=tmp_path / "backups")
    assert seguranca is not None and seguranca.exists()
    conn = sqlite3.connect(db_path)
    try:
        assert [r[0] for r in conn.execute("SELECT name FROM clients")] == ["Cliente Backup Ltda"]
    finally:
        conn.close()


def test_restauracao_recusa_arquivo_invalido(tmp_path):
    lixo = tmp_path / "lixo.db"
    lixo.write_bytes(b"isto nao e um banco sqlite")
    with pytest.raises((ValueError, FileNotFoundError)):
        backup.restore_backup(lixo, db_path=tmp_path / "atual.db")
    with pytest.raises(FileNotFoundError):
        backup.restore_backup(tmp_path / "nao-existe.db", db_path=tmp_path / "atual.db")
