"""Dev-сиды измерений: синтетические партии + реальные данные debug_data_before_mask.csv.

Порт dasboard_ts/src/data/mockDatabase.ts:
- buildSeededMeasurements — 10 партий (МСК) по слотам с гауссовыми распределениями
  Fr/R/Q/C0/C1/L1 и синтетическими кривыми ТЧХ (полином A0..A3 + шум + одиночный скачок);
- loadDebugCsvResonators — 48 резонаторов партии «CSV-debug-mask» из реального CSV
  (метрики — из файла, кривые синтезируются из коэффициентов A0..A3).

Случайные числа Python (random.Random) не совпадают с JS-последовательностью
— это dev-сиды, а не эталон; эталонная сверка алгоритмов делается в
tests/test_math_engine.py на общем CSV.
"""

from __future__ import annotations

import csv
import io
import pathlib
import random

from sqlalchemy.orm import Session

from ..models import Psidata, PsidataTemp, PsiMeasureId, Specification
from .measurement_service import SLOT_NAME_BY_ID

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
CSV_PATH = REPO_ROOT / "frontend" / "public" / "assets" / "debug_data_before_mask.csv"

TEMPS = list(range(-60, 90, 5))  # 30 точек, шаг 5 °C

# Партии из buildSeededMeasurements (mockDatabase.ts)
_BATCHES = [
    dict(spc="Etalon", msk="826-88*", date="19.11.2026", measure_id=272909, count=24, slot=5, virtual=False,
         f_mean=0.4, f_std=2.8, r_mean=2.4, r_std=0.65, q_mean=94, c0_mean=5.9, c1_mean=21.4, l_mean=1.06, seed=101),
    dict(spc="Etalon", msk="826-88*", date="18.11.2026", measure_id=272850, count=24, slot=2, virtual=False,
         f_mean=1.9, f_std=3.4, r_mean=2.7, r_std=0.75, q_mean=90, c0_mean=5.88, c1_mean=21.2, l_mean=1.06, seed=102),
    dict(spc="Etalon", msk="826-89*", date="17.11.2026", measure_id=272811, count=20, slot=5, virtual=False,
         f_mean=-0.6, f_std=2.3, r_mean=2.2, r_std=0.52, q_mean=98, c0_mean=5.92, c1_mean=21.5, l_mean=1.05, seed=103),
    dict(spc="ГК-156-П-10М", msk="26-6130*", date="19.11.2026", measure_id=273015, count=28, slot=5, virtual=False,
         f_mean=0.8, f_std=2.6, r_mean=18.2, r_std=4.1, q_mean=112, c0_mean=3.15, c1_mean=12.1, l_mean=22.4, seed=201),
    dict(spc="ГК-156-П-10М", msk="26-6142*", date="16.11.2026", measure_id=272740, count=26, slot=5, virtual=False,
         f_mean=-1.1, f_std=2.9, r_mean=19.6, r_std=4.8, q_mean=108, c0_mean=3.18, c1_mean=12.3, l_mean=22.1, seed=202),
    dict(spc="ГК-156-П-10М", msk="26-6142*", date="15.11.2026", measure_id=272701, count=26, slot=3, virtual=False,
         f_mean=-0.5, f_std=3.2, r_mean=20.1, r_std=5.0, q_mean=106, c0_mean=3.18, c1_mean=12.2, l_mean=22.1, seed=203),
    dict(spc="ГК-156-П-10М", msk="26-6105*", date="11.11.2026", measure_id=272510, count=18, slot=1, virtual=True,
         f_mean=2.4, f_std=3.9, r_mean=22.5, r_std=5.6, q_mean=99, c0_mean=3.12, c1_mean=11.9, l_mean=22.6, seed=204),
    dict(spc="РК-409-20М-А", msk="25-9014*", date="18.11.2026", measure_id=272899, count=22, slot=5, virtual=False,
         f_mean=0.3, f_std=1.7, r_mean=13.4, r_std=2.9, q_mean=128, c0_mean=3.85, c1_mean=15.2, l_mean=4.9, seed=301),
    dict(spc="РК-409-20М-Б", msk="25-8840*", date="17.11.2026", measure_id=272830, count=22, slot=5, virtual=False,
         f_mean=0.1, f_std=1.8, r_mean=13.8, r_std=3.1, q_mean=124, c0_mean=3.82, c1_mean=15.0, l_mean=5.0, seed=302),
    dict(spc="РК-320-РТ-10М", msk="26-7102*", date="14.11.2026", measure_id=272604, count=16, slot=5, virtual=False, archive=True,
         f_mean=0.2, f_std=1.2, r_mean=24.5, r_std=4.5, q_mean=265, c0_mean=4.4, c1_mean=1.45, l_mean=142.0, seed=401),
]


