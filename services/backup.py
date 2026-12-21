"""Backup e restauração do banco SQLite.

Analogia: o backup é uma **fotocópia completa e conferida** do caderno onde
o sistema anota tudo (clientes, publicações, prazos, usuários). Usamos a API
oficial de backup do SQLite, que copia mesmo com o sistema aberto, sem risco
de copiar um arquivo "pela metade". Depois de copiar, conferimos a cópia
(``PRAGMA integrity_check``) antes de dizer que deu certo.

Restaurar é trocar o caderno atual pela fotocópia guardada — por isso a
restauração valida o arquivo antes e guarda uma cópia de segurança do banco
atual, para dar para voltar atrás.
"""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import config

_EXPECTED_TABLES = {"clients", "publications", "audit_log", "users"}


def sqlite_path_from_url(url: str | None = None) -> Path:
    url = url or config.DATABASE_URL
    if not url.startswith("sqlite:///") or ":memory:" in url:
        raise ValueError(
            "Backup automático disponível apenas para banco SQLite em arquivo. "
            f"URL atual: {url.split('@')[-1]}"
        )
    return Path(url.removeprefix("sqlite:///"))


def _integrity_ok(path: Path) -> bool:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            return bool(row and row[0] == "ok")
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def _tables(path: Path) -> set[str]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def create_backup(
    dest_dir: Path | str | None = None,
    *,
    db_path: Path | str | None = None,
    now: datetime | None = None,
) -> Path:
    """Cria uma cópia consistente do banco e devolve o caminho do arquivo."""
    source = Path(db_path) if db_path else sqlite_path_from_url()
    if not source.exists():
        raise FileNotFoundError(f"Banco de dados não encontrado: {source}")
    dest_dir = Path(dest_dir) if dest_dir else config.BACKUP_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    dest = dest_dir / f"legal-monitor-backup-{stamp}.db"
    counter = 1
    while dest.exists():  # dois backups no mesmo segundo não se sobrescrevem
        counter += 1
        dest = dest_dir / f"legal-monitor-backup-{stamp}-{counter}.db"

    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()

    if not _integrity_ok(dest):
        dest.unlink(missing_ok=True)
        raise RuntimeError("O backup foi criado mas falhou na conferência de integridade e foi descartado.")
    return dest


def list_backups(dest_dir: Path | str | None = None) -> list[Path]:
    dest_dir = Path(dest_dir) if dest_dir else config.BACKUP_DIR
    if not dest_dir.exists():
        return []
    return sorted(dest_dir.glob("legal-monitor-backup-*.db"),
                  key=lambda p: p.stat().st_mtime, reverse=True)


def validate_backup(path: Path | str) -> None:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {path}")
    if not _integrity_ok(path):
        raise ValueError("O arquivo não é um banco SQLite íntegro; restauração cancelada.")
    missing = _EXPECTED_TABLES - _tables(path)
    if missing:
        raise ValueError(
            "O arquivo não parece um backup do Legal Monitor "
            f"(faltam as tabelas: {', '.join(sorted(missing))}); restauração cancelada."
        )


def restore_backup(
    backup_path: Path | str,
    *,
    db_path: Path | str | None = None,
    safety_dir: Path | str | None = None,
) -> Path | None:
    """Substitui o banco atual pelo backup, após validar.

    Antes de trocar, guarda uma cópia de segurança do banco atual (devolvida
    no retorno) para permitir voltar atrás. Pare o sistema antes de restaurar
    pela linha de comando, para ninguém estar escrevendo no banco na hora.
    """
    backup_path = Path(backup_path)
    validate_backup(backup_path)
    target = Path(db_path) if db_path else sqlite_path_from_url()
    target.parent.mkdir(parents=True, exist_ok=True)

    safety_copy: Path | None = None
    if target.exists():
        safety_copy = create_backup(safety_dir or config.BACKUP_DIR, db_path=target)

    # Copia via API de backup também na restauração (arquivo consistente).
    src = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()

    if not _integrity_ok(target):
        if safety_copy is not None:
            shutil.copyfile(safety_copy, target)
        raise RuntimeError("A restauração falhou na conferência; o banco anterior foi mantido.")
    return safety_copy
