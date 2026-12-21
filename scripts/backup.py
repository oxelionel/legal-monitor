"""Backup e restauração do banco pela linha de comando.

Uso (na pasta do projeto, com o ambiente virtual ativo):

    python scripts/backup.py criar            # cria um backup agora
    python scripts/backup.py listar           # mostra os backups guardados
    python scripts/backup.py restaurar backups/legal-monitor-backup-....db

Para restaurar, pare o sistema antes (Ctrl+C no terminal do Streamlit) e
confirme digitando RESTAURAR. Uma cópia de segurança do banco atual é
guardada automaticamente antes da troca.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import backup as backup_service  # noqa: E402


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    try:
        if command == "criar":
            path = backup_service.create_backup()
            print(f"Backup criado e conferido: {path} ({path.stat().st_size / 1024:.0f} KB)")
            print("Guarde uma cópia fora deste computador (nuvem do escritório ou pendrive).")
            return 0
        if command == "listar":
            backups = backup_service.list_backups()
            if not backups:
                print("Nenhum backup encontrado. Crie o primeiro com: python scripts/backup.py criar")
            for path in backups:
                print(f"{path}  ({path.stat().st_size / 1024:.0f} KB)")
            return 0
        if command == "restaurar" and len(argv) > 2:
            target = backup_service.sqlite_path_from_url()
            print(f"Isto vai substituir o banco atual ({target}) pelo backup {argv[2]}.")
            print("Pare o sistema antes de continuar. Uma cópia de segurança do banco")
            print("atual será guardada automaticamente.")
            answer = input("Digite RESTAURAR para confirmar: ").strip()
            if answer != "RESTAURAR":
                print("Restauração cancelada; nada foi alterado.")
                return 1
            safety = backup_service.restore_backup(argv[2])
            print("Banco restaurado e conferido.")
            if safety:
                print(f"Cópia de segurança do banco anterior: {safety}")
            print("Agora pode iniciar o sistema de novo: streamlit run app.py")
            return 0
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Erro: {exc}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