def _gauss(rand: random.Random, mean: float, std: float) -> float:
    return rand.gauss(mean, std)


def _build_temp_curve(
    rand: random.Random,
    a0: float, a1: float, a2: float, a3: float,
    r_base: float, q_base: float, c0_base: float, cq_base: float,
    l_base: float, rb_base: float, has_jump: bool,
) -> list[dict]:
    """Порт buildTempCurve: F(T), FL(T), R(T), Q(T), C0(T), Cq(T), L(T), Rb(T)."""
    jump_idx = 14 + rand.randrange(6) if has_jump else -1
    points = []
    for idx, t in enumerate(TEMPS):
        dt = t - 25
        poly = a0 + a1 * dt + a2 * dt * dt + a3 * dt * dt * dt
        noise = _gauss(rand, 0.0, 0.14)
        jump = (1.85 if rand.random() > 0.5 else -1.75) if idx == jump_idx else 0.0
        f_ppm = poly + noise + jump
        r_ohm = max(0.5, r_base * (1 + 0.0022 * dt + 0.00004 * dt * dt)
                    + (1.2 if idx == jump_idx else 0.0) + _gauss(rand, 0.0, 0.05))
        points.append({
            "temp": t,
            "fPpm": f_ppm,
            "flPpm": f_ppm + 1.45 + _gauss(rand, 0.0, 0.05),
            "rOhm": r_ohm,
            "qK": max(15.0, q_base * (1 - 0.0008 * abs(dt)) + _gauss(rand, 0.0, 1.2)),
            "c0Pf": max(0.5, c0_base + 0.0015 * dt + _gauss(rand, 0.0, 0.01)),
            "cqFf": max(0.5, cq_base + 0.002 * dt + _gauss(rand, 0.0, 0.03)),
            "lMh": max(0.2, l_base + _gauss(rand, 0.0, 0.002)),
            "rbOhm": max(2.0, rb_base + 0.03 * dt + _gauss(rand, 0.0, 0.2)),
        })
    return points


def _status_of(spec: Specification | None, fr: float, r: float, mono: float) -> tuple[str, str | None]:
    """Годен/Брак по нормам спецификации (как в buildSeededMeasurements)."""
    if spec is None:
        return "Годен", None
    norms = spec.norms_dict()
    fr_norm = norms.get("Fr") or {}
    if fr_norm.get("use") and (
        (fr_norm.get("min") is not None and fr < fr_norm["min"])
        or (fr_norm.get("max") is not None and fr > fr_norm["max"])
    ):
        return "Брак", fr_norm.get("code") or None
    r_norm = norms.get("R") or {}
    if r_norm.get("use") and r_norm.get("max") is not None and r > r_norm["max"]:
        return "Брак", r_norm.get("code") or None
    mono_norm = norms.get("Mono") or {}
    if mono_norm.get("use") and mono_norm.get("max") is not None and mono > mono_norm["max"]:
        return "Брак", mono_norm.get("code") or None
    return "Годен", None


def _add_measure(session: Session, measure_id: int, msk: str, date: str, slot_id: int,
                 file_name: str, operator: str, archive: bool) -> PsiMeasureId:
    measure = PsiMeasureId(
        measure_id=measure_id, msk=msk, file=file_name, program_type=SLOT_NAME_BY_ID.get(slot_id, "ПСИ"),
        operator=operator, archive_flag=archive, notes="", make_date=date,
    )
    session.merge(measure)  # merge: повторный запуск сидов не дублирует
    return measure


