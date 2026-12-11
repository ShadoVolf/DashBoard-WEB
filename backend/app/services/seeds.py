"""Dev-сиды: наполнение пустой БД данными из dasboard_ts (mockDatabase.ts).

Используются как dev-сиды согласно PLAN.md («mockDatabase.ts — dev-сиды»).
Пароли пользователей хэшируются bcrypt (пароль по умолчанию: 123).
Справочник spc_map_table заполняется картой параметров норм
(соответствие Fr/Fs/FL/R/C0/C1/L1/Q/Mono/RcRb — см. DashBoard_New spc_map_table).
"""

from __future__ import annotations

import logging

import bcrypt
from sqlalchemy.orm import Session

from ..models import (
    Documentation,
    DocumentationImage,
    Korpus,
    ProfileData,
    Psidata,
    ResonatorType,
    SpcMap,
    Specification,
    TemperatureProfile,
    Tu,
    User,
)

log = logging.getLogger("dashboard.seeds")

# Данные из dasboard_ts/src/data/mockDatabase.ts
_USERS = [
    {"name": "admin", "barCodeData": "10001", "role": "Администратор", "toleranceLevel": "Допуск А (Полный)",
     "fname": "Администратор", "nname": "", "pname": "", "access": 15},
    {"name": "ivanov_av", "barCodeData": "10042", "role": "Инженер-технолог", "toleranceLevel": "Допуск А (Полный)",
     "fname": "Иванов", "nname": "Алексей", "pname": "Викторович", "access": 10},
    {"name": "petrova_es", "barCodeData": "10085", "role": "Оператор ПСИ", "toleranceLevel": "Допуск Б (ПСИ)",
     "fname": "Петрова", "nname": "Елена", "pname": "Сергеевна", "access": 5},
    {"name": "smirnov_dn", "barCodeData": "10112", "role": "Метролог ОТК", "toleranceLevel": "Допуск А (Полный)",
     "fname": "Смирнов", "nname": "Дмитрий", "pname": "Николаевич", "access": 10},
]

_TEMP_PROFILES = [
    ("ПСИ -60..+85 (шаг 5°C)", "Стандартный расширенный профиль ПСИ для АТ/SC-среза", list(range(-60, 90, 5))),
    ("ПСИ -40..+85 (шаг 5°C)", "Промышленный температурный диапазон", list(range(-40, 90, 5))),
    ("ПСИ -10..+70 (шаг 5°C)", "Коммерческий диапазон для генераторных резонаторов", list(range(-10, 75, 5))),
    ("РТ +60..+90 (шаг 2°C)", "Термостатированный профиль (поиск точки экстремума РТ)", list(range(60, 92, 2))),
]

_SPC_MAP = [
    ("Fr", "Частота последовательного резонанса Fr (точность настройки), ppm", "F01", 1),
    ("Fs", "Частота последовательного резонанса Fs, ppm", "F02", 2),
    ("FL", "Частота с нагрузкой FL, ppm", "F03", 3),
    ("R", "Сопротивление резонатора R, Ом", "R01", 4),
    ("C0", "Статическая ёмкость C0, пФ", "C01", 5),
    ("C1", "Динамическая ёмкость C1 (Cq), пФ", "C11", 6),
    ("L1", "Динамическая индуктивность L1, мГн", "L01", 7),
    ("Q", "Добротность Q, тыс.", "Q01", 8),
    ("Mono", "Монотонность ТЧХ Mono, ppm", "M01", 9),
    ("RcRb", "Отношение Rc/Rb", "RB1", 10),
]

_DICTIONARIES = {
    "resonatortype": ["Etalon", "ГК-156-П", "РК-409", "РК-320-РТ"],
    "korpus": ["HC-49U / БМ", "SMD 7050", "HC-49SMD", "ТО-8 / РТ"],
    "tu": ["АДЯИ.433510.001ТУ", "АДЯИ.433512.156ТУ", "АДЯИ.433510.409ТУ", "АДЯИ.433515.320ТУ"],
}

