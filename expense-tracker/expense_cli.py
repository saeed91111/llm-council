#!/usr/bin/env python3
"""حاسبة المصروفات اليومية - نسخة سطر الأوامر.

الاستخدام:
    python expense_cli.py add 25.5 طعام "غداء مع الأصدقاء"
    python expense_cli.py add 10 مواصلات
    python expense_cli.py list [day|week|month|all]
    python expense_cli.py report
    python expense_cli.py delete <id>
    python expense_cli.py budget 100

البيانات تُحفظ في ملف expenses.json بجوار هذا الملف.
"""

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

DATA_FILE = Path(__file__).parent / "expenses.json"


def load_data() -> dict:
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"expenses": [], "budget": 0}


def save_data(data: dict) -> None:
    DATA_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def start_of_week(today: date) -> date:
    # الأسبوع يبدأ يوم السبت
    return today - timedelta(days=(today.weekday() + 2) % 7)


def in_period(date_str: str, period: str) -> bool:
    if period == "all":
        return True
    today = date.today()
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    if period == "day":
        return d == today
    if period == "week":
        return start_of_week(today) <= d <= today
    if period == "month":
        return (d.year, d.month) == (today.year, today.month)
    return False


def cmd_add(args: list[str]) -> None:
    if not args:
        sys.exit("الاستخدام: add <المبلغ> [الفئة] [ملاحظة] [YYYY-MM-DD]")
    try:
        amount = float(args[0])
        if amount <= 0:
            raise ValueError
    except ValueError:
        sys.exit("خطأ: المبلغ يجب أن يكون رقمًا موجبًا")

    category = args[1] if len(args) > 1 else "أخرى"
    note = args[2] if len(args) > 2 else ""
    expense_date = args[3] if len(args) > 3 else date.today().isoformat()
    try:
        datetime.strptime(expense_date, "%Y-%m-%d")
    except ValueError:
        sys.exit("خطأ: صيغة التاريخ يجب أن تكون YYYY-MM-DD")

    data = load_data()
    new_id = max((e["id"] for e in data["expenses"]), default=0) + 1
    data["expenses"].append(
        {
            "id": new_id,
            "amount": amount,
            "category": category,
            "note": note,
            "date": expense_date,
        }
    )
    save_data(data)
    print(f"✅ أُضيف المصروف #{new_id}: {amount:g} ({category})")

    budget = data.get("budget", 0)
    if budget > 0:
        today_total = sum(
            e["amount"] for e in data["expenses"] if in_period(e["date"], "day")
        )
        if today_total > budget:
            print(f"⚠️  تحذير: تجاوزت ميزانيتك اليومية ({today_total:g} من {budget:g})")


def cmd_list(args: list[str]) -> None:
    period = args[0] if args else "day"
    if period not in ("day", "week", "month", "all"):
        sys.exit("الفترة يجب أن تكون: day أو week أو month أو all")

    data = load_data()
    rows = sorted(
        (e for e in data["expenses"] if in_period(e["date"], period)),
        key=lambda e: (e["date"], e["id"]),
    )
    if not rows:
        print("لا توجد مصروفات في هذه الفترة.")
        return

    labels = {"day": "اليوم", "week": "هذا الأسبوع", "month": "هذا الشهر", "all": "الكل"}
    print(f"\n📋 مصروفات {labels[period]}:")
    print(f"{'#':>4}  {'التاريخ':<12} {'المبلغ':>10}  {'الفئة':<12} الملاحظة")
    print("-" * 60)
    for e in rows:
        print(
            f"{e['id']:>4}  {e['date']:<12} {e['amount']:>10g}  "
            f"{e['category']:<12} {e['note']}"
        )
    print("-" * 60)
    print(f"الإجمالي: {sum(e['amount'] for e in rows):g}\n")


def cmd_report(_args: list[str]) -> None:
    data = load_data()
    expenses = data["expenses"]
    if not expenses:
        print("لا توجد مصروفات مسجلة بعد.")
        return

    day = sum(e["amount"] for e in expenses if in_period(e["date"], "day"))
    week = sum(e["amount"] for e in expenses if in_period(e["date"], "week"))
    month_rows = [e for e in expenses if in_period(e["date"], "month")]
    month = sum(e["amount"] for e in month_rows)
    days = len({e["date"] for e in month_rows}) or 1

    print("\n📊 تقرير المصروفات")
    print("-" * 40)
    print(f"مصروف اليوم:            {day:>12g}")
    print(f"هذا الأسبوع:            {week:>12g}")
    print(f"هذا الشهر:              {month:>12g}")
    print(f"متوسط اليوم (الشهر):    {month / days:>12g}")

    budget = data.get("budget", 0)
    if budget > 0:
        remaining = budget - day
        status = "✅ ضمن الميزانية" if remaining >= 0 else "⚠️ تجاوزت الميزانية"
        print(f"الميزانية اليومية:      {budget:>12g}  ({status})")

    by_cat: dict[str, float] = {}
    for e in month_rows:
        by_cat[e["category"]] = by_cat.get(e["category"], 0) + e["amount"]
    if by_cat:
        print("\nتوزيع الشهر حسب الفئة:")
        max_val = max(by_cat.values())
        for cat, val in sorted(by_cat.items(), key=lambda kv: -kv[1]):
            bar = "█" * max(1, round(val / max_val * 20))
            pct = val / month * 100
            print(f"  {cat:<12} {val:>10g}  {bar} {pct:.0f}%")
    print()


def cmd_delete(args: list[str]) -> None:
    if not args or not args[0].isdigit():
        sys.exit("الاستخدام: delete <id>")
    target = int(args[0])
    data = load_data()
    before = len(data["expenses"])
    data["expenses"] = [e for e in data["expenses"] if e["id"] != target]
    if len(data["expenses"]) == before:
        sys.exit(f"لم يُعثر على مصروف بالرقم {target}")
    save_data(data)
    print(f"🗑 حُذف المصروف #{target}")


def cmd_budget(args: list[str]) -> None:
    data = load_data()
    if not args:
        budget = data.get("budget", 0)
        print(f"الميزانية اليومية الحالية: {budget:g}" if budget else "لم تُحدد ميزانية بعد.")
        return
    try:
        budget = float(args[0])
        if budget < 0:
            raise ValueError
    except ValueError:
        sys.exit("خطأ: الميزانية يجب أن تكون رقمًا غير سالب")
    data["budget"] = budget
    save_data(data)
    print(f"🎯 حُددت الميزانية اليومية: {budget:g}")


COMMANDS = {
    "add": cmd_add,
    "list": cmd_list,
    "report": cmd_report,
    "delete": cmd_delete,
    "budget": cmd_budget,
}


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(0 if len(sys.argv) < 2 else 1)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