def seed_synthetic_batches(session: Session) -> int:
    """Синтетические партии (порт buildSeededMeasurements)."""
    specs = {s.name: s for s in session.query(Specification).all()}
    total = 0
    for b in _BATCHES:
        rand = random.Random(b["seed"])
        _add_measure(session, b["measure_id"], b["msk"], b["date"], b["slot"],
                     file_name="seed_synthetic", operator="seed", archive=b.get("archive", False))
        for i in range(b["count"]):
            fr = _gauss(rand, b["f_mean"], b["f_std"])
            r = max(0.5, _gauss(rand, b["r_mean"], b["r_std"]))
            q = max(25.0, _gauss(rand, b["q_mean"], 14.0))
            c0 = max(1.2, _gauss(rand, b["c0_mean"], 0.28))
            c1 = max(0.5, _gauss(rand, b["c1_mean"], 1.1))
            l1 = max(0.5, _gauss(rand, b["l_mean"], 0.05 * b["l_mean"]))
            rb = max(3.0, r * (3.5 + rand.random() * 3.0))
            rc_rb = r / rb
            has_jump = rand.random() < 0.08
            a0, a1 = fr, _gauss(rand, -0.4, 0.04)
            a2, a3 = _gauss(rand, -0.0075, 0.0004), _gauss(rand, 0.000098, 0.000004)
            curve = _build_temp_curve(rand, a0, a1, a2, a3, r, q, c0, c1, l1, rb, has_jump)

            f_vals = [p["fPpm"] for p in curve]
            f_max, f_min = max(f_vals), min(f_vals)
            mono = 1.85 if has_jump else abs(_gauss(rand, 0.32, 0.14))
            mono_t = 20 if has_jump else 25 + round((rand.random() - 0.5) * 40)
            status, defect = _status_of(specs.get(b["spc"]), fr, r, mono)

            session.add(
                Psidata(
                    measure_id=b["measure_id"], n=f"{b['msk'].rstrip('*')}-{i + 1:03d}",
                    msk=b["msk"], spc=b["spc"], date=b["date"], file="seed_synthetic",
                    psi_type="ПСИ", status=status, status2=defect, virtual_data=b["virtual"],
                    f=round(fr, 3), fs_ppm=round(fr - 0.18, 3), fl_ppm=round(fr + 1.45, 3),
                    fmax=round(f_max, 3), fmin=round(f_min, 3), fptp=round(f_max - f_min, 3),
                    slope=round(a1, 4), mono=round(mono, 3), mono_t=mono_t,
                    turn_over=round(25.4 + _gauss(rand, 0.0, 0.8), 2),
                    r=round(r, 3), q=round(q, 1), c0=round(c0, 3), cq=round(c1, 3),
                    l1=round(l1, 4), rb=round(rb, 2), rc_rb=round(rc_rb, 4),
                    extr_1=0.0, extr_2=0.0,
                    spur=round(2.1 + rand.random() * 2.5, 2) if rand.random() < 0.15 else 0.0,
                )
            )
            for p in curve:
                session.add(
                    PsidataTemp(
                        measure_id=b["measure_id"], n=f"{b['msk'].rstrip('*')}-{i + 1:03d}",
                        temp=p["temp"], f=round(p["fPpm"], 3), fl=round(p["flPpm"], 3),
                        r=round(p["rOhm"], 3), q=round(p["qK"], 1), c0=round(p["c0Pf"], 3),
                        cq=round(p["cqFf"], 3), l1=round(p["lMh"], 4), rb=round(p["rbOhm"], 2),
                        file="seed_synthetic",
                    )
                )
            total += 1
    session.commit()
    return total