# Спецификации из INITIAL_SPECS (dasboard_ts)
_SPECS = [
    {
        "name": "Etalon", "nameR": "Etalon", "spcCode": "SPC-ET-01", "nominal": "10.000 МГц",
        "nominalHz": 10_000_000, "profile": "ПСИ -60..+85 (шаг 5°C)", "loadType": "Последовательный (Fs)",
        "loadValuePf": 0, "tu": "АДЯИ.433510.001ТУ", "corpus": "HC-49U / БМ", "powerUw": 100,
        "garmonica": 3, "tNastr": 25, "tMinLimit": -60, "tMaxLimit": 85, "polyDegree": 3,
        "norms": {
            "Fr": {"min": -10.0, "max": 10.0, "use": True, "code": "F01"},
            "Fs": {"min": -10.0, "max": 10.0, "use": True, "code": "F02"},
            "FL": {"min": -12.0, "max": 12.0, "use": False, "code": "F03"},
            "R": {"min": 0.5, "max": 5.0, "use": True, "code": "R01"},
            "C0": {"min": 4.5, "max": 6.8, "use": True, "code": "C01"},
            "C1": {"min": 15.0, "max": 26.0, "use": True, "code": "C11"},
            "L1": {"min": 0.8, "max": 1.3, "use": True, "code": "L01"},
            "Q": {"min": 55.0, "max": 160.0, "use": True, "code": "Q01"},
            "Mono": {"min": -1.5, "max": 1.5, "use": True, "code": "M01"},
            "RcRb": {"min": 0.0, "max": 0.35, "use": True, "code": "RB1"},
        },
        "bdSave": True, "printProtocol": True, "printGraph": True, "anomalFilter": True,
        "spurUse": True, "spurMaxDb": 3.0,
    },
    {
        "name": "ГК-156-П-10М", "nameR": "ГК-156-П", "spcCode": "SPC-156-10", "nominal": "10.000 МГц",
        "nominalHz": 10_000_000, "profile": "ПСИ -60..+85 (шаг 5°C)", "loadType": "Нагрузочный (FL)",
        "loadValuePf": 15, "tu": "АДЯИ.433512.156ТУ", "corpus": "SMD 7050", "powerUw": 50,
        "garmonica": 1, "tNastr": 25, "tMinLimit": -60, "tMaxLimit": 85, "polyDegree": 3,
        "norms": {
            "Fr": {"min": -8.0, "max": 8.0, "use": True, "code": "F01"},
            "Fs": {"min": -8.0, "max": 8.0, "use": True, "code": "F02"},
            "FL": {"min": -10.0, "max": 10.0, "use": True, "code": "F03"},
            "R": {"min": 5.0, "max": 35.0, "use": True, "code": "R01"},
            "C0": {"min": 2.0, "max": 4.5, "use": True, "code": "C01"},
            "C1": {"min": 8.0, "max": 16.0, "use": True, "code": "C11"},
            "L1": {"min": 15.0, "max": 32.0, "use": True, "code": "L01"},
            "Q": {"min": 60.0, "max": 180.0, "use": True, "code": "Q01"},
            "Mono": {"min": -1.0, "max": 1.0, "use": True, "code": "M01"},
            "RcRb": {"min": 0.0, "max": 0.4, "use": False, "code": "RB1"},
        },
        "bdSave": True, "printProtocol": True, "printGraph": True, "anomalFilter": True,
        "spurUse": True, "spurMaxDb": 4.5,
    },
    {
        "name": "РК-409-20М-А", "nameR": "РК-409", "spcCode": "SPC-409-20A", "nominal": "20.000 МГц",
        "nominalHz": 20_000_000, "profile": "ПСИ -40..+85 (шаг 5°C)", "loadType": "Нагрузочный (FL)",
        "loadValuePf": 12, "tu": "АДЯИ.433510.409ТУ", "corpus": "HC-49SMD", "powerUw": 100,
        "garmonica": 1, "tNastr": 25, "tMinLimit": -40, "tMaxLimit": 85, "polyDegree": 3,
        "norms": {
            "Fr": {"min": -5.0, "max": 5.0, "use": True, "code": "F01"},
            "Fs": {"min": -5.0, "max": 5.0, "use": True, "code": "F02"},
            "FL": {"min": -6.0, "max": 6.0, "use": True, "code": "F03"},
            "R": {"min": 4.0, "max": 25.0, "use": True, "code": "R01"},
            "C0": {"min": 2.5, "max": 5.2, "use": True, "code": "C01"},
            "C1": {"min": 10.0, "max": 20.0, "use": True, "code": "C11"},
            "L1": {"min": 3.0, "max": 7.5, "use": True, "code": "L01"},
            "Q": {"min": 70.0, "max": 190.0, "use": True, "code": "Q01"},
            "Mono": {"min": -0.8, "max": 0.8, "use": True, "code": "M01"},
            "RcRb": {"min": 0.0, "max": 0.3, "use": True, "code": "RB1"},
        },
        "bdSave": True, "printProtocol": True, "printGraph": False, "anomalFilter": True, "spurUse": False,
    },
    {
        "name": "РК-409-20М-Б", "nameR": "РК-409", "spcCode": "SPC-409-20B", "nominal": "20.000 МГц",
        "nominalHz": 20_000_000, "profile": "ПСИ -40..+85 (шаг 5°C)", "loadType": "Нагрузочный (FL)",
        "loadValuePf": 12, "tu": "АДЯИ.433510.409ТУ", "corpus": "HC-49SMD", "powerUw": 100,
        "garmonica": 1, "tNastr": 25, "tMinLimit": -40, "tMaxLimit": 85, "polyDegree": 3,
        "norms": {
            "Fr": {"min": -5.0, "max": 5.0, "use": True, "code": "F01"},
            "Fs": {"min": -5.0, "max": 5.0, "use": True, "code": "F02"},
            "FL": {"min": -6.0, "max": 6.0, "use": True, "code": "F03"},
            "R": {"min": 4.0, "max": 25.0, "use": True, "code": "R01"},
            "C0": {"min": 2.5, "max": 5.2, "use": True, "code": "C01"},
            "C1": {"min": 10.0, "max": 20.0, "use": True, "code": "C11"},
            "L1": {"min": 3.0, "max": 7.5, "use": True, "code": "L01"},
            "Q": {"min": 70.0, "max": 190.0, "use": True, "code": "Q01"},
            "Mono": {"min": -0.8, "max": 0.8, "use": True, "code": "M01"},
            "RcRb": {"min": 0.0, "max": 0.3, "use": True, "code": "RB1"},
        },
        "bdSave": True, "printProtocol": True, "printGraph": False, "anomalFilter": True, "spurUse": False,
    },
    {
        "name": "РК-320-РТ-10М", "nameR": "РК-320-РТ", "spcCode": "SPC-320-RT", "nominal": "10.000 МГц",
        "nominalHz": 10_000_000, "profile": "РТ +60..+90 (шаг 2°C)", "loadType": "Последовательный (Fs)",
        "loadValuePf": 0, "tu": "АДЯИ.433515.320ТУ", "corpus": "ТО-8 / РТ", "powerUw": 150,
        "garmonica": 3, "tNastr": 75, "tMinLimit": 60, "tMaxLimit": 90, "polyDegree": 3,
        "norms": {
            "Fr": {"min": -4.0, "max": 4.0, "use": True, "code": "F01"},
            "Fs": {"min": -4.0, "max": 4.0, "use": True, "code": "F02"},
            "FL": {"min": -5.0, "max": 5.0, "use": False, "code": "F03"},
            "R": {"min": 10.0, "max": 45.0, "use": True, "code": "R01"},
            "C0": {"min": 3.0, "max": 6.0, "use": True, "code": "C01"},
            "C1": {"min": 0.5, "max": 2.5, "use": True, "code": "C11"},
            "L1": {"min": 80.0, "max": 220.0, "use": True, "code": "L01"},
            "Q": {"min": 120.0, "max": 450.0, "use": True, "code": "Q01"},
            "Mono": {"min": -0.5, "max": 0.5, "use": True, "code": "M01"},
            "RcRb": {"min": 0.0, "max": 0.25, "use": True, "code": "RB1"},
        },
        "bdSave": True, "printProtocol": True, "printGraph": True, "anomalFilter": True,
        "spurUse": True, "spurMaxDb": 2.5,
        "rtParams": {"iMax": 420, "iUst": 145, "uUst1": 12.0, "dfTime1Ppm": 0.08},
    },
]

