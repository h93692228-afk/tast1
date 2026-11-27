import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime

import flet as ft
from openpyxl import Workbook

# ============================================================
# الإعدادات (يمكنك تغييرها من هنا فقط)
# ============================================================
APP_FOLDER = "tast1"          # المجلد داخل التخزين الداخلي
DB_NAME = "tast apk.db"       # اسم ملف قاعدة البيانات
TABLE = "tabal1"              # اسم الجدول
ANDROID_ROOT = "/storage/emulated/0"   # جذر التخزين الداخلي في أندرويد

# عناوين الأعمدة بالعربية للعرض والتصدير (بنفس ترتيب أعمدة الجدول)
HEADERS = ["#", "الاسم", "الكنية", "تاريخ الميلاد", "الجنس", "اسم الأب", "اسم الأم"]


# ============================================================
# قاعدة البيانات
# ============================================================
def pick_folder(is_android: bool):
    """يحاول استخدام مجلد التخزين الداخلي، وإن لم تتوفر الصلاحية يستخدم مجلد التطبيق الخاص.
    يعيد (المسار، هل هو المسار المطلوب؟)"""
    if is_android:
        preferred = os.path.join(ANDROID_ROOT, APP_FOLDER)
    else:  # للتجربة على الكمبيوتر
        preferred = os.path.join(os.path.dirname(os.path.abspath(__file__)), APP_FOLDER)

    fallback_base = os.getenv("FLET_APP_STORAGE_DATA") or os.path.expanduser("~")
    candidates = [preferred, os.path.join(fallback_base, APP_FOLDER)]

    for i, folder in enumerate(candidates):
        try:
            os.makedirs(folder, exist_ok=True)
            test_file = os.path.join(folder, ".write_test")
            with open(test_file, "w") as f:
                f.write("ok")
            os.remove(test_file)
            return folder, i == 0
        except OSError:
            continue
    raise RuntimeError("لا يوجد مسار قابل للكتابة")


