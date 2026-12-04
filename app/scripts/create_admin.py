"""CLI-скрипт для безопасного создания или повышения пользователя до роли администратора.

Пример запуска в Docker:
    docker compose exec web python -m app.scripts.create_admin \
        --email admin@university.edu \
        --name "Нурлан Омаров" \
        --password "SecurePassword123!"
"""

import argparse
import sys

from sqlalchemy import select

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.models import Role, User
from app.services.seed import ensure_base_reference_data


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Создание администратора или назначение роли admin существующему пользователю."
    )
    parser.add_argument("--email", required=True, help="Электронная почта администратора")
    parser.add_argument("--name", default="Администратор Системы", help="Имя и фамилия")
    parser.add_argument("--password", required=True, help="Пароль (не менее 8 символов)")
    args = parser.parse_args()

    if len(args.password) < 8:
        print("Ошибка: пароль должен содержать не менее 8 символов.", file=sys.stderr)
        return 1

    email = args.email.strip().lower()
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        ensure_base_reference_data(db)
        admin_role = db.scalar(select(Role).where(Role.code == "admin"))
        if admin_role is None:
            print("Ошибка: роль 'admin' не найдена в базе данных.", file=sys.stderr)
            return 1

        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.role_id = admin_role.id
            user.password_hash = hash_password(args.password)
            db.commit()
            print(f"Пользователь {email} обновлён и получил роль «Администратор».")
            return 0

        new_admin = User(
            full_name=args.name.strip(),
            email=email,
            password_hash=hash_password(args.password),
            role_id=admin_role.id,
        )
        db.add(new_admin)
        db.commit()
        print(f"Администратор {email} успешно создан.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
