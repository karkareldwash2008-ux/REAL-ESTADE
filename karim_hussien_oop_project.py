from datetime import date
import json
import os
import re
import shutil
import tkinter as tk
from tkinter import messagebox, ttk

# ==========================================
# 1. كلاس المشروع العقاري
# ==========================================
class BaseUnit:
    ALLOWED_STATUSES = [
        "نصف تشطيب",
        "تشطيب عادي",
        "تشطيب سوبر لوكس",
        "تشطيب الترا سوبر لوكس",
        "علي الخرسانة",
    ]
    ALLOWED_SYSTEMS = ["إيجار", "كاش", "تقسيط"]
    PROJECT_TYPES = ["أرض فاضية", "مصنع", "وحدة سكنية", "فيلا", "مزرعة"]
    NEIGHBORHOODS = ["1", "2", "3", "4"]
    EXTRA_PER_SIX_MONTHS = 50000

    def __init__(
        self,
        project_number,
        project_type,
        system_type,
        area,
        cash_price,
        client_status,
        neighborhood="1",
        installment_periods=1,
        size="",
        distinction="",
    ):
        self.project_number = str(project_number).strip()
        if not self.project_number:
            raise ValueError("رقم المشروع مطلوب.")

        self.project_type = str(project_type).strip()
        if self.project_type not in self.PROJECT_TYPES:
            raise ValueError(f"نوع المشروع غير مسموح: {self.project_type}")

        if system_type not in self.ALLOWED_SYSTEMS:
            raise ValueError(f"نظام السداد غير مسموح: {system_type}")
        self.system_type = system_type

        self.area = str(area).strip()
        if not self.area:
            raise ValueError("المنطقة مطلوبة.")

        self.size = str(size).strip()
        self.distinction = str(distinction).strip()

        self.cash_price = float(cash_price)
        if self.cash_price < 0:
            raise ValueError("السعر لا يمكن أن يكون سالباً.")

        self.neighborhood = str(neighborhood).strip()
        if self.neighborhood not in self.NEIGHBORHOODS:
            raise ValueError("المجاورة يجب أن تكون من 1 إلى 4.")

        self.installment_periods = int(installment_periods)
        if self.installment_periods < 1:
            raise ValueError("مدة التقسيط يجب أن تكون فترة واحدة على الأقل (6 شهور).")

        if client_status not in self.ALLOWED_STATUSES:
            raise ValueError(f"حالة غير مسموحة: {client_status}")
        self.client_status = client_status

    @property
    def unit_number(self):
        return self.project_number

    @property
    def unit_type(self):
        return self.project_type

    @property
    def installment_addition(self) -> float:
        if self.system_type == "تقسيط":
            return float(self.installment_periods * self.EXTRA_PER_SIX_MONTHS)
        return 0.0

    @property
    def price(self) -> float:
        return self.cash_price + self.installment_addition

    @property
    def installment_months(self) -> int:
        return self.installment_periods * 6

    @staticmethod
    def format_duration(periods: int) -> str:
        months = periods * 6
        if periods == 1:
            years_label = "نصف سنة"
        elif periods == 2:
            years_label = "سنة"
        elif periods == 4:
            years_label = "سنتان"
        elif periods % 2 == 0:
            years_label = f"{periods // 2} سنوات"
        else:
            years_label = f"{periods // 2} سنة ونصف"
        return f"{months} شهر ({years_label})"

    @property
    def installment_duration_label(self) -> str:
        if self.system_type != "تقسيط":
            return "—"
        return self.format_duration(self.installment_periods)

    def extra_details(self) -> list[str]:
        if self.system_type == "تقسيط":
            return [
                f"المدة: {self.installment_duration_label}",
                f"زيادة التقسيط: {self.installment_addition:,.0f} جنيه",
            ]
        return []

    def summary(self) -> str:
        return " | ".join(
            [
                f"رقم المشروع: {self.project_number}",
                f"نوع المشروع: {self.project_type}",
                f"النظام: {self.system_type}",
                f"المنطقة: {self.area}",
                f"المساحة: {self.size or '—'}",
                f"نقطة التمييز: {self.distinction or '—'}",
                f"المجاورة: {self.neighborhood}",
                f"السعر النهائي: {self.price:g}",
                f"الحالة: {self.client_status}",
                *self.extra_details(),
            ]
        )

    def to_dict(self) -> dict:
        return {
            "category": "project",
            "project_number": self.project_number,
            "project_type": self.project_type,
            "system_type": self.system_type,
            "area": self.area,
            "size": self.size,
            "distinction": self.distinction,
            "cash_price": self.cash_price,
            "client_status": self.client_status,
            "neighborhood": self.neighborhood,
            "installment_periods": self.installment_periods,
        }

# أسماء للتوافق مع أي استدعاءات قديمة
ResidentialUnit = BaseUnit
GardenUnit = BaseUnit

# ==========================================
# 2. كلاس العميل وكلاس السيلز + التقرير الأسبوعي
# ==========================================
class Client:
    INTEREST_OPTIONS = ["مهتم", "غير مهتم"]
    REASONS_NOT_INTERESTED = [
        "لا ينطبق (مهتم)",
        "مستني فلوس",
        "مش معاه فلوس",
        "محتاج متابعه كل فتره",
        "نظام التقسيط مش مناسب",
        "غير متوفر اللي العميل محتاجه",
        "غير ذلك",
    ]
    PAYMENT_SYSTEMS = ["كاش", "تقسيط"]

    def __init__(
        self,
        name: str,
        phone: str,
        budget: float,
        wanted_unit: str,
        purchase_probability: int,
        sales_name: str,
        interest_status: str = "مهتم",
        payment_system: str = "تقسيط",
        meeting_done: bool = False,
        not_interested_reason: str = "لا ينطبق (مهتم)",
        reason_notes: str = "",
        follow_up_date: str | None = None,
    ):
        self.name = str(name).strip()
        self.phone = str(phone).strip()
        self.budget = budget
        self.wanted_unit = str(wanted_unit).strip()
        self.purchase_probability = purchase_probability
        self.sales_name = str(sales_name).strip()
        if payment_system not in self.PAYMENT_SYSTEMS:
            raise ValueError(f"نظام سداد غير معروف: {payment_system}")
        self.payment_system = payment_system
        self.meeting_done = bool(meeting_done)
        self.interest_status = interest_status
        self.not_interested_reason = not_interested_reason
        self.reason_notes = str(reason_notes).strip()
        self.follow_up_date = follow_up_date or date.today().isoformat()

    @property
    def budget(self) -> float:
        return self._budget

    @budget.setter
    def budget(self, value: float):
        val = float(value)
        if val < 0:
            raise ValueError("الميزانية (معاه كام) لا يمكن أن تكون سالبة.")
        self._budget = val

    @property
    def purchase_probability(self) -> int:
        return self._purchase_probability

    @purchase_probability.setter
    def purchase_probability(self, value: int):
        val = int(value)
        if not (0 <= val <= 100):
            raise ValueError("نسبة الشراء يجب أن تكون بين 0 و 100.")
        self._purchase_probability = val

    @property
    def interest_status(self) -> str:
        return self._interest_status

    @interest_status.setter
    def interest_status(self, value: str):
        if value not in self.INTEREST_OPTIONS:
            raise ValueError("حالة الاهتمام يجب أن تكون (مهتم) أو (غير مهتم).")
        self._interest_status = value

    @property
    def not_interested_reason(self) -> str:
        return self._not_interested_reason

    @not_interested_reason.setter
    def not_interested_reason(self, value: str):
        if value not in self.REASONS_NOT_INTERESTED:
            raise ValueError(f"سبب غير معروف: {value}")
        if self.interest_status == "مهتم":
            self._not_interested_reason = "لا ينطبق (مهتم)"
        else:
            self._not_interested_reason = "غير ذلك" if value == "لا ينطبق (مهتم)" else value

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "phone": self.phone,
            "budget": self.budget,
            "wanted_unit": self.wanted_unit,
            "purchase_probability": self.purchase_probability,
            "sales_name": self.sales_name,
            "interest_status": self.interest_status,
            "payment_system": self.payment_system,
            "meeting_done": self.meeting_done,
            "not_interested_reason": self.not_interested_reason,
            "reason_notes": self.reason_notes,
            "follow_up_date": self.follow_up_date,
        }