_DOC_ARTICLES = [
    ("dashboard/overview", "Статистика (DashBoard)", "Обзор и работа со статистикой",
     "Модуль DashBoard предназначен для статистического анализа партий (МСК) по слотам измерений "
     "(Входной контроль, После настройки, После ТЦ, Герметизация, ПСИ).\n\n"
     "Порядок работы:\n"
     "1. В левой панели «Выбор номенклатуры» выберите тип резонатора, номинал или конкретную спецификацию.\n"
     "2. В панели «Выбор МСК» отметьте одну или несколько партий (можно использовать «Последние N»).\n"
     "3. В центральной панели «Фильтр» выберите параметр (Fr, Fs, FL, R, C0, C1, L1, Q) "
     "и сверьтесь с таблицей норм спецификации.\n"
     "4. В правой панели строится график плотности вероятности (KDE по правилу Сильвермана) "
     "с границами допуска.\n"
     "5. Включите «Удалить аномальные» для отсечения выбросов по правилу 1.5×IQR.\n\n"
     "[[img:logo]]"),
    ("graph/overview", "Графики резонаторов", "Анализ ТЧХ и расчёт монотонности",
     "Модуль «Графики резонаторов» строит температурные характеристики F(T), FL(T), R(T), Q(T), "
     "C0(T), Rb(T) и вычисляет МНК-аппроксимацию полиномом 2–5 степени.\n\n"
     "Основные метрики:\n"
     "- Монотонность (Mono): максимальное отклонение измеренных узлов от полинома внутри интервала "
     "[A, B] (по умолчанию граничные точки исключаются).\n"
     "- Скачки (Jump+ / Jump−): перпендикулярное расстояние от точек до кривой P(T): "
     "d = (y − P(x)) / √(1 + P'(x)²).\n"
     "- Экстремумы (Tmax, Tmin): локальные максимумы и минимумы полинома на [A, B].\n\n"
     "Доступна загрузка эталонной выборки из debug_data_before_mask.csv (50 резонаторов)."),
    ("spec_editor/overview", "Редактор спецификаций", "Просмотр и редактирование спецификаций",
     "Редактор спецификаций позволяет управлять таблицей норм и параметров резонаторов.\n\n"
     "Возможности:\n"
     "- Поиск по названию, коду и типу резонатора (с нормализацией имён).\n"
     "- Просмотр и редактирование по вкладкам: Основное, Допуска и нормы, Параметры ТЧХ, "
     "Опции вывода, Журнал.\n"
     "- Создание новой спецификации или клонирование существующей.\n"
     "- Мягкое удаление в корзину и восстановление.\n"
     "- Ведение журнала изменений с фиксацией пользователя и времени."),
    ("pairs/overview", "Формирование пар", "Алгоритм подбора пар резонаторов",
     "Модуль подбора пар сопоставляет свободные резонаторы из пула между двумя спецификациями "
     "(Spec 1 и Spec 2).\n\n"
     "Логика фильтрации:\n"
     "- По частоте: signed_delta = F1 − F2; deviation = signed_delta − target_delta_f. "
     "Пара проходит, если |deviation| ≤ dFmax.\n"
     "- По сопротивлению: |R1 − R2| ≤ dRmax.\n"
     "- Режимы отбора: «min_diff» (минимальное суммарное отклонение по матрице оценок) "
     "или «max_count» (максимальное количество пар)."),
    ("freq/overview", "Установки (Ч3-85/6 и РТ)", "Измерение частоты Ч3-85/6 и стенд РТ",
     "Расчётный движок Ч3-85/6 вычисляет отклонение частоты в ppm от номинала (to_ppm), "
     "локальные невязки относительно полинома (calc_residuals_ppm), монотонность и выбросы выше порога.\n\n"
     "В веб-версии аппаратные драйверы (PyVISA, COM-порты, VNA Обзор-304, релейные модули, "
     "локальная MySQL/MSSQL БД) работают в режиме интерактивной симуляции "
     "с сохранением всех математических алгоритмов обработки."),
    ("assistant/overview", "Ассистент и консоль", "Команды ассистента и журнал операций",
     "Ассистент комплекса отвечает на команды в свободной панели слева.\n\n"
     "Три уровня разбора:\n"
     "1. Навигация: «открой статистику», «открой графики», «пары», «справка», «сводка по базе».\n"
     "2. Точные команды (порт chat_parser.py): «список спецификаций», «спецификация <код>», "
     "«интервалы <спецификация>», «статистика мск 456 [FL]», «протоколы мск 456», "
     "«протокол pdf ID 42», «тчх <номер>».\n"
     "3. Свободные формулировки — через LLM (OpenAI-совместимый API / LM Studio, "
     "настройки LLM_* в .env); без LLM точные команды работают полностью.\n\n"
     "Консоль операций (нижняя панель) показывает журнал сессии: команды, переходы и ошибки "
     "с логином пользователя (серверный журнал /api/assistant/ops-log)."),
]

