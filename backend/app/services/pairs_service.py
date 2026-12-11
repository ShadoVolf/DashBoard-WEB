"""Сервис подбора пар резонаторов — порт Resonator_Pairs (issue #17).

Алгоритм form_pairs — точный порт mathEngine.ts formPairs из dasboard_ts
(эталонная сверка в tests/test_pairs.py через node-генератор reference):
матрица кандидатов |s1|×|s2|, критерии |(F1−F2) − targetΔF| ≤ maxPpm и
|R1−R2| ≤ maxOhm, score = (absDev/maxPpm + dr/maxOhm) / nMetrics,
режимы min_diff (сортировка по score) и max_count (порядок матрицы),
жадный разбор с уникальностью обеих сторон и лимитом maxPairs.

Пул: resonator_pairs_pool (DDL Resonator_Pairs/Pairs_DDL.py); добавление
замера идемпотентно (DELETE по measure_id → INSERT), сохранение пар помечает
пул used и пишет resonator_pairs + журнал resonator_pairs_log.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from ..models import Psidata, PsiMeasureId, ResonatorPairs, ResonatorPairsLog, ResonatorPairsPool

ALGO_MIN_DIFF = "min_diff"
ALGO_MAX_COUNT = "max_count"
ALGORITHMS = (ALGO_MIN_DIFF, ALGO_MAX_COUNT)


def form_pairs(
    pool: list[dict],
    spec1: str,
    spec2: str,
    use_f: bool = True,
    use_r: bool = False,
    max_ppm: float = 0.5,
    max_ohm: float = 5.0,
    max_pairs: int = 100,
    target_delta_f: float = 0.0,
    algorithm: str = ALGO_MAX_COUNT,
) -> dict:
    """Точный порт mathEngine.ts formPairs: {'pairs': [...], 'stats': {...}}.

    pool — список {id, measureId, nNormalized, spc, msk, fValue, rValue, status}.
    """
    stats = {
        "poolTotal": len(pool),
        "poolFree": 0,
        "spec1Count": 0,
        "spec2Count": 0,
        "rejectedFNan": 0,
        "rejectedFPpm": 0,
        "rejectedRNan": 0,
        "rejectedROhm": 0,
        "candidates": 0,
        "selected": 0,
        "error": None,
    }

    free_pool = [p for p in pool if p.get("status") == "free"]
    stats["poolFree"] = len(free_pool)
    if not free_pool:
        stats["error"] = "Нет свободных резонаторов в пуле"
        return {"pairs": [], "stats": stats}

    s1 = [p for p in free_pool if p.get("spc") == spec1]
    s2 = [p for p in free_pool if p.get("spc") == spec2]
    stats["spec1Count"] = len(s1)
    stats["spec2Count"] = len(s2)

    if not s1:
        stats["error"] = f'В пуле нет свободных резонаторов spec1="{spec1}"'
        return {"pairs": [], "stats": stats}
    if not s2:
        stats["error"] = f'В пуле нет свободных резонаторов spec2="{spec2}"'
        return {"pairs": [], "stats": stats}

    candidates: list[dict] = []
    for i, row1 in enumerate(s1):
        for j, row2 in enumerate(s2):
            if row1.get("id") == row2.get("id"):  # защита от самопарования spec1 == spec2
                continue
            f1 = row1.get("fValue")
            f2 = row2.get("fValue")
            r1 = row1.get("rValue")
            r2 = row2.get("rValue")

            signed_diff = (f1 - f2) if (f1 is not None and f2 is not None) else float("nan")
            dev = signed_diff - target_delta_f
            abs_dev = abs(dev)
            dr = abs(r1 - r2) if (r1 is not None and r2 is not None) else float("nan")

            valid = True
            if use_f:
                if not _isfinite(abs_dev):
                    stats["rejectedFNan"] += 1
                    valid = False
                elif abs_dev > max_ppm:
                    stats["rejectedFPpm"] += 1
                    valid = False
            if valid and use_r:
                if not _isfinite(dr):
                    stats["rejectedRNan"] += 1
                    valid = False
                elif dr > max_ohm:
                    stats["rejectedROhm"] += 1
                    valid = False
            if not valid:
                continue

            score = 0.0
            n_metrics = 0
            if use_f and max_ppm > 0:
                score += abs_dev / max_ppm
                n_metrics += 1
            if use_r and max_ohm > 0:
                score += dr / max_ohm
                n_metrics += 1
            if n_metrics > 0:
                score /= n_metrics

            candidates.append(
                {"i": i, "j": j, "score": score, "signedDiff": signed_diff, "dev": dev, "dr": dr}
            )

    stats["candidates"] = len(candidates)
    if not candidates:
        stats["error"] = (
            f"Ни одна пара не прошла фильтр (F-откл.>{max_ppm}={stats['rejectedFPpm']}, "
            f"R>{max_ohm}={stats['rejectedROhm']})"
        )
        return {"pairs": [], "stats": stats}

    if algorithm == ALGO_MIN_DIFF:
        candidates.sort(key=lambda c: c["score"])
    else:
        candidates.sort(key=lambda c: (c["i"], c["j"]))

    used_i: set[int] = set()
    used_j: set[int] = set()
    used_ids: set = set()
    pairs: list[dict] = []

    for c in candidates:
        if c["i"] in used_i or c["j"] in used_j:
            continue
        row1 = s1[c["i"]]
        row2 = s2[c["j"]]
        if row1.get("id") in used_ids or row2.get("id") in used_ids:
            continue

        used_i.add(c["i"])
        used_j.add(c["j"])
        used_ids.add(row1.get("id"))
        used_ids.add(row2.get("id"))

        f2_value = row2.get("fValue") if row2.get("rValue") is not None else 0
        signed = c["signedDiff"]
        pairs.append(
            {
                "poolId1": row1.get("id"),
                "poolId2": row2.get("id"),
                "measureId1": row1.get("measureId"),
                "measureId2": row2.get("measureId"),
                "n1": row1.get("nNormalized"),
                "n2": row2.get("nNormalized"),
                "spc1": row1.get("spc"),
                "spc2": row2.get("spc"),
                "msk1": row1.get("msk"),
                "msk2": row2.get("msk"),
                "f1": _num_or_none(row1.get("fValue")),
                "f2": _num_or_none(f2_value),
                "r1": _num_or_none(row1.get("rValue")),
                "r2": _num_or_none(row2.get("rValue")),
                "signedDeltaF": _num_or_none(signed),
                "deltaF": _num_or_none(abs(signed) if signed is not None else None),
                "devFromTarget": _num_or_none(c["dev"]),
                "deltaR": _num_or_none(c["dr"]),
            }
        )
        if len(pairs) >= max_pairs:
            break

    stats["selected"] = len(pairs)
    return {"pairs": pairs, "stats": stats}


def _isfinite(value: float) -> bool:
    try:
        return value == value and value not in (float("inf"), float("-inf"))
    except TypeError:
        return False


def _num_or_none(value) -> float | None:
    """Число → float; NaN/Inf/None → None (JSON не умеет NaN, как и JSON.stringify JS)."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if (f == f and f not in (float("inf"), float("-inf"))) else None