def init_db(db_path: str):
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS {TABLE} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL,
                last_name  TEXT NOT NULL,
                birth_date TEXT NOT NULL,
                gender     TEXT NOT NULL,
                father_name TEXT NOT NULL,
                mother_name TEXT NOT NULL
            )"""
        )
        conn.commit()


def insert_person(db_path, first, last, birth, gender, father, mother):
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            f"""INSERT INTO {TABLE}
                (first_name, last_name, birth_date, gender, father_name, mother_name)
                VALUES (?, ?, ?, ?, ?, ?)""",
            (first, last, birth, gender, father, mother),
        )
        conn.commit()


def fetch_all(db_path):
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute(
            f"""SELECT id, first_name, last_name, birth_date, gender, father_name, mother_name
                FROM {TABLE} ORDER BY id DESC"""
        ).fetchall()


# ============================================================
# الواجهة
# ============================================================
def main(page: ft.Page):
    page.title = "tast1"
    page.padding = 0
    try:
        page.rtl = True  # اتجاه عربي (يتجاهله Flet إن لم يكن مدعوماً)
    except Exception:
        pass

    is_android = (
        os.getenv("FLET_PLATFORM", "").lower() == "android"
        or "android" in str(page.platform).lower()
    )

    # --- تجهيز القاعدة ---
    folder, is_preferred = pick_folder(is_android)
    db_path = os.path.join(folder, DB_NAME)
    init_db(db_path)

    path_info = ft.Text(f"قاعدة البيانات: {db_path}", size=11, selectable=True)
    warn_text = ft.Text(
        "" if is_preferred else
        "⚠️ لا توجد صلاحية للتخزين الداخلي، تم استخدام مجلد التطبيق الخاص. "
        "امنح التطبيق صلاحية 'الوصول إلى جميع الملفات' ثم أعد فتحه.",
        color=ft.Colors.ORANGE_700,
        size=12,
    )

    # ---------------- الشاشة 1: إدخال البيانات ----------------
    first_name = ft.TextField(label="الاسم")
    last_name = ft.TextField(label="الكنية")
    birth_date = ft.TextField(label="تاريخ الميلاد", hint_text="YYYY-MM-DD  مثال: 1995-03-21")
    gender = ft.RadioGroup(
        content=ft.Row([
            ft.Radio(value="ذكر", label="ذكر"),
            ft.Radio(value="أنثى", label="أنثى"),
        ])
    )
    father_name = ft.TextField(label="اسم الأب")
    mother_name = ft.TextField(label="اسم الأم")
    form_status = ft.Text("")

    def clear_form(e=None):
        for tf in (first_name, last_name, birth_date, father_name, mother_name):
            tf.value = ""
        gender.value = None
        page.update()

    def save_record(e):
        values = {
            "first": (first_name.value or "").strip(),
            "last": (last_name.value or "").strip(),
            "birth": (birth_date.value or "").strip(),
            "gender": gender.value,
            "father": (father_name.value or "").strip(),
            "mother": (mother_name.value or "").strip(),
        }
        if not all(values.values()):
            form_status.value = "❌ الرجاء تعبئة جميع الحقول واختيار الجنس"
            form_status.color = ft.Colors.RED_700
            page.update()
            return

        # التحقق من صيغة التاريخ
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", values["birth"]):
                raise ValueError
            d = datetime.strptime(values["birth"], "%Y-%m-%d")
            if d > datetime.now():
                raise ValueError
        except ValueError:
            form_status.value = "❌ تاريخ الميلاد غير صحيح، استخدم الصيغة YYYY-MM-DD"
            form_status.color = ft.Colors.RED_700
            page.update()
            return

        try:
            insert_person(db_path, **values)
        except sqlite3.Error as ex:
            form_status.value = f"❌ خطأ في الحفظ: {ex}"
            form_status.color = ft.Colors.RED_700
            page.update()
            return

        clear_form()
        form_status.value = "✅ تم حفظ السجل بنجاح"
        form_status.color = ft.Colors.GREEN_700
        page.update()

    form_view = ft.Column(
        [
            ft.Text("إدخال البيانات", size=22, weight=ft.FontWeight.BOLD),
            first_name,
            last_name,
            birth_date,
            ft.Text("الجنس"),
            gender,
            father_name,
            mother_name,
            ft.Row([
                ft.FilledButton("حفظ", on_click=save_record),
                ft.OutlinedButton("مسح الحقول", on_click=clear_form),
            ]),
            form_status,
            ft.Divider(),
            path_info,
            warn_text,
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        visible=True,
    )

    # ---------------- الشاشة 2: عرض البيانات ----------------
    table = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(h)) for h in HEADERS],
        rows=[],
    )
    count_text = ft.Text("")
    data_status = ft.Text("")

    def refresh(e=None):
        try:
            rows = fetch_all(db_path)
        except sqlite3.Error as ex:
            data_status.value = f"❌ خطأ في قراءة القاعدة: {ex}"
            data_status.color = ft.Colors.RED_700
            page.update()
            return
        table.rows = [
            ft.DataRow(cells=[ft.DataCell(ft.Text(str(v))) for v in row])
            for row in rows
        ]
        count_text.value = f"عدد السجلات: {len(rows)}"
        page.update()

    def export_excel(e):
        try:
            rows = fetch_all(db_path)
            if not rows:
                data_status.value = "⚠️ لا توجد بيانات للتصدير"
                data_status.color = ft.Colors.ORANGE_700
                page.update()
                return

            wb = Workbook()
            ws = wb.active
            ws.title = TABLE
            ws.sheet_view.rightToLeft = True
            ws.append(HEADERS)
            for row in rows:
                ws.append(list(row))
            for col, width in zip("ABCDEFG", (6, 16, 16, 16, 10, 16, 16)):
                ws.column_dimensions[col].width = width

            file_name = f"{TABLE}_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
            out_path = os.path.join(folder, file_name)
            wb.save(out_path)
            data_status.value = f"✅ تم التصدير إلى:\n{out_path}"
            data_status.color = ft.Colors.GREEN_700
        except Exception as ex:  # noqa: BLE001
            data_status.value = f"❌ فشل التصدير: {ex}"
            data_status.color = ft.Colors.RED_700
        page.update()

    data_view = ft.Column(
        [
            ft.Text("عرض البيانات", size=22, weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.FilledButton("تحديث البيانات", on_click=refresh),
                ft.OutlinedButton("تصدير إلى Excel", on_click=export_excel),
            ], wrap=True),
            count_text,
            data_status,
            ft.Row([table], scroll=ft.ScrollMode.AUTO),  # تمرير أفقي للجدول
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        visible=False,
    )

    # ---------------- التنقل بين الشاشتين ----------------
    def on_nav(e):
        idx = e.control.selected_index
        form_view.visible = idx == 0
        data_view.visible = idx == 1
        if idx == 1:
            refresh()
        page.update()

    nav = ft.NavigationBar(
        selected_index=0,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.PERSON_ADD, label="إدخال البيانات"),
            ft.NavigationBarDestination(icon=ft.Icons.TABLE_CHART, label="عرض البيانات"),
        ],
        on_change=on_nav,
    )

    page.add(
        ft.SafeArea(
            ft.Column(
                [
                    ft.Container(
                        ft.Column([form_view, data_view], expand=True),
                        padding=16,
                        expand=True,
                    ),
                    nav,
                ],
                expand=True,
            ),
            expand=True,
        )
    )


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main)          # Flet الحديث
    else:
        ft.app(target=main)   # Flet القديم
