#!/usr/bin/env python3
"""
GigaListBS.xlsx → data/dictionaries/*.json

Учитывает реальные особенности таблицы:
  • разный регистр и синонимы шапок («Русский перевод» / «Русский Перевод» / «Русское название»)
  • строки-примечания и повторные шапки ВНУТРИ данных
  • лист «Рецепты» неполный → имена берутся объединением всех четырёх листов
  • NPC: крестьяне переименовываются по гайду, Fuza добавляется
  • Питомцы: строка с «???» отбрасывается
  • Мобы: номера с пропусками сохраняются как есть

НЕ трогает: colors_text.json, ui_ids.json, sprites.json (этих листов в xlsx нет).
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    sys.exit("Нужен openpyxl:  sudo pacman -S python-openpyxl   либо   pip install openpyxl")

# ─────────────────────────── нормализация ───────────────────────────

INVISIBLE = "\u00a0\u200b\u200c\u200d\ufeff\u3164"


def norm(v):
    if v is None:
        return ""
    s = str(v)
    for ch in INVISIBLE:
        s = s.replace(ch, " ")
    return re.sub(r"\s+", " ", s).strip()


def key(v):
    return norm(v).casefold().replace("ё", "е")


SYN = {
    "русский перевод": "ru",
    "русское название": "ru",
    "системное имя": "name",
    "системное название": "name",
    "внутренний номер": "id",
    "номер": "id",
    "блокировка": "lock",
    "скрыт в креативе": "hidden",
    "время (минуты)": "minutes",
    "цена пропуска в диамантах": "skip_price",
}

HEADER_WORDS = set(SYN.keys())

NPC_RENAME = {"PeasantMale": "MalePeasant", "PeasantFemale": "FemalePeasant"}
NPC_ADD = [("Фуза", "Fuza")]

RU = "Русский перевод"
NAME = "Системное имя"
NUM = "Номер"
TABLE = "Верстак"
TABLES = "Верстаки"


# ─────────────────────────── чтение листа ───────────────────────────

def read_sheet(ws):
    """Возвращает dict с индексом колонок и строками ниже шапки."""
    grid = [[norm(c) for c in row] for row in ws.iter_rows(values_only=True)]

    header_at, canon = None, None
    for i, row in enumerate(grid[:30]):
        c = [SYN.get(key(x)) for x in row]
        if "name" in c and ("ru" in c or "id" in c):
            header_at, canon = i, c
            break
    if header_at is None:
        return None

    idx = {}
    for i, c in enumerate(canon):
        if c and c not in idx:
            idx[c] = i

    notes, seen_notes = [], set()
    for row in grid[:header_at]:
        for cell in row:
            if len(cell) > 40 and key(cell) not in HEADER_WORDS and cell not in seen_notes:
                seen_notes.add(cell)
                lvl = "warning" if re.search(r"повтор|осторожн|нерабоч", cell, re.I) else "info"
                notes.append({"placement": "top", "level": lvl, "text": cell})

    rows = []
    for n, row in enumerate(grid[header_at + 1:], start=header_at + 2):
        if not any(row):
            continue
        rec = {c: (row[i] if i < len(row) else "") for c, i in idx.items()}
        rows.append((n, rec))

    return {"idx": idx, "rows": rows, "notes": notes, "notes_texts": seen_notes}


def junk_reason(rec, notes_texts):
    n = rec.get("name", "")
    ru = rec.get("ru", "")
    if not n:
        return "пустое имя"
    if key(n) in HEADER_WORDS:
        return "повтор шапки"
    if "---" in n or n.startswith("|"):
        return "разделитель"
    if n in notes_texts:
        return "текст примечания"
    if n == ru:
        return "заголовок блока"
    if len(n) > 120:
        return "аномально длинное имя"
    if ru == "???":
        return "заглушка «???»"
    return None


def collect(sheet, report, rename=None, keep=None):
    """Прогоняет лист через фильтр мусора и дедуп по name."""
    out, seen, skips = [], {}, {}
    if sheet is None:
        return out, skips
    for line, rec in sheet["rows"]:
        why = junk_reason(rec, sheet["notes_texts"])
        if why:
            skips[why] = skips.get(why, 0) + 1
            continue
        name = rec["name"]
        if rename and name in rename:
            name = rename[name]
        if keep and not keep(rec):
            skips["отфильтровано"] = skips.get("отфильтровано", 0) + 1
            continue
        if name in seen:
            prev = seen[name]
            if prev.get("ru") != rec.get("ru"):
                report.setdefault("конфликты перевода", []).append(
                    {"name": name, "оставлено": prev.get("ru"), "отброшено": rec.get("ru"), "строка": line}
                )
            skips["дубликат"] = skips.get("дубликат", 0) + 1
            continue
        row = dict(rec)
        row["name"] = name
        seen[name] = row
        out.append(row)
    return out, skips


# ─────────────────────────── формат вывода ───────────────────────────

def table(title, columns, rows, notes=None):
    return {"title": title, "notes": notes or [], "columns": columns, "rows": rows}


def named(rows, title, notes=None, extra=None):
    cols = [RU, NAME] + (extra or [])
    return table(title, cols, [{RU: r.get("ru", ""), NAME: r["name"],
                                **{c: r.get(k, "") for c, k in (extra_map(extra) or {}).items()}}
                               for r in rows], notes)


def extra_map(extra):
    return {TABLE: "table", TABLES: "tables"} if extra else {}


def write(path, obj, dry):
    txt = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
    if dry:
        print(f"  [dry-run] {path}  ({len(obj['rows'])} строк)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(txt, encoding="utf-8")
    tmp.replace(path)
    print(f"  ✓ {path}  ({len(obj['rows'])} строк)")


# ─────────────────────────── цвета (опционально) ───────────────────────────

def colors_from_md(md_path):
    rows = []
    for line in Path(md_path).read_text(encoding="utf-8").splitlines():
        p = line.strip().split(";")
        if len(p) == 7 and p[0].isdigit():
            rows.append({"data": int(p[0]), "hex": p[5].strip().upper(),
                         "r": int(p[2]), "y": int(p[3]), "b": int(p[4])})
    rows.sort(key=lambda r: r["data"])
    return table("Цвета data (RYB, 0..63)", ["data", "hex", "r", "y", "b"], rows,
                 [{"placement": "top", "level": "info",
                   "text": "Таблица — источник истины; битовая формула из colors.md только справочно."}])


# ─────────────────────────── main ───────────────────────────

def main():
    ap = argparse.ArgumentParser(description="GigaListBS.xlsx → табличные JSON-словари")
    ap.add_argument("xlsx", nargs="?", help="путь к GigaListBS*.xlsx")
    ap.add_argument("--out", default="data/dictionaries", help="каталог назначения")
    ap.add_argument("--dry-run", action="store_true", help="ничего не писать, только отчёт")
    ap.add_argument("--with-achievements", action="store_true", help="выгрузить и Достижения (тегами не используются)")
    ap.add_argument("--colors", metavar="colors.md", help="дополнительно собрать spawner_colors.json")
    ap.add_argument("--report", help="сохранить отчёт в JSON")
    a = ap.parse_args()

    src = Path(a.xlsx) if a.xlsx else next(iter(sorted(Path(".").glob("GigaListBS*.xlsx"))), None)
    if not src or not src.exists():
        sys.exit("Не найден GigaListBS*.xlsx — укажи путь явно.")

    out = Path(a.out)
    wb = load_workbook(src, data_only=True, read_only=True)
    report = {"источник": str(src), "листы": {}}

    sheets = {}
    for ws in wb.worksheets:
        t = key(ws.title)
        if "мобы" in t:
            k = "mobs"
        elif "npc" in t:
            k = "npcs"
        elif "питомц" in t:
            k = "pets"
        elif "достижени" in t:
            k = "achievements"
        elif "рецепт" in t and "верстак" in t:
            k = "recipes_table"
        elif "рецепт" in t and "печь" in t:
            k = "recipes_furnace"
        elif "рецепт" in t and "котел" in t:
            k = "recipes_cauldron"
        elif "рецепт" in t:
            k = "recipes_all"
        elif "предмет" in t:
            k = "items"
        else:
            continue
        sheets[k] = read_sheet(ws)
        report["листы"][ws.title] = k

    print(f"Источник: {src}")
    print(f"Распознано листов: {', '.join(sheets) or 'ни одного'}\n")

    # ── предметы ──
    items, sk = collect(sheets.get("items"), report)
    write(out / "items.json", named(items, "Предметы", sheets["items"]["notes"] if sheets.get("items") else None), a.dry_run)
    report["items"] = {"итого": len(items), "пропущено": sk}

    # ── мобы ──
    mobs, sk = collect(sheets.get("mobs"), report)
    for m in mobs:
        try:
            m["id"] = int(m.get("id", ""))
        except ValueError:
            m["id"] = None
    bad = [m["name"] for m in mobs if m["id"] is None]
    if bad:
        report.setdefault("мобы без номера", []).extend(bad)
    mobs = [m for m in mobs if m["id"] is not None]
    mobs.sort(key=lambda m: m["id"])
    ids = {m["id"] for m in mobs}
    gaps = [i for i in range(max(ids) + 1) if i not in ids] if ids else []
    report["mobs"] = {"итого": len(mobs), "пропущено": sk, "пропуски номеров": gaps}
    write(out / "mobs.json",
          table("Мобы", [NUM, RU, NAME],
                [{NUM: m["id"], RU: m.get("ru", ""), NAME: m["name"]} for m in mobs],
                [{"placement": "top", "level": "info",
                  "text": "Номер нужен для спавнеров: моб задаётся цифрой в поле data."}]),
          a.dry_run)

    # ── NPC (гайд авторитетнее листа) ──
    npcs, sk = collect(sheets.get("npcs"), report, rename=NPC_RENAME)
    have = {n["name"] for n in npcs}
    added = []
    for ru, nm in NPC_ADD:
        if nm not in have:
            npcs.append({"ru": ru, "name": nm})
            added.append(nm)
    report["npcs"] = {"итого": len(npcs), "пропущено": sk,
                      "переименовано": NPC_RENAME, "добавлено": added}
    write(out / "npcs.json",
          named(npcs, "Квестовые NPC",
                [{"placement": "top", "level": "info",
                  "text": "Имена крестьян по гайду (MalePeasant/FemalePeasant); лист NPC в xlsx устарел. Fuza добавлен."}]),
          a.dry_run)

    # ── питомцы ──
    pets, sk = collect(sheets.get("pets"), report)
    report["pets"] = {"итого": len(pets), "пропущено": sk}
    write(out / "pets.json", named(pets, "Питомцы"), a.dry_run)

    # ── рецепты: объединение всех листов ──
    per_table = {}
    for kind, tbl in (("recipes_table", "Table"), ("recipes_furnace", "Furnace"), ("recipes_cauldron", "Cauldron")):
        rows, sk = collect(sheets.get(kind), report)
        for r in rows:
            r["table"] = tbl
        per_table[tbl] = rows
        report[kind] = {"итого": len(rows), "пропущено": sk}
        write(out / f"{kind}.json",
              named(rows, f"Рецепты — {tbl}", None, extra=[TABLE]),
              a.dry_run)

    all_rows, sk_all = collect(sheets.get("recipes_all"), report)
    union = {}
    for r in all_rows:
        union[r["name"]] = {"ru": r.get("ru", ""), "name": r["name"], "tables": set()}
    only_per_table = []
    for tbl, rows in per_table.items():
        for r in rows:
            if r["name"] not in union:
                union[r["name"]] = {"ru": r.get("ru", ""), "name": r["name"], "tables": set()}
                only_per_table.append({"name": r["name"], "верстак": tbl})
            union[r["name"]]["tables"].add(tbl)

    merged = sorted(union.values(), key=lambda r: (r["ru"], r["name"]))
    for r in merged:
        r["tables"] = ",".join(sorted(r["tables"]))
    report["recipes_all"] = {
        "итого": len(merged), "пропущено": sk_all,
        "только в листах по верстакам": only_per_table,
        "лист «Рецепты» неполон": bool(only_per_table),
        "Player": "листа нет — пара name+type для type=\"Player\" не проверяется",
    }
    write(out / "recipes_all.json",
          named(merged, "Рецепты (все)",
                [{"placement": "top", "level": "warning",
                  "text": "Объединение всех листов: лист «Рецепты» неполон. Верстаки — известные типы; для Player списка нет."}],
                extra=[TABLES]),
          a.dry_run)

    # ── достижения (по умолчанию не нужны) ──
    if a.with_achievements:
        ach, sk = collect(sheets.get("achievements"), report)
        report["achievements"] = {"итого": len(ach), "пропущено": sk}
        write(out / "achievements.json", named(ach, "Достижения"), a.dry_run)

    # ── цвета из colors.md ──
    if a.colors:
        c = colors_from_md(a.colors)
        report["spawner_colors"] = {"итого": len(c["rows"])}
        write(out / "spawner_colors.json", c, a.dry_run)

    # ── отчёт ──
    print("\n── Отчёт ──")
    for k in ("items", "mobs", "npcs", "pets", "recipes_table", "recipes_furnace", "recipes_cauldron", "recipes_all"):
        if k in report:
            r = report[k]
            print(f"{k:18} итог={r['итого']:<5} пропущено={r.get('пропущено', {})}")
    if report["mobs"].get("пропуски номеров"):
        print(f"мобы: пропуски номеров → {report['mobs']['пропуски номеров']}")
    if report.get("конфликты перевода"):
        print(f"конфликты перевода: {len(report['конфликты перевода'])} (оставлен первый вариант)")
    opt = report["recipes_all"]["только в листах по верстакам"]
    if opt:
        print(f"«Рецепты» неполон: {len(opt)} имён есть только в листах по верстакам, например "
              + ", ".join(x["name"] for x in opt[:6]))
    print("Player: листа нет → пара name+type для Player не проверяется (info, не ошибка)")
    print("\nНе тронуты (листов нет в xlsx): colors_text.json, ui_ids.json, sprites.json")

    if a.report:
        Path(a.report).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Отчёт сохранён: {a.report}")


if __name__ == "__main__":
    main()