# Картинка-образец для статьи (BLOB documentation_image, morion_40.png из dasboard_ts)
_DOC_IMAGE_FILE = "morion_40.png"


def _seed_doc_images(session: Session, created_docs: dict[str, int]) -> int:
    """Картинки статей: BLOB + Placeholder (пример для статьи dashboard/overview)."""
    import pathlib

    img_path = pathlib.Path(__file__).resolve().parents[3] / "frontend" / "public" / "assets" / _DOC_IMAGE_FILE
    doc_id = created_docs.get("dashboard/overview")
    if doc_id is None or not img_path.is_file():
        return 0
    if session.query(DocumentationImage).filter(DocumentationImage.doc_id == doc_id).count() > 0:
        return 0
    session.add(
        DocumentationImage(
            doc_id=doc_id,
            placeholder="logo",
            mime_type="image/png",
            data=img_path.read_bytes(),
            caption="Логотип MORION",
        )
    )
    return 1


def seed_if_empty(session: Session) -> dict:
    """Наполнить пустую БД dev-данными. Возвращает счётчики созданного."""
    created = {"users": 0, "profiles": 0, "specs": 0, "dictionaries": 0, "spc_map": 0, "docs": 0}

    if session.query(User).count() == 0:
        password_hash = bcrypt.hashpw(b"123", bcrypt.gensalt(rounds=10)).decode("utf-8")
        for u in _USERS:
            session.add(
                User(
                    name=u["name"], password=password_hash, access=u["access"],
                    fname=u["fname"], pname=u["pname"], nname=u["nname"],
                    bar_code_data=u["barCodeData"], role=u["role"], tolerance=u["toleranceLevel"],
                )
            )
            created["users"] += 1

    if session.query(SpcMap).count() == 0:
        for param, note, code, order_no in _SPC_MAP:
            session.add(
                SpcMap(
                    parameter_name=param, use=f"{param.lower()}_use",
                    max_col=f"{param.lower()}_max", min_col=f"{param.lower()}_min",
                    note=note, code=code, round_digits=1, order_no=order_no,
                )
            )
            created["spc_map"] += 1

    if session.query(ResonatorType).count() == 0:
        for v in _DICTIONARIES["resonatortype"]:
            session.add(ResonatorType(type=v))
            created["dictionaries"] += 1
        for v in _DICTIONARIES["korpus"]:
            session.add(Korpus(korpus=v))
            created["dictionaries"] += 1
        for v in _DICTIONARIES["tu"]:
            session.add(Tu(tu_name=v))
            created["dictionaries"] += 1

    profile_ids: dict[str, int] = {}
    if session.query(TemperatureProfile).count() == 0:
        for name, description, points in _TEMP_PROFILES:
            profile = TemperatureProfile(
                name=name, temperatures=" ".join(str(t) for t in points), code="", interval_name=description
            )
            session.add(profile)
            session.flush()
            profile_ids[name] = profile.id
            for i, t in enumerate(points, start=1):
                session.add(ProfileData(n=i, temperature=float(t), name=name, time=0, profile_index=profile.id))
            created["profiles"] += 1

    if session.query(Specification).count() == 0:
        from . import spec_service

        for data in _SPECS:
            result = spec_service.create_spec(session, data, user_login="seed")
            if result.get("ok"):
                created["specs"] += 1
            else:
                log.warning("Сид спецификации %s не создан: %s", data["name"], result.get("error"))

    if session.query(Documentation).count() == 0:
        doc_ids: dict[str, int] = {}
        for order, (slug, section, title, content) in enumerate(_DOC_ARTICLES, start=1):
            doc = Documentation(section=section, title=title, slug=slug, content=content, sort_order=order)
            session.add(doc)
            session.flush()
            doc_ids[slug] = doc.id
            created["docs"] += 1
        created["doc_images"] = _seed_doc_images(session, doc_ids)

    if session.query(Psidata).count() == 0:
        from . import seed_measurements

        created["synthetic_measurements"] = seed_measurements.seed_synthetic_batches(session)
        created["csv_measurements"] = seed_measurements.seed_csv_resonators(session)

    session.commit()
    log.info("Сиды применены: %s", created)
    return created