class SalesPerson:
    def __init__(self, name: str, phone: str):
        self.name = str(name).strip()
        self.phone = str(phone).strip()

    def build_weekly_report(self, clients: list[Client], week_label: str | None = None) -> dict:
        week_str = week_label or f"أسبوع حتى {date.today().isoformat()}"
        my_clients = [c for c in clients if c.sales_name.lower() == self.name.lower()]

        interested_clients = [c for c in my_clients if c.interest_status == "مهتم"]
        not_interested_clients = [c for c in my_clients if c.interest_status == "غير مهتم"]
        meetings_count = sum(1 for c in my_clients if c.meeting_done)

        reason_counts = {
            "مش معاه فلوس": 0,
            "مستني فلوس": 0,
            "محتاج متابعه كل فتره": 0,
            "نظام التقسيط مش مناسب": 0,
            "غير متوفر اللي العميل محتاجه": 0,
            "غير ذلك": 0,
        }
        for c in not_interested_clients:
            r = c.not_interested_reason if c.not_interested_reason in reason_counts else "غير ذلك"
            reason_counts[r] += 1

        return {
            "sales_name": self.name,
            "phone": self.phone,
            "week_label": week_str,
            "interested_count": len(interested_clients),
            "not_interested_count": len(not_interested_clients),
            "meetings_count": meetings_count,
            "reasons": reason_counts,
        }

    def format_weekly_report_text(self, clients: list[Client], week_label: str | None = None) -> str:
        rep = self.build_weekly_report(clients, week_label)
        r = rep["reasons"]
        lines = [
            f"📊 التقرير الأسبوعي للسيلز: {rep['sales_name']} ({rep['phone']})",
            f"الفترة: {rep['week_label']}",
            "--------------------------------------------------",
            f"• كام عميل مهتم: {rep['interested_count']}",
            f"• كام عميل غير مهتم: {rep['not_interested_count']}",
            f"• كام ميتنج: {rep['meetings_count']}",
            "--------------------------------------------------",
            "أسباب عدم اهتمام العملاء:",
            f"  - مش معاه فلوس: {r['مش معاه فلوس']}",
            f"  - مستني فلوس: {r['مستني فلوس']}",
            f"  - محتاج متابعه كل فتره: {r['محتاج متابعه كل فتره']}",
            f"  - نظام التقسيط مش مناسب: {r['نظام التقسيط مش مناسب']}",
            f"  - غير متوفر اللي العميل محتاجه: {r['غير متوفر اللي العميل محتاجه']}",
            f"  - غير ذلك: {r['غير ذلك']}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {"name": self.name, "phone": self.phone}

# ==========================================
# 3. كلاس الإدارة الشامل (RealEstateManager) + JSON
# ==========================================
class RealEstateManager:
    def __init__(self, filename: str = "real_estate_system.json"):
        self.filename = filename
        self.units: list[BaseUnit] = []
        self.clients: list[Client] = []
        self.sales_team: list[SalesPerson] = []
        self.load_from_file()

    def add_unit(self, unit: BaseUnit):
        if any(u.project_number == unit.project_number for u in self.units):
            raise ValueError(f"رقم المشروع '{unit.project_number}' موجود بالفعل.")
        self.units.append(unit)
        self.save_to_file()

    def update_unit(self, old_project_number: str, updated_unit: BaseUnit):
        for i, u in enumerate(self.units):
            if u.project_number == old_project_number:
                if updated_unit.project_number != old_project_number and any(
                    other.project_number == updated_unit.project_number for other in self.units
                ):
                    raise ValueError(f"رقم المشروع '{updated_unit.project_number}' مستخدم لمشروع آخر.")
                self.units[i] = updated_unit
                self.save_to_file()
                return
        raise ValueError("المشروع غير موجود.")

    def delete_unit(self, project_number: str):
        self.units = [u for u in self.units if u.project_number != project_number]
        self.save_to_file()

    def search_units(self, keyword: str) -> list[BaseUnit]:
        q = keyword.strip().lower()
        if not q:
            return list(self.units)
        return [u for u in self.units if q in u.summary().lower()]

    def add_client(self, client: Client):
        if any(c.phone == client.phone for c in self.clients):
            raise ValueError(f"رقم تليفون العميل '{client.phone}' مسجل بالفعل.")
        self.clients.append(client)
        self.save_to_file()

    def update_client(self, old_phone: str, updated_client: Client):
        for i, c in enumerate(self.clients):
            if c.phone == old_phone:
                if updated_client.phone != old_phone and any(
                    other.phone == updated_client.phone for other in self.clients
                ):
                    raise ValueError(f"رقم التليفون '{updated_client.phone}' مسجل لعميل آخر.")
                self.clients[i] = updated_client
                self.save_to_file()
                return
        raise ValueError("العميل غير موجود.")

    def delete_client(self, phone: str):
        self.clients = [c for c in self.clients if c.phone != phone]
        self.save_to_file()

    def search_clients(self, keyword: str) -> list[Client]:
        q = keyword.strip().lower()
        if not q:
            return list(self.clients)
        return [
            c
            for c in self.clients
            if q in c.name.lower()
            or q in c.phone.lower()
            or q in c.wanted_unit.lower()
            or q in c.sales_name.lower()
            or q in c.interest_status.lower()
            or q in c.payment_system.lower()
            or q in c.not_interested_reason.lower()
            or q in c.reason_notes.lower()
        ]

    def add_sales(self, sales: SalesPerson):
        if any(s.name.lower() == sales.name.lower() for s in self.sales_team):
            raise ValueError(f"السيلز '{sales.name}' مسجل بالفعل.")
        self.sales_team.append(sales)
        self.save_to_file()

    def update_sales(self, old_name: str, updated_sales: SalesPerson):
        for i, s in enumerate(self.sales_team):
            if s.name.lower() == old_name.lower():
                if updated_sales.name.lower() != old_name.lower() and any(
                    other.name.lower() == updated_sales.name.lower() for other in self.sales_team
                ):
                    raise ValueError(f"الاسم '{updated_sales.name}' مستخدم لسيلز آخر.")
                self.sales_team[i] = updated_sales
                # تحديث اسم السيلز تلقائياً عند كل عملائه
                for client in self.clients:
                    if client.sales_name.lower() == old_name.lower():
                        client.sales_name = updated_sales.name
                self.save_to_file()
                return
        raise ValueError("السيلز غير موجود.")

    def delete_sales(self, name: str):
        self.sales_team = [s for s in self.sales_team if s.name.lower() != name.lower()]
        self.save_to_file()

    def save_to_file(self):
        payload = {
            "units": [u.to_dict() for u in self.units],
            "clients": [c.to_dict() for c in self.clients],
            "sales_team": [s.to_dict() for s in self.sales_team],
        }
        tmp_file = f"{self.filename}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, self.filename)

    def load_from_file(self):
        if not os.path.exists(self.filename):
            self._seed_defaults()
            return
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except (json.JSONDecodeError, OSError):
            backup_name = f"{self.filename}.corrupted_{date.today().isoformat()}.bak"
            shutil.copy2(self.filename, backup_name)
            self._seed_defaults()
            return

        self.units = []
        for item in payload.get("units", []):
            system_type = item.get("system_type", "كاش")
            if system_type == "بيع":
                system_type = "كاش"
            old_price = item.get("price", item.get("cash_price", 0))
            cash_price = item.get("cash_price", old_price)
            periods = item.get("installment_periods", 1)
            if "cash_price" not in item and system_type == "تقسيط":
                cash_price = max(0, float(old_price) - BaseUnit.EXTRA_PER_SIX_MONTHS)
            project_type = item.get("project_type", item.get("unit_type", "أرض فاضية"))
            if project_type not in BaseUnit.PROJECT_TYPES:
                project_type = "أرض فاضية"
            self.units.append(
                BaseUnit(
                    project_number=item.get("project_number", item.get("unit_number", "")),
                    project_type=project_type,
                    system_type=system_type,
                    area=item.get("area", ""),
                    size=item.get("size", ""),
                    distinction=item.get("distinction", ""),
                    cash_price=cash_price,
                    client_status=item.get("client_status", "الوحدة متاحة"),
                    neighborhood=item.get("neighborhood", "1"),
                    installment_periods=periods,
                )
            )

        self.clients = [
            Client(
                name=c["name"],
                phone=c["phone"],
                budget=c["budget"],
                wanted_unit=c["wanted_unit"],
                purchase_probability=c["purchase_probability"],
                sales_name=c["sales_name"],
                interest_status=c.get("interest_status", "مهتم"),
                payment_system=c.get("payment_system", "تقسيط"),
                meeting_done=c.get("meeting_done", False),
                not_interested_reason=c.get("not_interested_reason", "لا ينطبق (مهتم)"),
                reason_notes=c.get("reason_notes", ""),
                follow_up_date=c.get("follow_up_date"),
            )
            for c in payload.get("clients", [])
        ]

        self.sales_team = [SalesPerson(s["name"], s["phone"]) for s in payload.get("sales_team", [])]

    def _seed_defaults(self):
        self.units = [
            BaseUnit("101", "أرض فاضية", "تقسيط", "العاشر من رمضان", 1500000, "الوحدة متاحة", "1", 1),
            BaseUnit("102", "مصنع", "كاش", "العاشر من رمضان", 2100000, "تم الحجز", "2"),
            BaseUnit("103", "أرض فاضية", "إيجار", "التجمع", 15000, "الوحدة متاحة", "3"),
            BaseUnit("201", "مصنع", "تقسيط", "الشروق", 7000000, "الوحدة متاحة", "4", 2),
        ]
        self.sales_team = [
            SalesPerson("كريم", "01000000001"),
            SalesPerson("أحمد", "01000000002"),
            SalesPerson("سارة", "01000000003"),
        ]
        self.clients = [
            Client("محمود علي", "01111111111", 1600000, "أرض فاضية تقسيط بالعاشر", 85, "كريم", "مهتم", "تقسيط", True),
            Client("ياسر حسن", "01222222222", 2000000, "مصنع كاش", 70, "أحمد", "مهتم", "كاش", True),
            Client("منى طارق", "01555555555", 10000, "أرض إيجار", 15, "سارة", "غير مهتم", "كاش", False, "مش معاه فلوس"),
            Client(
                "طارق عادل",
                "01099998888",
                1800000,
                "مصنع تقسيط",
                20,
                "كريم",
                "غير مهتم",
                "تقسيط",
                False,
                "مستني فلوس",
                "هيستلم دفعة الشهر الجاي",
            ),
        ]
        self.save_to_file()

# ==========================================
# 4. الواجهة الرسومية بـ Tkinter (4 تبويبات)
# ==========================================
class RealEstateApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Real Estate Management System - نظام التسويق العقاري")
        self.root.geometry("1260x740")
        self.manager = RealEstateManager()

        self.selected_unit_num: str | None = None
        self.selected_client_phone: str | None = None
        self.selected_sales_name: str | None = None

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_units = ttk.Frame(self.notebook)
        self.tab_clients = ttk.Frame(self.notebook)
        self.tab_sales = ttk.Frame(self.notebook)
        self.tab_report = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_units, text="1. الوحدات العقارية")
        self.notebook.add(self.tab_clients, text="2. داتا العملاء")
        self.notebook.add(self.tab_sales, text="3. فريق السيلز")
        self.notebook.add(self.tab_report, text="4. التقرير الأسبوعي للسيلز")

        self._build_units_tab()
        self._build_clients_tab()
        self._build_sales_tab()
        self._build_report_tab()

        self.refresh_all()
        self._update_project_price()
        self._on_client_interest_change()

    def refresh_all(self):
        self.refresh_units_table()
        self.refresh_clients_table()
        self.refresh_sales_table()
        self.refresh_sales_dropdowns()
        self.generate_weekly_report()

    # ---------- تبويب 1: الوحدات العقارية (المشروعات) ----------
    def _build_units_tab(self):
        form = ttk.LabelFrame(self.tab_units, text="بيانات المشروع", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        self.u_num = tk.StringVar()
        self.u_type = tk.StringVar(value="أرض فاضية")
        self.u_sys = tk.StringVar(value="كاش")
        self.u_area = tk.StringVar()
        self.u_size = tk.StringVar()
        self.u_distinction = tk.StringVar()
        self.u_price = tk.StringVar()
        self.u_neighborhood = tk.StringVar(value="1")
        self.u_periods = tk.StringVar(value="1")
        self.u_duration_preview = tk.StringVar(value="—")
        self.u_installment_addition = tk.StringVar(value="0 جنيه")
        self.u_final_price = tk.StringVar(value="0 جنيه")
        self.u_status = tk.StringVar(value=BaseUnit.ALLOWED_STATUSES[1])

        ttk.Label(form, text="رقم المشروع:").grid(row=0, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_num, width=15).grid(row=0, column=1, padx=2, pady=4)

        ttk.Label(form, text="نوع المشروع:").grid(row=0, column=2, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_type,
            values=BaseUnit.PROJECT_TYPES,
            width=16,
            state="readonly",
        ).grid(row=0, column=3, padx=2, pady=4)

        ttk.Label(form, text="النظام:").grid(row=0, column=4, sticky="e", padx=2, pady=4)
        self.u_sys_combo = ttk.Combobox(
            form,
            textvariable=self.u_sys,
            values=BaseUnit.ALLOWED_SYSTEMS,
            width=12,
            state="readonly",
        )
        self.u_sys_combo.grid(row=0, column=5, padx=2, pady=4)
        self.u_sys_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_project_price())

        ttk.Label(form, text="المنطقة:").grid(row=0, column=6, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_area, width=18).grid(row=0, column=7, padx=2, pady=4)

        ttk.Label(form, text="المساحة:").grid(row=1, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_size, width=15).grid(row=1, column=1, padx=2, pady=4)

        ttk.Label(form, text="سعر الكاش / الإيجار / التقسيط:").grid(row=1, column=2, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_price, width=15).grid(row=1, column=3, padx=2, pady=4)
        self.u_price.trace_add("write", lambda *_: self._update_project_price())

        ttk.Label(form, text="المجاورة:").grid(row=1, column=4, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_neighborhood,
            values=BaseUnit.NEIGHBORHOODS,
            width=12,
            state="readonly",
        ).grid(row=1, column=5, padx=2, pady=4)

        ttk.Label(form, text="عدد فترات الـ 6 شهور:").grid(row=1, column=6, sticky="e", padx=2, pady=4)
        self.u_period_spin = tk.Spinbox(
            form,
            from_=1,
            to=40,
            textvariable=self.u_periods,
            width=8,
            command=self._update_project_price,
        )
        self.u_period_spin.grid(row=1, column=7, padx=2, pady=4)
        self.u_periods.trace_add("write", lambda *_: self._update_project_price())

        ttk.Label(form, text="نقطة التمييز:").grid(row=2, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_distinction, width=50).grid(
            row=2, column=1, columnspan=5, sticky="w", padx=2, pady=4
        )

        ttk.Label(form, text="مدة التقسيط:").grid(row=2, column=6, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_duration_preview, width=20).grid(row=2, column=7, sticky="w", padx=2, pady=4)

        ttk.Label(form, text="زيادة التقسيط (50 ألف/6 شهور):").grid(row=3, column=0, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_installment_addition, width=18).grid(row=3, column=1, sticky="w", padx=2, pady=4)

        ttk.Label(form, text="السعر النهائي:").grid(row=3, column=2, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_final_price, width=18, font=("Arial", 10, "bold")).grid(
            row=3, column=3, sticky="w", padx=2, pady=4
        )

        ttk.Label(form, text="حالة المشروع:").grid(row=3, column=4, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_status,
            values=BaseUnit.ALLOWED_STATUSES,
            width=26,
            state="readonly",
        ).grid(row=3, column=5, columnspan=3, sticky="w", padx=2, pady=4)

        btns = ttk.Frame(self.tab_units)
        btns.pack(fill="x", padx=10, pady=4)
        ttk.Button(btns, text="إضافة مشروع", command=self.add_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="تعديل المحدد", command=self.update_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="حذف المحدد", command=self.delete_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="تفريغ", command=self.clear_unit_form).pack(side="left", padx=2)

        ttk.Label(btns, text="بحث:").pack(side="left", padx=(20, 4))
        self.u_search = tk.StringVar()
        self.u_search.trace_add("write", lambda *_: self.refresh_units_table())
        ttk.Entry(btns, textvariable=self.u_search, width=28).pack(side="left", padx=2)

        cols = ("num", "type", "sys", "area", "size", "distinction", "neighborhood", "months", "cash_price", "price", "status")
        self.tree_units = ttk.Treeview(self.tab_units, columns=cols, show="headings")
        headers = {
            "num": "رقم المشروع",
            "type": "نوع المشروع",
            "sys": "النظام",
            "area": "المنطقة",
            "size": "المساحة",
            "distinction": "نقطة التمييز",
            "neighborhood": "المجاورة",
            "months": "مدة التقسيط",

            "cash_price": "سعر الكاش/الإيجار/التقسيط",
            "price": "السعر النهائي",
            "status": "الحالة",
        }
        widths = {
            "num": 100,
            "type": 110,
            "sys": 90,
            "area": 120,
            "size": 100,
            "distinction": 180,
            "neighborhood": 80,
            "months": 150,
            "cash_price": 130,
            "price": 130,
            "status": 160,
        }
        for c in cols:
            self.tree_units.heading(c, text=headers[c])
            self.tree_units.column(c, width=widths[c], anchor="center")
        self.tree_units.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_units.bind("<<TreeviewSelect>>", self.on_unit_select)

    def _update_project_price(self):
        is_installment = self.u_sys.get() == "تقسيط"
        if hasattr(self, "u_period_spin"):
            self.u_period_spin.configure(state="normal" if is_installment else "disabled")
        try:
            base = float(self.u_price.get() or 0)
            periods = max(1, int(self.u_periods.get() or 1))
            if is_installment:
                addition = periods * BaseUnit.EXTRA_PER_SIX_MONTHS
                self.u_duration_preview.set(BaseUnit.format_duration(periods))
            else:
                addition = 0
                self.u_duration_preview.set("—")
            final = base + addition
            self.u_installment_addition.set(f"{addition:,.0f} جنيه")
            self.u_final_price.set(f"{final:,.0f} جنيه")
        except ValueError:
            self.u_duration_preview.set("—")
            self.u_installment_addition.set("—")
            self.u_final_price.set("أدخل أرقاماً صحيحة")

    def _get_unit_from_form(self) -> BaseUnit:
        number = self.u_num.get().strip()
        area = self.u_area.get().strip()
        if not number or not area:
            raise ValueError("يرجى إدخال رقم المشروع والمنطقة.")
        try:
            price = float(self.u_price.get().strip())
            periods = int(self.u_periods.get().strip() or "1")
        except ValueError:
            raise ValueError("السعر وعدد فترات التقسيط يجب أن يكونا أرقاماً صحيحة.")
        return BaseUnit(
            project_number=number,
            project_type=self.u_type.get(),
            system_type=self.u_sys.get(),
            area=area,
            size=self.u_size.get().strip(),
            distinction=self.u_distinction.get().strip(),
            cash_price=price,
            client_status=self.u_status.get(),
            neighborhood=self.u_neighborhood.get(),
            installment_periods=periods,
        )

    def add_unit(self):
        try:
            self.manager.add_unit(self._get_unit_from_form())
            self.refresh_units_table()
            self.clear_unit_form()
            messagebox.showinfo("تم", "تمت إضافة المشروع.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_unit(self):
        if not self.selected_unit_num:
            messagebox.showwarning("تنبيه", "اختر مشروعاً من الجدول أولاً.")
            return
        try:
            self.manager.update_unit(self.selected_unit_num, self._get_unit_from_form())
            self.refresh_units_table()
            self.clear_unit_form()
            messagebox.showinfo("تم", "تم تعديل المشروع.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_unit(self):
        if not self.selected_unit_num:
            messagebox.showwarning("تنبيه", "اختر مشروعاً من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", f"حذف المشروع {self.selected_unit_num}؟"):
            self.manager.delete_unit(self.selected_unit_num)
            self.refresh_units_table()
            self.clear_unit_form()

    def on_unit_select(self, _e):
        sel = self.tree_units.selection()
        if not sel:
            return
        number = str(self.tree_units.item(sel[0], "values")[0])
        project = next((x for x in self.manager.units if x.project_number == number), None)
        if not project:
            return
        self.selected_unit_num = project.project_number
        self.u_num.set(project.project_number)
        self.u_type.set(project.project_type)
        self.u_sys.set(project.system_type)
        self.u_area.set(project.area)
        self.u_size.set(project.size)
        self.u_distinction.set(project.distinction)
        self.u_price.set(f"{project.cash_price:g}")
        self.u_neighborhood.set(project.neighborhood)
        self.u_periods.set(str(project.installment_periods))
        self.u_status.set(project.client_status)
        self._update_project_price()

    def clear_unit_form(self):
        self.selected_unit_num = None
        for var in (self.u_num, self.u_area, self.u_size, self.u_distinction, self.u_price):
            var.set("")
        self.u_type.set("أرض فاضية")
        self.u_sys.set("كاش")
        self.u_neighborhood.set("1")
        self.u_periods.set("1")
        self.u_status.set(BaseUnit.ALLOWED_STATUSES[1])
        self._update_project_price()

    def refresh_units_table(self):
        for r in self.tree_units.get_children():
            self.tree_units.delete(r)
        for project in self.manager.search_units(self.u_search.get()):
            self.tree_units.insert(
                "",
                "end",
                values=(
                    project.project_number,
                    project.project_type,
                    project.system_type,
                    project.area,
                    project.size,
                    project.distinction,
                    project.neighborhood,
                    project.installment_duration_label,
                    f"{project.cash_price:,.0f}",
                    f"{project.price:,.0f}",
                    project.client_status,
                ),
            )

    # ---------- تبويب 2: داتا العملاء ----------
    def _build_clients_tab(self):
        form = ttk.LabelFrame(self.tab_clients, text="بيانات ومتابعة العميل", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        ttk.Label(form, text="اسم العميل:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.c_name = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_name, width=18).grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(form, text="رقم التليفون:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.c_phone = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_phone, width=16).grid(row=0, column=3, padx=4, pady=4)

        ttk.Label(form, text="معاه كام:").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        self.c_budget = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_budget, width=15).grid(row=0, column=5, padx=4, pady=4)

        ttk.Label(form, text="نسبة الشراء (%):").grid(row=0, column=6, sticky="w", padx=4, pady=4)
        self.c_prob = tk.StringVar(value="50")
        ttk.Entry(form, textvariable=self.c_prob, width=10).grid(row=0, column=7, padx=4, pady=4)

        ttk.Label(form, text="عايز إيه:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.c_want = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_want, width=24).grid(row=1, column=1, columnspan=2, sticky="w", padx=4, pady=4)

        ttk.Label(form, text="نظام السداد:").grid(row=1, column=3, sticky="w", padx=4, pady=4)
        self.c_pay = tk.StringVar(value="تقسيط")
        ttk.Combobox(
            form,
            textvariable=self.c_pay,
            values=Client.PAYMENT_SYSTEMS,
            width=14,
            state="readonly",
        ).grid(row=1, column=4, padx=4, pady=4)

        ttk.Label(form, text="السيلز:").grid(row=1, column=5, sticky="w", padx=4, pady=4)
        self.c_sales = tk.StringVar()
        self.c_sales_combo = ttk.Combobox(form, textvariable=self.c_sales, width=16)
        self.c_sales_combo.grid(row=1, column=6, columnspan=2, sticky="w", padx=4, pady=4)

        self.c_meeting = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="تم عمل ميتنج", variable=self.c_meeting).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=4, pady=4
        )

        ttk.Label(form, text="الحالة:").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        self.c_interest = tk.StringVar(value="مهتم")
        self.c_interest_combo = ttk.Combobox(
            form,
            textvariable=self.c_interest,
            values=Client.INTEREST_OPTIONS,
            width=12,
            state="readonly",
        )
        self.c_interest_combo.grid(row=2, column=3, padx=4, pady=4)
        self.c_interest_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_client_interest_change())

        ttk.Label(form, text="لو غير مهتم - السبب:").grid(row=2, column=4, sticky="w", padx=4, pady=4)
        self.c_reason = tk.StringVar(value=Client.REASONS_NOT_INTERESTED[0])
        self.c_reason_combo = ttk.Combobox(
            form,
            textvariable=self.c_reason,
            values=Client.REASONS_NOT_INTERESTED,
            width=26,
            state="readonly",
        )
        self.c_reason_combo.grid(row=2, column=5, columnspan=3, sticky="w", padx=4, pady=4)

        ttk.Label(form, text="ملاحظات السبب:").grid(row=3, column=0, sticky="w", padx=4, pady=4)
        self.c_notes = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_notes, width=60).grid(
            row=3, column=1, columnspan=6, sticky="w", padx=4, pady=4
        )

        btns = ttk.Frame(self.tab_clients)
        btns.pack(fill="x", padx=10, pady=4)
        ttk.Button(btns, text="إضافة عميل", command=self.add_client).pack(side="left", padx=4)
        ttk.Button(btns, text="تعديل المحدد", command=self.update_client).pack(side="left", padx=4)
        ttk.Button(btns, text="حذف المحدد", command=self.delete_client).pack(side="left", padx=4)
        ttk.Button(btns, text="تفريغ", command=self.clear_client_form).pack(side="left", padx=4)

        ttk.Label(btns, text="بحث:").pack(side="left", padx=(20, 4))
        self.c_search = tk.StringVar()
        self.c_search.trace_add("write", lambda *_: self.refresh_clients_table())
        ttk.Entry(btns, textvariable=self.c_search, width=28).pack(side="left", padx=4)

        cols = ("name", "phone", "budget", "want", "pay", "prob", "sales", "meeting", "interest", "reason")
        self.tree_clients = ttk.Treeview(self.tab_clients, columns=cols, show="headings")
        headers = {
            "name": "العميل",
            "phone": "التليفون",
            "budget": "معاه كام",
            "want": "عايز إيه",
            "pay": "النظام",
            "prob": "نسبة الشراء",
            "sales": "السيلز",
            "meeting": "ميتنج",
            "interest": "الحالة",
            "reason": "سبب عدم الاهتمام",
        }
        widths = {
            "name": 115,
            "phone": 105,
            "budget": 95,
            "want": 140,
            "pay": 90,
            "prob": 85,
            "sales": 90,
            "meeting": 65,
            "interest": 80,
            "reason": 190,
        }
        for c in cols:
            self.tree_clients.heading(c, text=headers[c])
            self.tree_clients.column(c, width=widths[c], anchor="center")
        self.tree_clients.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_clients.bind("<<TreeviewSelect>>", self.on_client_select)

    def _on_client_interest_change(self):
        if self.c_interest.get() == "مهتم":
            self.c_reason.set(Client.REASONS_NOT_INTERESTED[0])
            self.c_reason_combo.configure(state="disabled")
        else:
            self.c_reason_combo.configure(state="readonly")
            if self.c_reason.get() == Client.REASONS_NOT_INTERESTED[0]:
                self.c_reason.set("مستني فلوس")

    def _get_client_from_form(self) -> Client:
        name = self.c_name.get().strip()
        phone = self.c_phone.get().strip()
        want = self.c_want.get().strip()
        sales = self.c_sales.get().strip()
        interest = self.c_interest.get().strip()
        pay = self.c_pay.get().strip()
        reason = self.c_reason.get().strip()
        notes = self.c_notes.get().strip()

        if not name or not phone or not want or not sales:
            raise ValueError("يرجى ملء اسم العميل، التليفون، الطلب، واسم السيلز.")
        try:
            budget = float(self.c_budget.get().strip())
            prob = int(self.c_prob.get().strip())
        except ValueError:
            raise ValueError("الميزانية ونسبة الشراء يجب أن تكونا أرقاماً صحيحة.")

        return Client(
            name=name,
            phone=phone,
            budget=budget,
            wanted_unit=want,
            purchase_probability=prob,
            sales_name=sales,
            interest_status=interest,
            payment_system=pay,
            meeting_done=self.c_meeting.get(),
            not_interested_reason=reason,
            reason_notes=notes,
        )

    def add_client(self):
        try:
            self.manager.add_client(self._get_client_from_form())
            self.refresh_all()
            self.clear_client_form()
            messagebox.showinfo("تم", "تمت إضافة العميل.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_client(self):
        if not self.selected_client_phone:
            messagebox.showwarning("تنبيه", "اختر عميلاً من الجدول أولاً.")
            return
        try:
            self.manager.update_client(self.selected_client_phone, self._get_client_from_form())
            self.refresh_all()
            self.clear_client_form()
            messagebox.showinfo("تم", "تم تعديل بيانات العميل.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_client(self):
        if not self.selected_client_phone:
            messagebox.showwarning("تنبيه", "اختر عميلاً من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", "حذف العميل المحدد؟"):
            self.manager.delete_client(self.selected_client_phone)
            self.refresh_all()
            self.clear_client_form()

    def on_client_select(self, _e):
        sel = self.tree_clients.selection()
        if not sel:
            return
        phone = str(self.tree_clients.item(sel[0], "values")[1])
        c = next((x for x in self.manager.clients if x.phone == phone), None)
        if not c:
            return
        self.selected_client_phone = c.phone
        self.c_name.set(c.name)
        self.c_phone.set(c.phone)
        self.c_budget.set(f"{c.budget:g}")
        self.c_want.set(c.wanted_unit)
        self.c_pay.set(c.payment_system)
        self.c_prob.set(str(c.purchase_probability))
        self.c_sales.set(c.sales_name)
        self.c_meeting.set(c.meeting_done)
        self.c_interest.set(c.interest_status)
        self.c_reason.set(c.not_interested_reason)
        self.c_notes.set(c.reason_notes)
        self._on_client_interest_change()

    def clear_client_form(self):
        self.selected_client_phone = None
        for v in (self.c_name, self.c_phone, self.c_budget, self.c_want, self.c_notes):
            v.set("")
        names = [s.name for s in self.manager.sales_team]
        self.c_sales.set(names[0] if names else "")
        self.c_pay.set("تقسيط")
        self.c_prob.set("50")
        self.c_meeting.set(False)
        self.c_interest.set("مهتم")
        self.c_reason.set(Client.REASONS_NOT_INTERESTED[0])
        self._on_client_interest_change()

    def refresh_clients_table(self):
        for r in self.tree_clients.get_children():
            self.tree_clients.delete(r)
        for c in self.manager.search_clients(self.c_search.get()):
            meet_str = "نعم" if c.meeting_done else "لا"
            reason_display = c.not_interested_reason
            if c.interest_status == "غير مهتم" and c.reason_notes:
                reason_display = f"{reason_display} ({c.reason_notes})"
            self.tree_clients.insert(
                "",
                "end",
                values=(
                    c.name,
                    c.phone,
                    f"{c.budget:,.0f}",
                    c.wanted_unit,
                    c.payment_system,
                    f"{c.purchase_probability}%",
                    c.sales_name,
                    meet_str,
                    c.interest_status,
                    reason_display,
                ),
            )

    # ---------- تبويب 3: فريق السيلز ----------
    def _build_sales_tab(self):
        form = ttk.LabelFrame(self.tab_sales, text="بيانات السيلز", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        ttk.Label(form, text="اسم السيلز:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.s_name = tk.StringVar()
        ttk.Entry(form, textvariable=self.s_name, width=22).grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(form, text="رقم تليفونه:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.s_phone = tk.StringVar()
        ttk.Entry(form, textvariable=self.s_phone, width=20).grid(row=0, column=3, padx=4, pady=4)

        ttk.Button(form, text="إضافة سيلز", command=self.add_sales).grid(row=0, column=4, padx=6)
        ttk.Button(form, text="تعديل المحدد", command=self.update_sales).grid(row=0, column=5, padx=6)
        ttk.Button(form, text="حذف المحدد", command=self.delete_sales).grid(row=0, column=6, padx=6)

        cols = ("name", "phone", "interested", "not_interested", "meetings")
        self.tree_sales = ttk.Treeview(self.tab_sales, columns=cols, show="headings")
        headers = {
            "name": "اسم السيلز",
            "phone": "رقم التليفون",
            "interested": "عملاء مهتمون",
            "not_interested": "عملاء غير مهتمين",
            "meetings": "عدد الميتنجات",
        }
        for c in cols:
            self.tree_sales.heading(c, text=headers[c])
            self.tree_sales.column(c, width=170, anchor="center")
        self.tree_sales.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_sales.bind("<<TreeviewSelect>>", self.on_sales_select)

    def add_sales(self):
        try:
            name, phone = self.s_name.get().strip(), self.s_phone.get().strip()
            if not name or not phone:
                raise ValueError("يرجى إدخال اسم السيلز ورقم تليفونه.")
            self.manager.add_sales(SalesPerson(name, phone))
            self.refresh_all()
            self.s_name.set("")
            self.s_phone.set("")
            messagebox.showinfo("تم", "تمت إضافة السيلز.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_sales(self):
        if not self.selected_sales_name:
            messagebox.showwarning("تنبيه", "اختر سيلز من الجدول أولاً.")
            return
        try:
            name, phone = self.s_name.get().strip(), self.s_phone.get().strip()
            if not name or not phone:
                raise ValueError("يرجى إدخال الاسم ورقم التليفون.")
            self.manager.update_sales(self.selected_sales_name, SalesPerson(name, phone))
            self.refresh_all()
            self.selected_sales_name = None
            self.s_name.set("")
            self.s_phone.set("")
            messagebox.showinfo("تم", "تم تعديل بيانات السيلز وتحديث عملائه.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_sales(self):
        if not self.selected_sales_name:
            messagebox.showwarning("تنبيه", "اختر سيلز من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", f"حذف السيلز {self.selected_sales_name}؟"):
            self.manager.delete_sales(self.selected_sales_name)
            self.refresh_all()
            self.selected_sales_name = None
            self.s_name.set("")
            self.s_phone.set("")

    def on_sales_select(self, _e):
        sel = self.tree_sales.selection()
        if not sel:
            return
        vals = self.tree_sales.item(sel[0], "values")
        self.selected_sales_name = str(vals[0])
        self.s_name.set(str(vals[0]))
        self.s_phone.set(str(vals[1]))

    def refresh_sales_table(self):
        for r in self.tree_sales.get_children():
            self.tree_sales.delete(r)
        for s in self.manager.sales_team:
            rep = s.build_weekly_report(self.manager.clients)
            self.tree_sales.insert(
                "",
                "end",
                values=(
                    s.name,
                    s.phone,
                    rep["interested_count"],
                    rep["not_interested_count"],
                    rep["meetings_count"],
                ),
            )

    def refresh_sales_dropdowns(self):
        names = [s.name for s in self.manager.sales_team]
        self.c_sales_combo["values"] = names
        if names and not self.c_sales.get().strip():
            self.c_sales.set(names[0])

        self.rep_sales_combo["values"] = names
        if names and self.rep_sales_var.get() not in names:
            self.rep_sales_var.set(names[0])

    # ---------- تبويب 4: التقرير الأسبوعي للسيلز ----------
    def _build_report_tab(self):
        top = ttk.LabelFrame(self.tab_report, text="إعداد التقرير الأسبوعي", padding=10)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Label(top, text="اختر السيلز:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.rep_sales_var = tk.StringVar()
        self.rep_sales_combo = ttk.Combobox(top, textvariable=self.rep_sales_var, width=22, state="readonly")
        self.rep_sales_combo.grid(row=0, column=1, padx=4, pady=4)
        self.rep_sales_combo.bind("<<ComboboxSelected>>", lambda _e: self.generate_weekly_report())

        ttk.Label(top, text="وصف الأسبوع:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.rep_week_var = tk.StringVar(value=f"أسبوع {date.today().isoformat()}")
        ttk.Entry(top, textvariable=self.rep_week_var, width=25).grid(row=0, column=3, padx=4, pady=4)

        ttk.Button(top, text="تحديث التقرير", command=self.generate_weekly_report).grid(row=0, column=4, padx=6)
        ttk.Button(top, text="حفظ التقرير كملف نصي", command=self.save_report_to_txt).grid(row=0, column=5, padx=6)

        self.report_text = tk.Text(self.tab_report, height=22, font=("Arial", 12), padx=12, pady=12)
        self.report_text.pack(fill="both", expand=True, padx=10, pady=8)

    def generate_weekly_report(self):
        sales_name = self.rep_sales_var.get().strip()
        if not sales_name:
            self.report_text.delete("1.0", "end")
            self.report_text.insert("1.0", "لا يوجد سيلز مسجل لعرض التقرير.")
            return
        person = next((s for s in self.manager.sales_team if s.name == sales_name), None)
        if not person:
            return
        txt = person.format_weekly_report_text(self.manager.clients, self.rep_week_var.get().strip())
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", txt)

    def save_report_to_txt(self):
        raw_name = self.rep_sales_var.get().strip() or "sales_report"
        safe_name = re.sub(r"[^\w\u0600-\u06FF-]+", "_", raw_name).strip("_") or "sales_report"
        content = self.report_text.get("1.0", "end").strip()
        if not content:
            messagebox.showwarning("تنبيه", "لا يوجد محتوى لحفظه.")
            return
        fname = f"weekly_report_{safe_name}_{date.today().isoformat()}.txt"
        with open(fname, "w", encoding="utf-8") as f:
            f.write(content)
        messagebox.showinfo("تم الحفظ", f"تم حفظ التقرير في الملف: {fname}")

if __name__ == "__main__":
    root = tk.Tk()
    app = RealEstateApp(root)
    root.mainloop()
    from datetime import date
import json
import os
import re
import shutil
import tkinter as tk
from tkinter import messagebox, ttk

# ==========================================
# 1. كلاس المشروع العقاري
# ==========================================
class BaseUnit:
    ALLOWED_STATUSES = [
        "تم الحجز",
        "الوحدة متاحة",
        "الوحدة غير متاحة",
        "العميل غير مهتم بالوحدة",
        "العميل لا يمتلك سعرها",
    ]
    ALLOWED_SYSTEMS = ["إيجار", "كاش", "تقسيط"]
    PROJECT_TYPES = ["أرض فاضية", "مصنع", "وحدة سكنية", "فيلا", "مزرعة"]
    NEIGHBORHOODS = ["1", "2", "3", "4"]
    EXTRA_PER_SIX_MONTHS = 50000

    def __init__(
        self,
        project_number,
        project_type,
        system_type,
        area,
        cash_price,
        client_status,
        neighborhood="1",
        installment_periods=1,
        size="",
        distinction="",
    ):
        self.project_number = str(project_number).strip()
        if not self.project_number:
            raise ValueError("رقم المشروع مطلوب.")

        self.project_type = str(project_type).strip()
        if self.project_type not in self.PROJECT_TYPES:
            raise ValueError(f"نوع المشروع غير مسموح: {self.project_type}")

        if system_type not in self.ALLOWED_SYSTEMS:
            raise ValueError(f"نظام السداد غير مسموح: {system_type}")
        self.system_type = system_type

        self.area = str(area).strip()
        if not self.area:
            raise ValueError("المنطقة مطلوبة.")

        self.size = str(size).strip()
        self.distinction = str(distinction).strip()

        self.cash_price = float(cash_price)
        if self.cash_price < 0:
            raise ValueError("السعر لا يمكن أن يكون سالباً.")

        self.neighborhood = str(neighborhood).strip()
        if self.neighborhood not in self.NEIGHBORHOODS:
            raise ValueError("المجاورة يجب أن تكون من 1 إلى 4.")

        self.installment_periods = int(installment_periods)
        if self.installment_periods < 1:
            raise ValueError("مدة التقسيط يجب أن تكون فترة واحدة على الأقل (6 شهور).")

        if client_status not in self.ALLOWED_STATUSES:
            raise ValueError(f"حالة غير مسموحة: {client_status}")
        
        self.client_status = client_status

    @property
    def unit_number(self):
        return self.project_number

    @property
    def unit_type(self):
        return self.project_type

    @property
    def installment_addition(self) -> float:
        if self.system_type == "تقسيط":
            return float(self.installment_periods * self.EXTRA_PER_SIX_MONTHS)
        return 0.0

    @property
    def price(self) -> float:
        return self.cash_price + self.installment_addition

    @property
    def installment_months(self) -> int:
        return self.installment_periods * 6

    @staticmethod
    def format_duration(periods: int) -> str:
        months = periods * 6
        if periods == 1:
            years_label = "نصف سنة"
        elif periods == 2:
            years_label = "سنة"
        elif periods == 4:
            years_label = "سنتان"
        elif periods % 2 == 0:
            years_label = f"{periods // 2} سنوات"
        else:
            years_label = f"{periods // 2} سنة ونصف"
        return f"{months} شهر ({years_label})"

    @property
    def installment_duration_label(self) -> str:
        if self.system_type != "تقسيط":
            return "—"
        return self.format_duration(self.installment_periods)

    def extra_details(self) -> list[str]:
        if self.system_type == "تقسيط":
            return [
                f"المدة: {self.installment_duration_label}",
                f"زيادة التقسيط: {self.installment_addition:,.0f} جنيه",
            ]
        return []

    def summary(self) -> str:
        return " | ".join(
            [
                f"رقم المشروع: {self.project_number}",
                f"نوع المشروع: {self.project_type}",
                f"النظام: {self.system_type}",
                f"المنطقة: {self.area}",
                f"المساحة: {self.size or '—'}",
                f"نقطة التمييز: {self.distinction or '—'}",
                f"المجاورة: {self.neighborhood}",
                f"السعر النهائي: {self.price:g}",
                f"الحالة: {self.client_status}",
                *self.extra_details(),
            ]
        )

    def to_dict(self) -> dict:
        return {
            "category": "project",
            "project_number": self.project_number,
            "project_type": self.project_type,
            "system_type": self.system_type,
            "area": self.area,
            "size": self.size,
            "distinction": self.distinction,
            "cash_price": self.cash_price,
            "client_status": self.client_status,
            "neighborhood": self.neighborhood,
            "installment_periods": self.installment_periods,
        }

# أسماء للتوافق مع أي استدعاءات قديمة
ResidentialUnit = BaseUnit
GardenUnit = BaseUnit

# ==========================================
# 2. كلاس العميل وكلاس السيلز + التقرير الأسبوعي
# ==========================================
class Client:
    INTEREST_OPTIONS = ["مهتم", "غير مهتم"]
    REASONS_NOT_INTERESTED = [
        "لا ينطبق (مهتم)",
        "مستني فلوس",
        "مش معاه فلوس",
        "مش عاجباه الشقة",
        "نظام التقسيط مش مناسب",
        "غير متوفر اللي العميل محتاجه",
        "غير ذلك",
    ]
    PAYMENT_SYSTEMS = ["كاش", "تقسيط", "كاش أو تقسيط"]

    def __init__(
        self,
        name: str,
        phone: str,
        budget: float,
        wanted_unit: str,
        purchase_probability: int,
        sales_name: str,
        interest_status: str = "مهتم",
        payment_system: str = "تقسيط",
        meeting_done: bool = False,
        not_interested_reason: str = "لا ينطبق (مهتم)",
        reason_notes: str = "",
        follow_up_date: str | None = None,
    ):
        self.name = str(name).strip()
        self.phone = str(phone).strip()
        self.budget = budget
        self.wanted_unit = str(wanted_unit).strip()
        self.purchase_probability = purchase_probability
        self.sales_name = str(sales_name).strip()
        if payment_system not in self.PAYMENT_SYSTEMS:
            raise ValueError(f"نظام سداد غير معروف: {payment_system}")
        self.payment_system = payment_system
        self.meeting_done = bool(meeting_done)
        self.interest_status = interest_status
        self.not_interested_reason = not_interested_reason
        self.reason_notes = str(reason_notes).strip()
        self.follow_up_date = follow_up_date or date.today().isoformat()

    @property
    def budget(self) -> float:
        return self._budget

    @budget.setter
    def budget(self, value: float):
        val = float(value)
        if val < 0:
            raise ValueError("الميزانية (معاه كام) لا يمكن أن تكون سالبة.")
        self._budget = val

    @property
    def purchase_probability(self) -> int:
        return self._purchase_probability

    @purchase_probability.setter
    def purchase_probability(self, value: int):
        val = int(value)
        if not (0 <= val <= 100):
            raise ValueError("نسبة الشراء يجب أن تكون بين 0 و 100.")
        self._purchase_probability = val

    @property
    def interest_status(self) -> str:
        return self._interest_status

    @interest_status.setter
    def interest_status(self, value: str):
        if value not in self.INTEREST_OPTIONS:
            raise ValueError("حالة الاهتمام يجب أن تكون (مهتم) أو (غير مهتم).")
        self._interest_status = value

    @property
    def not_interested_reason(self) -> str:
        return self._not_interested_reason

    @not_interested_reason.setter
    def not_interested_reason(self, value: str):
        if value not in self.REASONS_NOT_INTERESTED:
            raise ValueError(f"سبب غير معروف: {value}")
        if self.interest_status == "مهتم":
            self._not_interested_reason = "لا ينطبق (مهتم)"
        else:
            self._not_interested_reason = "غير ذلك" if value == "لا ينطبق (مهتم)" else value

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "phone": self.phone,
            "budget": self.budget,
            "wanted_unit": self.wanted_unit,
            "purchase_probability": self.purchase_probability,
            "sales_name": self.sales_name,
            "interest_status": self.interest_status,
            "payment_system": self.payment_system,
            "meeting_done": self.meeting_done,
            "not_interested_reason": self.not_interested_reason,
            "reason_notes": self.reason_notes,
            "follow_up_date": self.follow_up_date,
        }

class SalesPerson:
    def __init__(self, name: str, phone: str):
        self.name = str(name).strip()
        self.phone = str(phone).strip()

    def build_weekly_report(self, clients: list[Client], week_label: str | None = None) -> dict:
        week_str = week_label or f"أسبوع حتى {date.today().isoformat()}"
        my_clients = [c for c in clients if c.sales_name.lower() == self.name.lower()]

        interested_clients = [c for c in my_clients if c.interest_status == "مهتم"]
        not_interested_clients = [c for c in my_clients if c.interest_status == "غير مهتم"]
        meetings_count = sum(1 for c in my_clients if c.meeting_done)

        reason_counts = {
            "مش معاه فلوس": 0,
            "مستني فلوس": 0,
            "مش عاجباه الشقة": 0,
            "نظام التقسيط مش مناسب": 0,
            "غير متوفر اللي العميل محتاجه": 0,
            "غير ذلك": 0,
        }
        for c in not_interested_clients:
            r = c.not_interested_reason if c.not_interested_reason in reason_counts else "غير ذلك"
            reason_counts[r] += 1

        return {
            "sales_name": self.name,
            "phone": self.phone,
            "week_label": week_str,
            "interested_count": len(interested_clients),
            "not_interested_count": len(not_interested_clients),
            "meetings_count": meetings_count,
            "reasons": reason_counts,
        }

    def format_weekly_report_text(self, clients: list[Client], week_label: str | None = None) -> str:
        rep = self.build_weekly_report(clients, week_label)
        r = rep["reasons"]
        lines = [
            f"📊 التقرير الأسبوعي للسيلز: {rep['sales_name']} ({rep['phone']})",
            f"الفترة: {rep['week_label']}",
            "--------------------------------------------------",
            f"• كام عميل مهتم: {rep['interested_count']}",
            f"• كام عميل غير مهتم: {rep['not_interested_count']}",
            f"• كام ميتنج: {rep['meetings_count']}",
            "--------------------------------------------------",
            "أسباب عدم اهتمام العملاء:",
            f"  - مش معاه فلوس: {r['مش معاه فلوس']}",
            f"  - مستني فلوس: {r['مستني فلوس']}",
            f"  - مش عاجباه الشقة: {r['مش عاجباه الشقة']}",
            f"  - نظام التقسيط مش مناسب: {r['نظام التقسيط مش مناسب']}",
            f"  - غير متوفر اللي العميل محتاجه: {r['غير متوفر اللي العميل محتاجه']}",
            f"  - غير ذلك: {r['غير ذلك']}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {"name": self.name, "phone": self.phone}

# ==========================================
# 3. كلاس الإدارة الشامل (RealEstateManager) + JSON
# ==========================================
class RealEstateManager:
    def __init__(self, filename: str = "real_estate_system.json"):
        self.filename = filename
        self.units: list[BaseUnit] = []
        self.clients: list[Client] = []
        self.sales_team: list[SalesPerson] = []
        self.load_from_file()

    def add_unit(self, unit: BaseUnit):
        if any(u.project_number == unit.project_number for u in self.units):
            raise ValueError(f"رقم المشروع '{unit.project_number}' موجود بالفعل.")
        self.units.append(unit)
        self.save_to_file()

    def update_unit(self, old_project_number: str, updated_unit: BaseUnit):
        for i, u in enumerate(self.units):
            if u.project_number == old_project_number:
                if updated_unit.project_number != old_project_number and any(
                    other.project_number == updated_unit.project_number for other in self.units
                ):
                    raise ValueError(f"رقم المشروع '{updated_unit.project_number}' مستخدم لمشروع آخر.")
                self.units[i] = updated_unit
                self.save_to_file()
                return
        raise ValueError("المشروع غير موجود.")

    def delete_unit(self, project_number: str):
        self.units = [u for u in self.units if u.project_number != project_number]
        self.save_to_file()

    def search_units(self, keyword: str) -> list[BaseUnit]:
        q = keyword.strip().lower()
        if not q:
            return list(self.units)
        return [u for u in self.units if q in u.summary().lower()]

    def add_client(self, client: Client):
        if any(c.phone == client.phone for c in self.clients):
            raise ValueError(f"رقم تليفون العميل '{client.phone}' مسجل بالفعل.")
        self.clients.append(client)
        self.save_to_file()

    def update_client(self, old_phone: str, updated_client: Client):
        for i, c in enumerate(self.clients):
            if c.phone == old_phone:
                if updated_client.phone != old_phone and any(
                    other.phone == updated_client.phone for other in self.clients
                ):
                    raise ValueError(f"رقم التليفون '{updated_client.phone}' مسجل لعميل آخر.")
                self.clients[i] = updated_client
                self.save_to_file()
                return
        raise ValueError("العميل غير موجود.")

    def delete_client(self, phone: str):
        self.clients = [c for c in self.clients if c.phone != phone]
        self.save_to_file()

    def search_clients(self, keyword: str) -> list[Client]:
        q = keyword.strip().lower()
        if not q:
            return list(self.clients)
        return [
            c
            for c in self.clients
            if q in c.name.lower()
            or q in c.phone.lower()
            or q in c.wanted_unit.lower()
            or q in c.sales_name.lower()
            or q in c.interest_status.lower()
            or q in c.payment_system.lower()
            or q in c.not_interested_reason.lower()
            or q in c.reason_notes.lower()
        ]

    def add_sales(self, sales: SalesPerson):
        if any(s.name.lower() == sales.name.lower() for s in self.sales_team):
            raise ValueError(f"السيلز '{sales.name}' مسجل بالفعل.")
        self.sales_team.append(sales)
        self.save_to_file()

    def update_sales(self, old_name: str, updated_sales: SalesPerson):
        for i, s in enumerate(self.sales_team):
            if s.name.lower() == old_name.lower():
                if updated_sales.name.lower() != old_name.lower() and any(
                    other.name.lower() == updated_sales.name.lower() for other in self.sales_team
                ):
                    raise ValueError(f"الاسم '{updated_sales.name}' مستخدم لسيلز آخر.")
                self.sales_team[i] = updated_sales
                # تحديث اسم السيلز تلقائياً عند كل عملائه
                for client in self.clients:
                    if client.sales_name.lower() == old_name.lower():
                        client.sales_name = updated_sales.name
                self.save_to_file()
                return
        raise ValueError("السيلز غير موجود.")

    def delete_sales(self, name: str):
        self.sales_team = [s for s in self.sales_team if s.name.lower() != name.lower()]
        self.save_to_file()

    def save_to_file(self):
        payload = {
            "units": [u.to_dict() for u in self.units],
            "clients": [c.to_dict() for c in self.clients],
            "sales_team": [s.to_dict() for s in self.sales_team],
        }
        tmp_file = f"{self.filename}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, self.filename)

    def load_from_file(self):
        if not os.path.exists(self.filename):
            self._seed_defaults()
            return
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except (json.JSONDecodeError, OSError):
            backup_name = f"{self.filename}.corrupted_{date.today().isoformat()}.bak"
            shutil.copy2(self.filename, backup_name)
            self._seed_defaults()
            return

        self.units = []
        for item in payload.get("units", []):
            system_type = item.get("system_type", "كاش")
            if system_type == "بيع":
                system_type = "كاش"
            old_price = item.get("price", item.get("cash_price", 0))
            cash_price = item.get("cash_price", old_price)
            periods = item.get("installment_periods", 1)
            if "cash_price" not in item and system_type == "تقسيط":
                cash_price = max(0, float(old_price) - BaseUnit.EXTRA_PER_SIX_MONTHS)
            project_type = item.get("project_type", item.get("unit_type", "أرض فاضية"))
            if project_type not in BaseUnit.PROJECT_TYPES:
                project_type = "أرض فاضية"
            self.units.append(
                BaseUnit(
                    project_number=item.get("project_number", item.get("unit_number", "")),
                    project_type=project_type,
                    system_type=system_type,
                    area=item.get("area", ""),
                    size=item.get("size", ""),
                    distinction=item.get("distinction", ""),
                    cash_price=cash_price,
                    client_status=item.get("client_status", "الوحدة متاحة"),
                    neighborhood=item.get("neighborhood", "1"),
                    installment_periods=periods,
                )
            )

        self.clients = [
            Client(
                name=c["name"],
                phone=c["phone"],
                budget=c["budget"],
                wanted_unit=c["wanted_unit"],
                purchase_probability=c["purchase_probability"],
                sales_name=c["sales_name"],
                interest_status=c.get("interest_status", "مهتم"),
                payment_system=c.get("payment_system", "تقسيط"),
                meeting_done=c.get("meeting_done", False),
                not_interested_reason=c.get("not_interested_reason", "لا ينطبق (مهتم)"),
                reason_notes=c.get("reason_notes", ""),
                follow_up_date=c.get("follow_up_date"),
            )
            for c in payload.get("clients", [])
        ]

        self.sales_team = [SalesPerson(s["name"], s["phone"]) for s in payload.get("sales_team", [])]

    def _seed_defaults(self):
        self.units = [
            BaseUnit("101", "أرض فاضية", "تقسيط", "العاشر من رمضان", 1500000, "الوحدة متاحة", "1", 1),
            BaseUnit("102", "مصنع", "كاش", "العاشر من رمضان", 2100000, "تم الحجز", "2"),
            BaseUnit("103", "أرض فاضية", "إيجار", "التجمع", 15000, "الوحدة متاحة", "3"),
            BaseUnit("201", "مصنع", "تقسيط", "الشروق", 7000000, "الوحدة متاحة", "4", 2),
        ]
        self.sales_team = [
            SalesPerson("كريم", "01000000001"),
            SalesPerson("أحمد", "01000000002"),
            SalesPerson("سارة", "01000000003"),
        ]
        self.clients = [
            Client("محمود علي", "01111111111", 1600000, "أرض فاضية تقسيط بالعاشر", 85, "كريم", "مهتم", "تقسيط", True),
            Client("ياسر حسن", "01222222222", 2000000, "مصنع كاش", 70, "أحمد", "مهتم", "كاش", True),
            Client("منى طارق", "01555555555", 10000, "أرض إيجار", 15, "سارة", "غير مهتم", "كاش", False, "مش معاه فلوس"),
            Client(
                "طارق عادل",
                "01099998888",
                1800000,
                "مصنع تقسيط",
                20,
                "كريم",
                "غير مهتم",
                "تقسيط",
                False,
                "مستني فلوس",
                "هيستلم دفعة الشهر الجاي",
            ),
        ]
        self.save_to_file()

# ==========================================
# 4. الواجهة الرسومية بـ Tkinter (4 تبويبات)
# ==========================================
class RealEstateApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Real Estate Management System - نظام التسويق العقاري")
        self.root.geometry("1260x740")
        self.manager = RealEstateManager()

        self.selected_unit_num: str | None = None
        self.selected_client_phone: str | None = None
        self.selected_sales_name: str | None = None

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_units = ttk.Frame(self.notebook)
        self.tab_clients = ttk.Frame(self.notebook)
        self.tab_sales = ttk.Frame(self.notebook)
        self.tab_report = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_units, text="1. الوحدات العقارية")
        self.notebook.add(self.tab_clients, text="2. داتا العملاء")
        self.notebook.add(self.tab_sales, text="3. فريق السيلز")
        self.notebook.add(self.tab_report, text="4. التقرير الأسبوعي للسيلز")

        self._build_units_tab()
        self._build_clients_tab()
        self._build_sales_tab()
        self._build_report_tab()

        self.refresh_all()
        self._update_project_price()
        self._on_client_interest_change()

    def refresh_all(self):
        self.refresh_units_table()
        self.refresh_clients_table()
        self.refresh_sales_table()
        self.refresh_sales_dropdowns()
        self.generate_weekly_report()

    # ---------- تبويب 1: الوحدات العقارية (المشروعات) ----------
    def _build_units_tab(self):
        form = ttk.LabelFrame(self.tab_units, text="بيانات المشروع", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        self.u_num = tk.StringVar()
        self.u_type = tk.StringVar(value="أرض فاضية")
        self.u_sys = tk.StringVar(value="كاش")
        self.u_area = tk.StringVar()
        self.u_size = tk.StringVar()
        self.u_distinction = tk.StringVar()
        self.u_price = tk.StringVar()
        self.u_neighborhood = tk.StringVar(value="1")
        self.u_periods = tk.StringVar(value="1")
        self.u_duration_preview = tk.StringVar(value="—")
        self.u_installment_addition = tk.StringVar(value="0 جنيه")
        self.u_final_price = tk.StringVar(value="0 جنيه")
        self.u_status = tk.StringVar(value=BaseUnit.ALLOWED_STATUSES[1])

        ttk.Label(form, text="رقم المشروع:").grid(row=0, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_num, width=15).grid(row=0, column=1, padx=2, pady=4)

        ttk.Label(form, text="نوع المشروع:").grid(row=0, column=2, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_type,
            values=BaseUnit.PROJECT_TYPES,
            width=16,
            state="readonly",
        ).grid(row=0, column=3, padx=2, pady=4)

        ttk.Label(form, text="النظام:").grid(row=0, column=4, sticky="e", padx=2, pady=4)
        self.u_sys_combo = ttk.Combobox(
            form,
            textvariable=self.u_sys,
            values=BaseUnit.ALLOWED_SYSTEMS,
            width=12,
            state="readonly",
        )
        self.u_sys_combo.grid(row=0, column=5, padx=2, pady=4)
        self.u_sys_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_project_price())

        ttk.Label(form, text="المنطقة:").grid(row=0, column=6, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_area, width=18).grid(row=0, column=7, padx=2, pady=4)

        ttk.Label(form, text="المساحة:").grid(row=1, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_size, width=15).grid(row=1, column=1, padx=2, pady=4)

        ttk.Label(form, text="سعر الكاش / الإيجار / التقسيط:").grid(row=1, column=2, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_price, width=15).grid(row=1, column=3, padx=2, pady=4)
        self.u_price.trace_add("write", lambda *_: self._update_project_price())

        ttk.Label(form, text="المجاورة:").grid(row=1, column=4, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_neighborhood,
            values=BaseUnit.NEIGHBORHOODS,
            width=12,
            state="readonly",
        ).grid(row=1, column=5, padx=2, pady=4)

        ttk.Label(form, text="عدد فترات الـ 6 شهور:").grid(row=1, column=6, sticky="e", padx=2, pady=4)
        self.u_period_spin = tk.Spinbox(
            form,
            from_=1,
            to=40,
            textvariable=self.u_periods,
            width=8,
            command=self._update_project_price,
        )
        self.u_period_spin.grid(row=1, column=7, padx=2, pady=4)
        self.u_periods.trace_add("write", lambda *_: self._update_project_price())

        ttk.Label(form, text="نقطة التمييز:").grid(row=2, column=0, sticky="e", padx=2, pady=4)
        ttk.Entry(form, textvariable=self.u_distinction, width=50).grid(
            row=2, column=1, columnspan=5, sticky="w", padx=2, pady=4
        )

        ttk.Label(form, text="مدة التقسيط:").grid(row=2, column=6, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_duration_preview, width=20).grid(row=2, column=7, sticky="w", padx=2, pady=4)

        ttk.Label(form, text="زيادة التقسيط (50 ألف/6 شهور):").grid(row=3, column=0, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_installment_addition, width=18).grid(row=3, column=1, sticky="w", padx=2, pady=4)

        ttk.Label(form, text="السعر النهائي:").grid(row=3, column=2, sticky="e", padx=2, pady=4)
        ttk.Label(form, textvariable=self.u_final_price, width=18, font=("Arial", 10, "bold")).grid(
            row=3, column=3, sticky="w", padx=2, pady=4
        )

        ttk.Label(form, text="حالة المشروع:").grid(row=3, column=4, sticky="e", padx=2, pady=4)
        ttk.Combobox(
            form,
            textvariable=self.u_status,
            values=BaseUnit.ALLOWED_STATUSES,
            width=26,
            state="readonly",
        ).grid(row=3, column=5, columnspan=3, sticky="w", padx=2, pady=4)

        btns = ttk.Frame(self.tab_units)
        btns.pack(fill="x", padx=10, pady=4)
        ttk.Button(btns, text="إضافة مشروع", command=self.add_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="تعديل المحدد", command=self.update_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="حذف المحدد", command=self.delete_unit).pack(side="left", padx=2)
        ttk.Button(btns, text="تفريغ", command=self.clear_unit_form).pack(side="left", padx=2)

        ttk.Label(btns, text="بحث:").pack(side="left", padx=(20, 4))
        self.u_search = tk.StringVar()
        self.u_search.trace_add("write", lambda *_: self.refresh_units_table())
        ttk.Entry(btns, textvariable=self.u_search, width=28).pack(side="left", padx=2)

        cols = ("num", "type", "sys", "area", "size", "distinction", "neighborhood", "months", "cash_price", "price", "status")
        self.tree_units = ttk.Treeview(self.tab_units, columns=cols, show="headings")
        headers = {
            "num": "رقم المشروع",
            "type": "نوع المشروع",
            "sys": "النظام",
            "area": "المنطقة",
            "size": "المساحة",
            "distinction": "نقطة التمييز",
            "neighborhood": "المجاورة",
            "months": "مدة التقسيط",

            "cash_price": "سعر الكاش/الإيجار/التقسيط",
            "price": "السعر النهائي",
            "status": "الحالة",
        }
        widths = {
            "num": 100,
            "type": 110,
            "sys": 90,
            "area": 120,
            "size": 100,
            "distinction": 180,
            "neighborhood": 80,
            "months": 150,
            "cash_price": 130,
            "price": 130,
            "status": 160,
        }
        for c in cols:
            self.tree_units.heading(c, text=headers[c])
            self.tree_units.column(c, width=widths[c], anchor="center")
        self.tree_units.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_units.bind("<<TreeviewSelect>>", self.on_unit_select)

    def _update_project_price(self):
        is_installment = self.u_sys.get() == "تقسيط"
        if hasattr(self, "u_period_spin"):
            self.u_period_spin.configure(state="normal" if is_installment else "disabled")
        try:
            base = float(self.u_price.get() or 0)
            periods = max(1, int(self.u_periods.get() or 1))
            if is_installment:
                addition = periods * BaseUnit.EXTRA_PER_SIX_MONTHS
                self.u_duration_preview.set(BaseUnit.format_duration(periods))
            else:
                addition = 0
                self.u_duration_preview.set("—")
            final = base + addition
            self.u_installment_addition.set(f"{addition:,.0f} جنيه")
            self.u_final_price.set(f"{final:,.0f} جنيه")
        except ValueError:
            self.u_duration_preview.set("—")
            self.u_installment_addition.set("—")
            self.u_final_price.set("أدخل أرقاماً صحيحة")

    def _get_unit_from_form(self) -> BaseUnit:
        number = self.u_num.get().strip()
        area = self.u_area.get().strip()
        if not number or not area:
            raise ValueError("يرجى إدخال رقم المشروع والمنطقة.")
        try:
            price = float(self.u_price.get().strip())
            periods = int(self.u_periods.get().strip() or "1")
        except ValueError:
            raise ValueError("السعر وعدد فترات التقسيط يجب أن يكونا أرقاماً صحيحة.")
        return BaseUnit(
            project_number=number,
            project_type=self.u_type.get(),
            system_type=self.u_sys.get(),
            area=area,
            size=self.u_size.get().strip(),
            distinction=self.u_distinction.get().strip(),
            cash_price=price,
            client_status=self.u_status.get(),
            neighborhood=self.u_neighborhood.get(),
            installment_periods=periods,
        )

    def add_unit(self):
        try:
            self.manager.add_unit(self._get_unit_from_form())
            self.refresh_units_table()
            self.clear_unit_form()
            messagebox.showinfo("تم", "تمت إضافة المشروع.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_unit(self):
        if not self.selected_unit_num:
            messagebox.showwarning("تنبيه", "اختر مشروعاً من الجدول أولاً.")
            return
        try:
            self.manager.update_unit(self.selected_unit_num, self._get_unit_from_form())
            self.refresh_units_table()
            self.clear_unit_form()
            messagebox.showinfo("تم", "تم تعديل المشروع.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_unit(self):
        if not self.selected_unit_num:
            messagebox.showwarning("تنبيه", "اختر مشروعاً من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", f"حذف المشروع {self.selected_unit_num}؟"):
            self.manager.delete_unit(self.selected_unit_num)
            self.refresh_units_table()
            self.clear_unit_form()

    def on_unit_select(self, _e):
        sel = self.tree_units.selection()
        if not sel:
            return
        number = str(self.tree_units.item(sel[0], "values")[0])
        project = next((x for x in self.manager.units if x.project_number == number), None)
        if not project:
            return
        self.selected_unit_num = project.project_number
        self.u_num.set(project.project_number)
        self.u_type.set(project.project_type)
        self.u_sys.set(project.system_type)
        self.u_area.set(project.area)
        self.u_size.set(project.size)
        self.u_distinction.set(project.distinction)
        self.u_price.set(f"{project.cash_price:g}")
        self.u_neighborhood.set(project.neighborhood)
        self.u_periods.set(str(project.installment_periods))
        self.u_status.set(project.client_status)
        self._update_project_price()

    def clear_unit_form(self):
        self.selected_unit_num = None
        for var in (self.u_num, self.u_area, self.u_size, self.u_distinction, self.u_price):
            var.set("")
        self.u_type.set("أرض فاضية")
        self.u_sys.set("كاش")
        self.u_neighborhood.set("1")
        self.u_periods.set("1")
        self.u_status.set(BaseUnit.ALLOWED_STATUSES[1])
        self._update_project_price()

    def refresh_units_table(self):
        for r in self.tree_units.get_children():
            self.tree_units.delete(r)
        for project in self.manager.search_units(self.u_search.get()):
            self.tree_units.insert(
                "",
                "end",
                values=(
                    project.project_number,
                    project.project_type,
                    project.system_type,
                    project.area,
                    project.size,
                    project.distinction,
                    project.neighborhood,
                    project.installment_duration_label,
                    f"{project.cash_price:,.0f}",
                    f"{project.price:,.0f}",
                    project.client_status,
                ),
            )

    # ---------- تبويب 2: داتا العملاء ----------
    def _build_clients_tab(self):
        form = ttk.LabelFrame(self.tab_clients, text="بيانات ومتابعة العميل", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        ttk.Label(form, text="اسم العميل:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.c_name = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_name, width=18).grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(form, text="رقم التليفون:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.c_phone = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_phone, width=16).grid(row=0, column=3, padx=4, pady=4)

        ttk.Label(form, text="معاه كام:").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        self.c_budget = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_budget, width=15).grid(row=0, column=5, padx=4, pady=4)

        ttk.Label(form, text="نسبة الشراء (%):").grid(row=0, column=6, sticky="w", padx=4, pady=4)
        self.c_prob = tk.StringVar(value="50")
        ttk.Entry(form, textvariable=self.c_prob, width=10).grid(row=0, column=7, padx=4, pady=4)

        ttk.Label(form, text="عايز إيه:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.c_want = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_want, width=24).grid(row=1, column=1, columnspan=2, sticky="w", padx=4, pady=4)

        ttk.Label(form, text="نظام السداد:").grid(row=1, column=3, sticky="w", padx=4, pady=4)
        self.c_pay = tk.StringVar(value="تقسيط")
        ttk.Combobox(
            form,
            textvariable=self.c_pay,
            values=Client.PAYMENT_SYSTEMS,
            width=14,
            state="readonly",
        ).grid(row=1, column=4, padx=4, pady=4)

        ttk.Label(form, text="السيلز:").grid(row=1, column=5, sticky="w", padx=4, pady=4)
        self.c_sales = tk.StringVar()
        self.c_sales_combo = ttk.Combobox(form, textvariable=self.c_sales, width=16)
        self.c_sales_combo.grid(row=1, column=6, columnspan=2, sticky="w", padx=4, pady=4)

        self.c_meeting = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="تم عمل ميتنج", variable=self.c_meeting).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=4, pady=4
        )

        ttk.Label(form, text="الحالة:").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        self.c_interest = tk.StringVar(value="مهتم")
        self.c_interest_combo = ttk.Combobox(
            form,
            textvariable=self.c_interest,
            values=Client.INTEREST_OPTIONS,
            width=12,
            state="readonly",
        )
        self.c_interest_combo.grid(row=2, column=3, padx=4, pady=4)
        self.c_interest_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_client_interest_change())

        ttk.Label(form, text="لو غير مهتم - السبب:").grid(row=2, column=4, sticky="w", padx=4, pady=4)
        self.c_reason = tk.StringVar(value=Client.REASONS_NOT_INTERESTED[0])
        self.c_reason_combo = ttk.Combobox(
            form,
            textvariable=self.c_reason,
            values=Client.REASONS_NOT_INTERESTED,
            width=26,
            state="readonly",
        )
        self.c_reason_combo.grid(row=2, column=5, columnspan=3, sticky="w", padx=4, pady=4)

        ttk.Label(form, text="ملاحظات السبب:").grid(row=3, column=0, sticky="w", padx=4, pady=4)
        self.c_notes = tk.StringVar()
        ttk.Entry(form, textvariable=self.c_notes, width=60).grid(
            row=3, column=1, columnspan=6, sticky="w", padx=4, pady=4
        )

        btns = ttk.Frame(self.tab_clients)
        btns.pack(fill="x", padx=10, pady=4)
        ttk.Button(btns, text="إضافة عميل", command=self.add_client).pack(side="left", padx=4)
        ttk.Button(btns, text="تعديل المحدد", command=self.update_client).pack(side="left", padx=4)
        ttk.Button(btns, text="حذف المحدد", command=self.delete_client).pack(side="left", padx=4)
        ttk.Button(btns, text="تفريغ", command=self.clear_client_form).pack(side="left", padx=4)

        ttk.Label(btns, text="بحث:").pack(side="left", padx=(20, 4))
        self.c_search = tk.StringVar()
        self.c_search.trace_add("write", lambda *_: self.refresh_clients_table())
        ttk.Entry(btns, textvariable=self.c_search, width=28).pack(side="left", padx=4)

        cols = ("name", "phone", "budget", "want", "pay", "prob", "sales", "meeting", "interest", "reason")
        self.tree_clients = ttk.Treeview(self.tab_clients, columns=cols, show="headings")
        headers = {
            "name": "العميل",
            "phone": "التليفون",
            "budget": "معاه كام",
            "want": "عايز إيه",
            "pay": "النظام",
            "prob": "نسبة الشراء",
            "sales": "السيلز",
            "meeting": "ميتنج",
            "interest": "الحالة",
            "reason": "سبب عدم الاهتمام",
        }
        widths = {
            "name": 115,
            "phone": 105,
            "budget": 95,
            "want": 140,
            "pay": 90,
            "prob": 85,
            "sales": 90,
            "meeting": 65,
            "interest": 80,
            "reason": 190,
        }
        for c in cols:
            self.tree_clients.heading(c, text=headers[c])
            self.tree_clients.column(c, width=widths[c], anchor="center")
        self.tree_clients.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_clients.bind("<<TreeviewSelect>>", self.on_client_select)

    def _on_client_interest_change(self):
        if self.c_interest.get() == "مهتم":
            self.c_reason.set(Client.REASONS_NOT_INTERESTED[0])
            self.c_reason_combo.configure(state="disabled")
        else:
            self.c_reason_combo.configure(state="readonly")
            if self.c_reason.get() == Client.REASONS_NOT_INTERESTED[0]:
                self.c_reason.set("مستني فلوس")

    def _get_client_from_form(self) -> Client:
        name = self.c_name.get().strip()
        phone = self.c_phone.get().strip()
        want = self.c_want.get().strip()
        sales = self.c_sales.get().strip()
        interest = self.c_interest.get().strip()
        pay = self.c_pay.get().strip()
        reason = self.c_reason.get().strip()
        notes = self.c_notes.get().strip()

        if not name or not phone or not want or not sales:
            raise ValueError("يرجى ملء اسم العميل، التليفون، الطلب، واسم السيلز.")
        try:
            budget = float(self.c_budget.get().strip())
            prob = int(self.c_prob.get().strip())
        except ValueError:
            raise ValueError("الميزانية ونسبة الشراء يجب أن تكونا أرقاماً صحيحة.")

        return Client(
            name=name,
            phone=phone,
            budget=budget,
            wanted_unit=want,
            purchase_probability=prob,
            sales_name=sales,
            interest_status=interest,
            payment_system=pay,
            meeting_done=self.c_meeting.get(),
            not_interested_reason=reason,
            reason_notes=notes,
        )

    def add_client(self):
        try:
            self.manager.add_client(self._get_client_from_form())
            self.refresh_all()
            self.clear_client_form()
            messagebox.showinfo("تم", "تمت إضافة العميل.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_client(self):
        if not self.selected_client_phone:
            messagebox.showwarning("تنبيه", "اختر عميلاً من الجدول أولاً.")
            return
        try:
            self.manager.update_client(self.selected_client_phone, self._get_client_from_form())
            self.refresh_all()
            self.clear_client_form()
            messagebox.showinfo("تم", "تم تعديل بيانات العميل.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_client(self):
        if not self.selected_client_phone:
            messagebox.showwarning("تنبيه", "اختر عميلاً من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", "حذف العميل المحدد؟"):
            self.manager.delete_client(self.selected_client_phone)
            self.refresh_all()
            self.clear_client_form()

    def on_client_select(self, _e):
        sel = self.tree_clients.selection()
        if not sel:
            return
        phone = str(self.tree_clients.item(sel[0], "values")[1])
        c = next((x for x in self.manager.clients if x.phone == phone), None)
        if not c:
            return
        self.selected_client_phone = c.phone
        self.c_name.set(c.name)
        self.c_phone.set(c.phone)
        self.c_budget.set(f"{c.budget:g}")
        self.c_want.set(c.wanted_unit)
        self.c_pay.set(c.payment_system)
        self.c_prob.set(str(c.purchase_probability))
        self.c_sales.set(c.sales_name)
        self.c_meeting.set(c.meeting_done)
        self.c_interest.set(c.interest_status)
        self.c_reason.set(c.not_interested_reason)
        self.c_notes.set(c.reason_notes)
        self._on_client_interest_change()

    def clear_client_form(self):
        self.selected_client_phone = None
        for v in (self.c_name, self.c_phone, self.c_budget, self.c_want, self.c_notes):
            v.set("")
        names = [s.name for s in self.manager.sales_team]
        self.c_sales.set(names[0] if names else "")
        self.c_pay.set("تقسيط")
        self.c_prob.set("50")
        self.c_meeting.set(False)
        self.c_interest.set("مهتم")
        self.c_reason.set(Client.REASONS_NOT_INTERESTED[0])
        self._on_client_interest_change()

    def refresh_clients_table(self):
        for r in self.tree_clients.get_children():
            self.tree_clients.delete(r)
        for c in self.manager.search_clients(self.c_search.get()):
            meet_str = "نعم" if c.meeting_done else "لا"
            reason_display = c.not_interested_reason
            if c.interest_status == "غير مهتم" and c.reason_notes:
                reason_display = f"{reason_display} ({c.reason_notes})"
            self.tree_clients.insert(
                "",
                "end",
                values=(
                    c.name,
                    c.phone,
                    f"{c.budget:,.0f}",
                    c.wanted_unit,
                    c.payment_system,
                    f"{c.purchase_probability}%",
                    c.sales_name,
                    meet_str,
                    c.interest_status,
                    reason_display,
                ),
            )

    # ---------- تبويب 3: فريق السيلز ----------
    def _build_sales_tab(self):
        form = ttk.LabelFrame(self.tab_sales, text="بيانات السيلز", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        ttk.Label(form, text="اسم السيلز:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.s_name = tk.StringVar()
        ttk.Entry(form, textvariable=self.s_name, width=22).grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(form, text="رقم تليفونه:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.s_phone = tk.StringVar()
        ttk.Entry(form, textvariable=self.s_phone, width=20).grid(row=0, column=3, padx=4, pady=4)

        ttk.Button(form, text="إضافة سيلز", command=self.add_sales).grid(row=0, column=4, padx=6)
        ttk.Button(form, text="تعديل المحدد", command=self.update_sales).grid(row=0, column=5, padx=6)
        ttk.Button(form, text="حذف المحدد", command=self.delete_sales).grid(row=0, column=6, padx=6)

        cols = ("name", "phone", "interested", "not_interested", "meetings")
        self.tree_sales = ttk.Treeview(self.tab_sales, columns=cols, show="headings")
        headers = {
            "name": "اسم السيلز",
            "phone": "رقم التليفون",
            "interested": "عملاء مهتمون",
            "not_interested": "عملاء غير مهتمين",
            "meetings": "عدد الميتنجات",
        }
        for c in cols:
            self.tree_sales.heading(c, text=headers[c])
            self.tree_sales.column(c, width=170, anchor="center")
        self.tree_sales.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree_sales.bind("<<TreeviewSelect>>", self.on_sales_select)

    def add_sales(self):
        try:
            name, phone = self.s_name.get().strip(), self.s_phone.get().strip()
            if not name or not phone:
                raise ValueError("يرجى إدخال اسم السيلز ورقم تليفونه.")
            self.manager.add_sales(SalesPerson(name, phone))
            self.refresh_all()
            self.s_name.set("")
            self.s_phone.set("")
            messagebox.showinfo("تم", "تمت إضافة السيلز.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def update_sales(self):
        if not self.selected_sales_name:
            messagebox.showwarning("تنبيه", "اختر سيلز من الجدول أولاً.")
            return
        try:
            name, phone = self.s_name.get().strip(), self.s_phone.get().strip()
            if not name or not phone:
                raise ValueError("يرجى إدخال الاسم ورقم التليفون.")
            self.manager.update_sales(self.selected_sales_name, SalesPerson(name, phone))
            self.refresh_all()
            self.selected_sales_name = None
            self.s_name.set("")
            self.s_phone.set("")
            messagebox.showinfo("تم", "تم تعديل بيانات السيلز وتحديث عملائه.")
        except Exception as e:
            messagebox.showerror("خطأ", str(e))

    def delete_sales(self):
        if not self.selected_sales_name:
            messagebox.showwarning("تنبيه", "اختر سيلز من الجدول أولاً.")
            return
        if messagebox.askyesno("تأكيد", f"حذف السيلز {self.selected_sales_name}؟"):
            self.manager.delete_sales(self.selected_sales_name)
            self.refresh_all()
            self.selected_sales_name = None
            self.s_name.set("")
            self.s_phone.set("")

    def on_sales_select(self, _e):
        sel = self.tree_sales.selection()
        if not sel:
            return
        vals = self.tree_sales.item(sel[0], "values")
        self.selected_sales_name = str(vals[0])
        self.s_name.set(str(vals[0]))
        self.s_phone.set(str(vals[1]))

    def refresh_sales_table(self):
        for r in self.tree_sales.get_children():
            self.tree_sales.delete(r)
        for s in self.manager.sales_team:
            rep = s.build_weekly_report(self.manager.clients)
            self.tree_sales.insert(
                "",
                "end",
                values=(
                    s.name,
                    s.phone,
                    rep["interested_count"],
                    rep["not_interested_count"],
                    rep["meetings_count"],
                ),
            )

    def refresh_sales_dropdowns(self):
        names = [s.name for s in self.manager.sales_team]
        self.c_sales_combo["values"] = names
        if names and not self.c_sales.get().strip():
            self.c_sales.set(names[0])

        self.rep_sales_combo["values"] = names
        if names and self.rep_sales_var.get() not in names:
            self.rep_sales_var.set(names[0])

    # ---------- تبويب 4: التقرير الأسبوعي للسيلز ----------
    def _build_report_tab(self):
        top = ttk.LabelFrame(self.tab_report, text="إعداد التقرير الأسبوعي", padding=10)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Label(top, text="اختر السيلز:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.rep_sales_var = tk.StringVar()
        self.rep_sales_combo = ttk.Combobox(top, textvariable=self.rep_sales_var, width=22, state="readonly")
        self.rep_sales_combo.grid(row=0, column=1, padx=4, pady=4)
        self.rep_sales_combo.bind("<<ComboboxSelected>>", lambda _e: self.generate_weekly_report())

        ttk.Label(top, text="وصف الأسبوع:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.rep_week_var = tk.StringVar(value=f"أسبوع {date.today().isoformat()}")
        ttk.Entry(top, textvariable=self.rep_week_var, width=25).grid(row=0, column=3, padx=4, pady=4)

        ttk.Button(top, text="تحديث التقرير", command=self.generate_weekly_report).grid(row=0, column=4, padx=6)
        ttk.Button(top, text="حفظ التقرير كملف نصي", command=self.save_report_to_txt).grid(row=0, column=5, padx=6)

        self.report_text = tk.Text(self.tab_report, height=22, font=("Arial", 12), padx=12, pady=12)
        self.report_text.pack(fill="both", expand=True, padx=10, pady=8)

    def generate_weekly_report(self):
        sales_name = self.rep_sales_var.get().strip()
        if not sales_name:
            self.report_text.delete("1.0", "end")
            self.report_text.insert("1.0", "لا يوجد سيلز مسجل لعرض التقرير.")
            return
        person = next((s for s in self.manager.sales_team if s.name == sales_name), None)
        if not person:
            return
        txt = person.format_weekly_report_text(self.manager.clients, self.rep_week_var.get().strip())
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", txt)

    def save_report_to_txt(self):
        raw_name = self.rep_sales_var.get().strip() or "sales_report"
        safe_name = re.sub(r"[^\w\u0600-\u06FF-]+", "_", raw_name).strip("_") or "sales_report"
        content = self.report_text.get("1.0", "end").strip()
        if not content:
            messagebox.showwarning("تنبيه", "لا يوجد محتوى لحفظه.")
            return
        fname = f"weekly_report_{safe_name}_{date.today().isoformat()}.txt"
        with open(fname, "w", encoding="utf-8") as f:
            f.write(content)
        messagebox.showinfo("تم الحفظ", f"تم حفظ التقرير في الملف: {fname}")

if __name__ == "__main__":
    root = tk.Tk()
    app = RealEstateApp(root)
    root.mainloop() 