def seed_csv_resonators(session: Session) -> int:
    """Реальные резонаторы из debug_data_before_mask.csv (партия «CSV-debug-mask»)."""
    if not CSV_PATH.is_file():
        return 0
    measure_id = 272999
    _add_measure(session, measure_id, "CSV-debug-mask", "19.11.2026", 5,
                 file_name="debug_data_before_mask.csv", operator="CSV", archive=False)

    raw = CSV_PATH.read_text(encoding="utf-8")
    reader = csv.reader(io.StringIO(raw))
    rows = list(reader)
    if len(rows) < 2:
        return 0
    headers = [h.strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(headers)}

    def num(cols: list[str], name: str, fallback: float = 0.0) -> float:
        i = idx.get(name)
        if i is None:
            return fallback
        try:
            v = float(cols[i])
        except (ValueError, TypeError, IndexError):
            return fallback
        return v if v == v else fallback  # NaN → fallback

    rand = random.Random(777)
    total = 0
    for cols in rows[1:]:
        if len(cols) < 10:
            continue
        a0 = num(cols, "A0", 12.0)
        a1 = num(cols, "A1", -0.4)
        a2 = num(cols, "A2", -0.0075)
        a3 = num(cols, "A3", 0.000097)
        fr = num(cols, "F", 0.0)
        r = num(cols, "R", 2.5)
        c0 = num(cols, "C0", 5.9)
        c1 = num(cols, "C1", 21.0)
        l1 = num(cols, "L", 1.05)
        q = num(cols, "Q", 90)
        f_max = num(cols, "Fmax", 18.0)
        f_min = num(cols, "Fmin", -18.0)
        fptp = num(cols, "Fptp", f_max - f_min)
        mono = num(cols, "Mono", 0.3)
        mono_t = num(cols, "MonoT", 25.0)
        slope = num(cols, "Slope", -0.58)
        turn_over = num(cols, "TurnOver_1", 25.4)
        rb = num(cols, "Rb", 15.0)
        rc_rb = num(cols, "Rc_Rb", 0.16)
        spur = num(cols, "Spur", 0.0)
        ko = num(cols, "KO", 0.0)
        fs_ppm = num(cols, "Fs_ppm", fr)

        pos = total + 1  # позиция = номер строки (как в mock: li)
        n_raw = f"ET-{pos:03d}"

        # Кривая: полином A0..A3 − A0 + Fr; в точке MonoT — +Mono, иначе гауссов шум (как в mock)
        curve = []
        for t in TEMPS:
            dt = t - 25
            poly = a0 + a1 * dt + a2 * dt * dt + a3 * dt * dt * dt - a0 + fr
            jitter = _gauss(rand, 0.0, 0.08)
            f_val = poly + mono if t == round(mono_t / 5) * 5 else poly + jitter
            curve.append({
                "temp": t,
                "fPpm": round(f_val, 3),
                "flPpm": round(f_val + 1.4, 3),
                "rOhm": round(r * (1 + 0.002 * dt + 0.00003 * dt * dt), 3),
                "qK": round(q * (1 - 0.0006 * abs(dt)), 1),
                "c0Pf": round(c0 + 0.0012 * dt, 3),
                "cqFf": round(c1 + 0.002 * dt, 3),
                "lMh": round(l1, 4),
                "rbOhm": round(rb + 0.02 * dt, 2),
            })

        session.add(
            Psidata(
                measure_id=measure_id, n=n_raw, msk="CSV-debug-mask", spc="Etalon",
                date="19.11.2026", file="debug_data_before_mask.csv", psi_type="ПСИ",
                status="Брак" if ko != 0 else "Годен", status2=None, virtual_data=False,
                ko=ko != 0, ko_f=False,
                f=round(fr, 3), fs_ppm=round(fs_ppm, 3), fl_ppm=round(fr + 1.45, 3),
                fmax=round(f_max, 3), fmin=round(f_min, 3), fptp=round(fptp, 3),
                slope=round(slope, 4), mono=round(mono, 3), mono_t=mono_t,
                turn_over=round(turn_over, 2), r=round(r, 3), q=round(q, 1),
                c0=round(c0, 3), cq=round(c1, 3), l1=round(l1, 4), rb=round(rb, 2),
                rc_rb=round(rc_rb, 4), extr_1=num(cols, "extr_1", 0.0),
                extr_2=num(cols, "extr_2", 0.0), spur=round(spur, 2),
            )
        )
        for p in curve:
            session.add(
                PsidataTemp(
                    measure_id=measure_id, n=n_raw, temp=p["temp"], f=p["fPpm"],
                    fl=p["flPpm"], r=p["rOhm"], q=p["qK"], c0=p["c0Pf"], cq=p["cqFf"],
                    l1=p["lMh"], rb=p["rbOhm"], file="debug_data_before_mask.csv",
                )
            )
        total += 1
    session.commit()
    return total