def _pool_item(row: ResonatorPairsPool) -> dict:
    return {
        "id": row.id,
        "measureId": row.measure_id,
        "nNormalized": row.n_normalized,
        "spc": row.spc,
        "msk": row.msk,
        "fValue": row.f_value,
        "rValue": row.r_value,
        "status": row.status,
        "pairId": row.pair_id,
        "addedAt": row.added_at.isoformat(sep=" ") if row.added_at else "",
    }


def load_pool(session: Session, only_free: bool = False) -> dict:
    """Пул резонаторов (как load_pool Pairs_Data.py: ORDER BY spc, msk, n_normalized)."""
    q = session.query(ResonatorPairsPool).order_by(
        ResonatorPairsPool.spc, ResonatorPairsPool.msk, ResonatorPairsPool.n_normalized
    )
    if only_free:
        q = q.filter(ResonatorPairsPool.status == "free")
    items = [_pool_item(r) for r in q.all()]
    return {"count": len(items), "pool": items}


def add_measure_to_pool(session: Session, measure_id: int, user: str = "") -> dict:
    """Добавление замера в пул — идемпотентно (порт add_measurement_to_pool Pairs_Data.py)."""
    rows = (
        session.query(Psidata, PsiMeasureId)
        .join(PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id)
        .filter(Psidata.measure_id == measure_id)
        .all()
    )
    if not rows:
        raise ValueError(f"Замер measure_id={measure_id} не найден")

    session.query(ResonatorPairsPool).filter(
        ResonatorPairsPool.measure_id == measure_id
    ).delete()
    added = 0
    for row, _measure in rows:
        if not (row.n or "").strip():
            continue
        session.add(
            ResonatorPairsPool(
                measure_id=measure_id,
                spc=row.spc or "",
                msk=row.msk or "",
                n_normalized=(row.n or "").upper().strip(),
                position=str(row.id),
                f_value=row.f,
                r_value=row.r,
                status="free",
            )
        )
        added += 1
    _log(session, "pool_add", f"measure_id={measure_id}, rows={added}", user)
    session.commit()
    return {"measureId": measure_id, "added": added}


def add_by_filters_to_pool(
    session: Session, spc: str | None = None, msk: str | None = None, user: str = ""
) -> dict:
    """Добавление в пул всех замеров, попадающих под фильтры спецификация/МСК."""
    q = session.query(Psidata.measure_id).distinct()
    if spc and spc != "Все":
        q = q.filter(Psidata.spc == spc)
    if msk and msk != "Все":
        q = q.filter(Psidata.msk == msk)
    measure_ids = [r[0] for r in q.all() if r[0]]
    added = 0
    for mid in measure_ids:
        added += add_measure_to_pool(session, mid, user)["added"]
    return {"measures": len(measure_ids), "added": added}


