"""ORM-модели: пользователи и справочники.

Сверено с DashBoard_New (таблица `пользователи`, Options.py → БД `coordinator`):
Name, Password, Access, Fname, PName, NName, BarCodeData, eKey, Role, `Допуск`.
Таблица в веб-версии названа ASCII-именем `users`, колонка `Допуск` → `Tolerance`.
"""

from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base


class User(Base):
    """Пользователь комплекса (порт таблицы `пользователи`)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column("Name", String(128), unique=True, index=True)
    # bcrypt-хэш (веб) или plaintext/md5/sha1/sha256-hex (совместимость с DashBoard_New);
    # механику проверки см. services/auth_service._verify_password
    password: Mapped[str] = mapped_column("Password", String(255), default="")
    access: Mapped[int] = mapped_column("Access", Integer, default=0)
    fname: Mapped[str] = mapped_column("Fname", String(128), default="")
    pname: Mapped[str] = mapped_column("PName", String(128), default="")
    nname: Mapped[str] = mapped_column("NName", String(128), default="")
    bar_code_data: Mapped[str] = mapped_column("BarCodeData", String(128), default="", index=True)
    e_key: Mapped[str] = mapped_column("eKey", String(128), default="")
    role: Mapped[str] = mapped_column("Role", String(128), default="")
    tolerance: Mapped[str] = mapped_column("Tolerance", String(128), default="")  # `Допуск`

    def display_name(self) -> str:
        """Фамилия И.О., как в окне пользователя DashBoard_New."""
        f = (self.fname or "").strip()
        n = (self.nname or "").strip()
        p = (self.pname or "").strip()
        parts = [f, (n[:1] + ".") if n else "", (p[:1] + ".") if p else ""]
        return " ".join(x for x in parts if x).strip() or self.name