def clear_pool(session: Session, user: str = "") -> dict:
    """Очистка пула — только свободные записи (порт clear_pool)."""
    deleted = (
        session.query(ResonatorPairsPool)
        .filter(ResonatorPairsPool.status == "free")
        .delete()
    )
    _log(session, "pool_clear", f"deleted={deleted}", user)
    session.commit()
    return {"deleted": deleted}


def remove_from_pool(session: Session, ids: list[int], user: str = "") -> dict:
    """Удаление записей пула по id (порт remove_from_pool)."""
    ids = [int(i) for i in ids if str(i).strip().isdigit()]
    deleted = session.query(ResonatorPairsPool).filter(ResonatorPairsPool.id.in_(ids)).delete()
    _log(session, "pool_remove", f"ids={ids}, deleted={deleted}", user)
    session.commit()
    return {"deleted": deleted}


def reset_used_in_pool(session: Session, user: str = "") -> dict:
    """Возврат used → free (порт reset_used_in_pool)."""
    updated = (
        session.query(ResonatorPairsPool)
        .filter(ResonatorPairsPool.status == "used")
        .update({"status": "free", "pair_id": None}, synchronize_session=False)
    )
    _log(session, "pool_reset_used", f"reset={updated}", user)
    session.commit()
    return {"reset": updated}


def save_pairs(session: Session, pairs: list[dict], user: str = "", notes: str = "") -> dict:
    """Сохранение выбранных пар: INSERT в resonator_pairs + пул → used (порт save_pairs_to_db)."""
    if not pairs:
        raise ValueError("Не выбраны пары для сохранения")
    pool_by_id = {
        row.id: row for row in session.query(ResonatorPairsPool).all()
    }
    saved = 0
    for p in pairs:
        pid1, pid2 = p.get("poolId1"), p.get("poolId2")
        row1, row2 = pool_by_id.get(pid1), pool_by_id.get(pid2)
        if row1 is None or row2 is None:
            raise ValueError(f"Резонаторы пула не найдены: {pid1}, {pid2}")
        if row1.status != "free" or row2.status != "free":
            raise ValueError(f"Резонаторы уже использованы: {row1.n_normalized}, {row2.n_normalized}")
        pair = ResonatorPairs(
            measure_id_1=row1.measure_id,
            measure_id_2=row2.measure_id,
            n_1=row1.n_normalized,
            n_2=row2.n_normalized,
            spc_1=row1.spc,
            spc_2=row2.spc,
            msk_1=row1.msk,
            msk_2=row2.msk,
            f_1=row1.f_value,
            f_2=row2.f_value,
            delta_f=p.get("deltaF", abs(row1.f_value - row2.f_value)),
            delta_r=p.get("deltaR", abs(row1.r_value - row2.r_value)),
            created_by=user,
            notes=notes or "",
        )
        session.add(pair)
        session.flush()
        row1.status = "used"
        row1.pair_id = pair.id
        row2.status = "used"
        row2.pair_id = pair.id
        saved += 1
    _log(session, "pairs_save", f"saved={saved}", user)
    session.commit()
    return {"saved": saved}


def saved_pairs(
    session: Session, limit: int = 100, date_from: str | None = None, date_to: str | None = None
) -> dict:
    """Сохранённые пары из БД (порт load_pairs_from_db)."""
    q = session.query(ResonatorPairs).order_by(ResonatorPairs.id.desc())
    if date_from:
        q = q.filter(ResonatorPairs.created_at >= datetime.fromisoformat(f"{date_from} 00:00:00"))
    if date_to:
        q = q.filter(ResonatorPairs.created_at <= datetime.fromisoformat(f"{date_to} 23:59:59"))
    rows = q.limit(min(int(limit), 500)).all()
    items = []
    for p in rows:
        items.append(
            {
                "id": p.id,
                "measureId1": p.measure_id_1,
                "measureId2": p.measure_id_2,
                "n1": p.n_1,
                "n2": p.n_2,
                "spc1": p.spc_1,
                "spc2": p.spc_2,
                "msk1": p.msk_1,
                "msk2": p.msk_2,
                "f1": p.f_1,
                "f2": p.f_2,
                "r1": None,  # в DDL resonator_pairs колонок R нет (только delta_r)
                "r2": None,
                "signedDeltaF": (p.f_1 - p.f_2),
                "deltaF": p.delta_f,
                "deltaR": p.delta_r,
                "createdAt": p.created_at.isoformat(sep=" ") if p.created_at else "",
                "createdBy": p.created_by,
                "notes": p.notes,
            }
        )
    return {"count": len(items), "pairs": items}


def _log(session: Session, operation: str, details: str, user: str = "") -> None:
    session.add(ResonatorPairsLog(operation=operation, details=details, created_by=user or ""))


__all__ = [
    "ALGORITHMS",
    "ALGO_MAX_COUNT",
    "ALGO_MIN_DIFF",
    "add_by_filters_to_pool",
    "add_measure_to_pool",
    "clear_pool",
    "form_pairs",
    "load_pool",
    "remove_from_pool",
    "reset_used_in_pool",
    "save_pairs",
    "saved_pairs",
]
