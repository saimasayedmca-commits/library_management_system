"""Frontend-only runner (in-memory sample data, no MySQL server required).

Usage:
    python frontend_demo.py web       # Starts Flask web frontend on http://localhost:5000
    python frontend_demo.py desktop   # Starts CustomTkinter desktop frontend
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal

import database
from exceptions import BusinessRuleError
from security import hash_password, verify_password


def install_in_memory_backend() -> None:
    """Patch repository classes with stateful in-memory sample data for frontend preview."""
    today = date.today()
    now = datetime.now()

    settings_store = {
        "fine_per_day": "2.00",
        "loan_period_days": "14",
        "max_books_per_student": "3",
        "theme": "Light",
    }

    users_store = [
        {"user_id": 1, "username": "admin", "password_hash": hash_password("Admin@123"),
         "full_name": "Library Administrator", "role": "Admin", "created_at": now - timedelta(days=120)},
        {"user_id": 2, "username": "meera.lib", "password_hash": hash_password("Lib@12345"),
         "full_name": "Meera Krishnan", "role": "Librarian", "created_at": now - timedelta(days=45)},
    ]

    categories_store = [
        {"category_id": 1, "category_name": "Computer Science"},
        {"category_id": 2, "category_name": "Mathematics"},
        {"category_id": 3, "category_name": "Physics"},
        {"category_id": 4, "category_name": "Fiction"},
        {"category_id": 5, "category_name": "Management"},
        {"category_id": 6, "category_name": "Electronics"},
    ]

    books_store = [
        {"book_id": 1, "isbn": "9780262033848", "title": "Introduction to Algorithms",
         "author": "Thomas H. Cormen", "publisher": "MIT Press", "category_id": 1,
         "publication_year": 2009, "total_quantity": 5, "available_quantity": 4},
        {"book_id": 2, "isbn": "9780132350884", "title": "Clean Code",
         "author": "Robert C. Martin", "publisher": "Prentice Hall", "category_id": 1,
         "publication_year": 2008, "total_quantity": 4, "available_quantity": 3},
        {"book_id": 3, "isbn": "9780134685991", "title": "Effective Java",
         "author": "Joshua Bloch", "publisher": "Addison-Wesley", "category_id": 1,
         "publication_year": 2018, "total_quantity": 3, "available_quantity": 2},
        {"book_id": 4, "isbn": "9780073383095", "title": "Discrete Mathematics",
         "author": "Kenneth H. Rosen", "publisher": "McGraw-Hill", "category_id": 2,
         "publication_year": 2011, "total_quantity": 3, "available_quantity": 3},
        {"book_id": 5, "isbn": "9780070529199", "title": "Concepts of Modern Physics",
         "author": "Arthur Beiser", "publisher": "McGraw-Hill", "category_id": 3,
         "publication_year": 2002, "total_quantity": 3, "available_quantity": 3},
        {"book_id": 6, "isbn": "9788185986173", "title": "The Guide",
         "author": "R. K. Narayan", "publisher": "Indian Thought", "category_id": 4,
         "publication_year": 1958, "total_quantity": 2, "available_quantity": 0},
        {"book_id": 7, "isbn": "9780134527604", "title": "Management",
         "author": "Stephen P. Robbins", "publisher": "Pearson", "category_id": 5,
         "publication_year": 2017, "total_quantity": 3, "available_quantity": 2},
        {"book_id": 8, "isbn": "9780199339136", "title": "Microelectronic Circuits",
         "author": "Adel S. Sedra", "publisher": "Oxford University Press", "category_id": 6,
         "publication_year": 2014, "total_quantity": 3, "available_quantity": 3},
        {"book_id": 9, "isbn": "9781491946008", "title": "Fluent Python",
         "author": "Luciano Ramalho", "publisher": "O'Reilly Media", "category_id": 1,
         "publication_year": 2015, "total_quantity": 4, "available_quantity": 4},
    ]

    students_store = [
        {"student_id": 1, "full_name": "Aarav Sharma", "roll_number": "MCA2401",
         "department": "Computer Applications", "course": "MCA", "semester": 2,
         "phone": "9876543210", "email": "aarav.sharma@example.com", "registration_date": today - timedelta(days=120)},
        {"student_id": 2, "full_name": "Priya Nair", "roll_number": "MCA2402",
         "department": "Computer Applications", "course": "MCA", "semester": 2,
         "phone": "9876543211", "email": "priya.nair@example.com", "registration_date": today - timedelta(days=118)},
        {"student_id": 3, "full_name": "Rahul Verma", "roll_number": "MCA2403",
         "department": "Computer Applications", "course": "MCA", "semester": 4,
         "phone": "9876543212", "email": "rahul.verma@example.com", "registration_date": today - timedelta(days=115)},
        {"student_id": 4, "full_name": "Ananya Gupta", "roll_number": "BCA2301",
         "department": "Computer Applications", "course": "BCA", "semester": 5,
         "phone": "9123456780", "email": "ananya.gupta@example.com", "registration_date": today - timedelta(days=90)},
        {"student_id": 5, "full_name": "Neha Kulkarni", "roll_number": "MBA2401",
         "department": "Management", "course": "MBA", "semester": 2,
         "phone": "9123456784", "email": "neha.kulkarni@example.com", "registration_date": today - timedelta(days=80)},
    ]

    issues_store = [
        {"issue_id": 1, "student_id": 2, "book_id": 1, "issue_date": today - timedelta(days=35),
         "due_date": today - timedelta(days=21), "status": "Returned", "issued_by": 1,
         "created_at": now - timedelta(days=35)},
        {"issue_id": 2, "student_id": 3, "book_id": 2, "issue_date": today - timedelta(days=40),
         "due_date": today - timedelta(days=26), "status": "Returned", "issued_by": 2,
         "created_at": now - timedelta(days=40)},
        {"issue_id": 3, "student_id": 1, "book_id": 1, "issue_date": today - timedelta(days=5),
         "due_date": today + timedelta(days=9), "status": "Issued", "issued_by": 1,
         "created_at": now - timedelta(days=5)},
        {"issue_id": 4, "student_id": 1, "book_id": 2, "issue_date": today - timedelta(days=20),
         "due_date": today - timedelta(days=6), "status": "Issued", "issued_by": 1,
         "created_at": now - timedelta(days=20)},
        {"issue_id": 5, "student_id": 2, "book_id": 3, "issue_date": today - timedelta(days=3),
         "due_date": today + timedelta(days=11), "status": "Issued", "issued_by": 2,
         "created_at": now - timedelta(days=3)},
        {"issue_id": 6, "student_id": 4, "book_id": 6, "issue_date": today - timedelta(days=18),
         "due_date": today - timedelta(days=4), "status": "Issued", "issued_by": 1,
         "created_at": now - timedelta(days=18)},
        {"issue_id": 7, "student_id": 5, "book_id": 7, "issue_date": today - timedelta(days=25),
         "due_date": today - timedelta(days=11), "status": "Issued", "issued_by": 2,
         "created_at": now - timedelta(days=25)},
    ]

    returns_store = [
        {"return_id": 1, "issue_id": 1, "return_date": today - timedelta(days=15),
         "days_overdue": 6, "fine_amount": Decimal("12.00"), "processed_by": 1,
         "created_at": now - timedelta(days=15)},
        {"return_id": 2, "issue_id": 2, "return_date": today - timedelta(days=18),
         "days_overdue": 8, "fine_amount": Decimal("16.00"), "processed_by": 2,
         "created_at": now - timedelta(days=18)},
    ]

    fines_store = [
        {"fine_id": 1, "return_id": 1, "student_id": 2, "amount": Decimal("12.00"),
         "status": "Paid", "payment_date": now - timedelta(days=15),
         "payment_method": "UPI", "collected_by": 1},
        {"fine_id": 2, "return_id": 2, "student_id": 3, "amount": Decimal("16.00"),
         "status": "Pending", "payment_date": None,
         "payment_method": None, "collected_by": None},
    ]

    def _find(seq, key, val):
        return next((x for x in seq if x[key] == val), None)

    def _next_id(seq, key):
        return max((x[key] for x in seq), default=0) + 1

    def _user_name(uid):
        u = _find(users_store, "user_id", uid)
        return u["full_name"] if u else "System"

    def _cat_name(cid):
        c = _find(categories_store, "category_id", cid)
        return c["category_name"] if c else ""

    # ---- Database ----
    database.Database.test_connection = classmethod(lambda cls: None)
    database.Database.health_check = classmethod(lambda cls: {"ok": True, "latency_ms": 0.1, "mode": "frontend-demo"})
    database.Database.fetch_all = classmethod(lambda cls, sql, params=(): [
        {"student_id": s["student_id"], "roll_number": s["roll_number"], "full_name": s["full_name"]}
        for s in sorted(students_store, key=lambda x: x["full_name"])
    ])

    # ---- SettingsRepo ----
    database.SettingsRepo.get_all = staticmethod(lambda: dict(settings_store))
    database.SettingsRepo.set_many = staticmethod(lambda vals: settings_store.update({k: str(v) for k, v in vals.items()}))
    database.SettingsRepo.fine_per_day = staticmethod(lambda: Decimal(settings_store["fine_per_day"]))

    # ---- UserRepo ----
    def _auth(username, password):
        target = (username or "").strip().lower()
        u = next((x for x in users_store if x["username"].lower() == target), None)
        if u and verify_password(password, u["password_hash"]):
            return {k: v for k, v in u.items() if k != "password_hash"}
        return None

    def _list_users(term=None):
        q = (term or "").strip().lower()
        out = []
        for u in users_store:
            if q and q not in u["username"].lower() and q not in u["full_name"].lower() and q not in u["role"].lower():
                continue
            out.append({
                "user_id": u["user_id"], "username": u["username"], "full_name": u["full_name"],
                "role": u["role"], "created_at": u["created_at"],
                "issued_count": sum(1 for i in issues_store if i["issued_by"] == u["user_id"]),
                "returns_count": sum(1 for r in returns_store if r["processed_by"] == u["user_id"]),
                "fines_count": sum(1 for f in fines_store if f["collected_by"] == u["user_id"]),
            })
        return out

    def _add_user(data):
        if any(u["username"] == data["username"] for u in users_store):
            raise BusinessRuleError("This username already exists.")
        uid = _next_id(users_store, "user_id")
        users_store.append({
            "user_id": uid, "username": data["username"], "password_hash": hash_password(data["password"]),
            "full_name": data["full_name"], "role": data["role"], "created_at": datetime.now(),
        })
        return uid

    def _update_user(user_id, data):
        u = _find(users_store, "user_id", user_id)
        if not u:
            raise BusinessRuleError("This user no longer exists.")
        if any(x["username"] == data["username"] and x["user_id"] != user_id for x in users_store):
            raise BusinessRuleError("This username already exists.")
        u.update({"username": data["username"], "full_name": data["full_name"], "role": data["role"]})

    def _reset_pw(user_id, new_pw):
        u = _find(users_store, "user_id", user_id)
        if not u:
            raise BusinessRuleError("This user no longer exists.")
        u["password_hash"] = hash_password(new_pw)

    def _delete_user(user_id, current_user_id):
        if user_id == current_user_id:
            raise BusinessRuleError("You cannot delete the currently signed-in account.")
        u = _find(users_store, "user_id", user_id)
        if not u:
            raise BusinessRuleError("This user no longer exists.")
        users_store.remove(u)

    def _change_pw(user_id, current_pw, new_pw):
        u = _find(users_store, "user_id", user_id)
        if not u or not verify_password(current_pw, u["password_hash"]):
            raise BusinessRuleError("The current password is incorrect.")
        u["password_hash"] = hash_password(new_pw)

    database.UserRepo.authenticate = staticmethod(_auth)
    database.UserRepo.list = classmethod(lambda cls, term=None: _list_users(term))
    database.UserRepo.add = classmethod(lambda cls, data: _add_user(data))
    database.UserRepo.update = classmethod(lambda cls, uid, data: _update_user(uid, data))
    database.UserRepo.reset_password = staticmethod(_reset_pw)
    database.UserRepo.delete = staticmethod(_delete_user)
    database.UserRepo.change_password = staticmethod(_change_pw)

    # ---- CategoryRepo ----
    def _cats():
        return sorted(
            [{"category_id": c["category_id"], "category_name": c["category_name"],
              "book_count": sum(1 for b in books_store if b["category_id"] == c["category_id"])}
             for c in categories_store],
            key=lambda x: x["category_name"],
        )

    def _add_cat(name):
        if any(c["category_name"].lower() == name.lower() for c in categories_store):
            raise BusinessRuleError("This category already exists.")
        cid = _next_id(categories_store, "category_id")
        categories_store.append({"category_id": cid, "category_name": name})
        return cid

    def _rename_cat(cid, name):
        c = _find(categories_store, "category_id", cid)
        if not c:
            raise BusinessRuleError("This category no longer exists.")
        c["category_name"] = name

    def _del_cat(cid):
        if any(b["category_id"] == cid for b in books_store):
            raise BusinessRuleError("This category is used by books and cannot be deleted.")
        c = _find(categories_store, "category_id", cid)
        if c:
            categories_store.remove(c)

    database.CategoryRepo.all = staticmethod(_cats)
    database.CategoryRepo.add = staticmethod(_add_cat)
    database.CategoryRepo.rename = staticmethod(_rename_cat)
    database.CategoryRepo.delete = staticmethod(_del_cat)

    # ---- BookRepo ----
    def _list_books(term=None, category_id=None):
        q = (term or "").strip().lower()
        out = []
        for b in books_store:
            if category_id is not None and b["category_id"] != category_id:
                continue
            if q and q not in b["title"].lower() and q not in b["author"].lower() and q not in b["isbn"].lower():
                continue
            row = dict(b)
            row["category_name"] = _cat_name(b["category_id"])
            out.append(row)
        return sorted(out, key=lambda x: x["title"])

    def _add_book(data):
        if any(b["isbn"] == data["isbn"] for b in books_store):
            raise BusinessRuleError("A book with this ISBN already exists.")
        bid = _next_id(books_store, "book_id")
        books_store.append({
            "book_id": bid, "isbn": data["isbn"], "title": data["title"], "author": data["author"],
            "publisher": data["publisher"], "category_id": data["category_id"],
            "publication_year": data["publication_year"],
            "total_quantity": data["total_quantity"], "available_quantity": data["total_quantity"],
        })
        return bid

    def _update_book(book_id, data):
        b = _find(books_store, "book_id", book_id)
        if not b:
            raise BusinessRuleError("This book no longer exists.")
        issued = b["total_quantity"] - b["available_quantity"]
        if data["total_quantity"] < issued:
            raise BusinessRuleError(f"{issued} copies are currently issued.")
        b.update(data)
        b["available_quantity"] = data["total_quantity"] - issued

    def _delete_book(book_id):
        if any(i["book_id"] == book_id for i in issues_store):
            raise BusinessRuleError("This book has issue history and cannot be deleted.")
        b = _find(books_store, "book_id", book_id)
        if b:
            books_store.remove(b)

    database.BookRepo.list = classmethod(lambda cls, term=None, category_id=None: _list_books(term, category_id))
    database.BookRepo.add = staticmethod(_add_book)
    database.BookRepo.update = staticmethod(_update_book)
    database.BookRepo.delete = staticmethod(_delete_book)

    # ---- StudentRepo ----
    def _list_students(term=None):
        q = (term or "").strip().lower()
        out = []
        for s in students_store:
            if q and not any(q in str(s[k]).lower() for k in ("full_name", "roll_number", "department", "course", "phone", "email")):
                continue
            row = dict(s)
            row["borrowed"] = sum(1 for i in issues_store if i["student_id"] == s["student_id"] and i["status"] == "Issued")
            out.append(row)
        return sorted(out, key=lambda x: x["full_name"])

    def _get_student(sid):
        return next((s for s in _list_students() if s["student_id"] == sid), None)

    def _get_student_by_roll(roll):
        target = (roll or "").strip().upper()
        return next((s for s in _list_students() if s["roll_number"].upper() == target), None)

    def _add_student(data):
        if any(s["roll_number"] == data["roll_number"] for s in students_store):
            raise BusinessRuleError("A student with this roll number already exists.")
        sid = _next_id(students_store, "student_id")
        students_store.append({"student_id": sid, "registration_date": date.today(), **data})
        return sid

    def _update_student(sid, data):
        s = _find(students_store, "student_id", sid)
        if not s:
            raise BusinessRuleError("This student no longer exists.")
        s.update(data)

    def _delete_student(sid):
        if any(i["student_id"] == sid for i in issues_store):
            raise BusinessRuleError("This student has borrowing records and cannot be deleted.")
        s = _find(students_store, "student_id", sid)
        if s:
            students_store.remove(s)

    def _student_history(sid):
        out = []
        for i in sorted(issues_store, key=lambda x: x["issue_id"], reverse=True):
            if i["student_id"] != sid:
                continue
            b = _find(books_store, "book_id", i["book_id"])
            r = _find(returns_store, "issue_id", i["issue_id"])
            f = _find(fines_store, "return_id", r["return_id"]) if r else None
            days_late = r["days_overdue"] if r else max(0, (date.today() - i["due_date"]).days)
            out.append({
                "issue_id": i["issue_id"], "title": b["title"], "isbn": b["isbn"],
                "issue_date": i["issue_date"], "due_date": i["due_date"],
                "return_date": r["return_date"] if r else None, "status": i["status"],
                "days_overdue": days_late,
                "fine_amount": f["amount"] if f else None,
                "fine_status": f["status"] if f else None,
            })
        return out

    database.StudentRepo.list = classmethod(lambda cls, term=None: _list_students(term))
    database.StudentRepo.get_by_id = classmethod(lambda cls, sid: _get_student(sid))
    database.StudentRepo.get_by_roll = classmethod(lambda cls, roll: _get_student_by_roll(roll))
    database.StudentRepo.add = staticmethod(_add_student)
    database.StudentRepo.update = staticmethod(_update_student)
    database.StudentRepo.delete = staticmethod(_delete_student)
    database.StudentRepo.history = staticmethod(_student_history)

    # ---- IssueRepo ----
    def _issue_book(student_id, book_id, user_id):
        s = _find(students_store, "student_id", student_id)
        b = _find(books_store, "book_id", book_id)
        if not s or not b:
            raise BusinessRuleError("Selected student or book not found.")
        if b["available_quantity"] <= 0:
            raise BusinessRuleError(f"'{b['title']}' has no copies available.")
        max_books = int(settings_store["max_books_per_student"])
        active = sum(1 for i in issues_store if i["student_id"] == student_id and i["status"] == "Issued")
        if active >= max_books:
            raise BusinessRuleError(f"{s['full_name']} already has the maximum of {max_books} books issued.")
        if any(i["student_id"] == student_id and i["book_id"] == book_id and i["status"] == "Issued" for i in issues_store):
            raise BusinessRuleError("This student already has a copy of this book.")
        loan_days = int(settings_store["loan_period_days"])
        iid = _next_id(issues_store, "issue_id")
        iss_dt, due_dt = date.today(), date.today() + timedelta(days=loan_days)
        issues_store.append({
            "issue_id": iid, "student_id": student_id, "book_id": book_id,
            "issue_date": iss_dt, "due_date": due_dt, "status": "Issued",
            "issued_by": user_id, "created_at": datetime.now(),
        })
        b["available_quantity"] -= 1
        return {"issue_id": iid, "student": s["full_name"], "title": b["title"], "issue_date": iss_dt, "due_date": due_dt}

    def _return_book(issue_id, user_id):
        ir = _find(issues_store, "issue_id", issue_id)
        if not ir or ir["status"] == "Returned":
            raise BusinessRuleError("This book has already been returned or does not exist.")
        b = _find(books_store, "book_id", ir["book_id"])
        ret_dt = date.today()
        late = max(0, (ret_dt - ir["due_date"]).days)
        fine = (Decimal(settings_store["fine_per_day"]) * late).quantize(Decimal("0.01"))
        rid = _next_id(returns_store, "return_id")
        returns_store.append({
            "return_id": rid, "issue_id": issue_id, "return_date": ret_dt,
            "days_overdue": late, "fine_amount": fine, "processed_by": user_id, "created_at": datetime.now(),
        })
        ir["status"] = "Returned"
        b["available_quantity"] = min(b["total_quantity"], b["available_quantity"] + 1)
        if fine > 0:
            fines_store.append({
                "fine_id": _next_id(fines_store, "fine_id"), "return_id": rid,
                "student_id": ir["student_id"], "amount": fine, "status": "Pending",
                "payment_date": None, "payment_method": None, "collected_by": None,
            })
        return {"return_id": rid, "days_overdue": late, "fine": fine, "return_date": ret_dt}

    def _list_issued(term=None, overdue_only=False):
        q = (term or "").strip().lower()
        rate = Decimal(settings_store["fine_per_day"])
        out = []
        for ir in issues_store:
            if ir["status"] != "Issued":
                continue
            if overdue_only and ir["due_date"] >= date.today():
                continue
            s = _find(students_store, "student_id", ir["student_id"])
            b = _find(books_store, "book_id", ir["book_id"])
            if q and not any(q in v.lower() for v in (s["full_name"], s["roll_number"], b["title"], b["isbn"])):
                continue
            late = max(0, (date.today() - ir["due_date"]).days)
            out.append({
                "issue_id": ir["issue_id"], "student_id": s["student_id"], "roll_number": s["roll_number"],
                "full_name": s["full_name"], "book_id": b["book_id"], "title": b["title"], "isbn": b["isbn"],
                "issue_date": ir["issue_date"], "due_date": ir["due_date"], "status": ir["status"],
                "created_at": ir["created_at"], "issued_by_name": _user_name(ir["issued_by"]),
                "days_overdue": late, "fine_due": rate * late,
            })
        return sorted(out, key=lambda x: x["due_date"])

    def _list_returns(term=None, limit=500):
        q = (term or "").strip().lower()
        out = []
        for r in sorted(returns_store, key=lambda x: x["return_id"], reverse=True):
            ir = _find(issues_store, "issue_id", r["issue_id"])
            s = _find(students_store, "student_id", ir["student_id"])
            b = _find(books_store, "book_id", ir["book_id"])
            f = _find(fines_store, "return_id", r["return_id"])
            if q and not any(q in v.lower() for v in (s["full_name"], s["roll_number"], b["title"], b["isbn"])):
                continue
            out.append({
                "return_id": r["return_id"], "issue_id": r["issue_id"], "roll_number": s["roll_number"],
                "full_name": s["full_name"], "title": b["title"], "isbn": b["isbn"],
                "issue_date": ir["issue_date"], "due_date": ir["due_date"], "return_date": r["return_date"],
                "days_overdue": r["days_overdue"], "fine_amount": r["fine_amount"],
                "processed_by_name": _user_name(r["processed_by"]), "created_at": r["created_at"],
                "fine_status": f["status"] if f else "No Fine",
            })
        return out[:limit]

    def _list_history(term=None, limit=1000):
        q = (term or "").strip().lower()
        rate = Decimal(settings_store["fine_per_day"])
        out = []
        for ir in sorted(issues_store, key=lambda x: x["issue_id"], reverse=True):
            s = _find(students_store, "student_id", ir["student_id"])
            b = _find(books_store, "book_id", ir["book_id"])
            r = _find(returns_store, "issue_id", ir["issue_id"])
            if q and not any(q in v.lower() for v in (s["full_name"], s["roll_number"], b["title"], b["isbn"])):
                continue
            late = r["days_overdue"] if r else max(0, (date.today() - ir["due_date"]).days)
            out.append({
                "issue_id": ir["issue_id"], "return_id": r["return_id"] if r else None,
                "roll_number": s["roll_number"], "full_name": s["full_name"], "title": b["title"], "isbn": b["isbn"],
                "issue_date": ir["issue_date"], "due_date": ir["due_date"],
                "return_date": r["return_date"] if r else None, "status": ir["status"],
                "issued_by_name": _user_name(ir["issued_by"]),
                "processed_by_name": _user_name(r["processed_by"]) if r else "",
                "days_overdue": late, "fine_amount": r["fine_amount"] if r else rate * late,
            })
        return out[:limit]

    database.IssueRepo.issue_book = staticmethod(_issue_book)
    database.IssueRepo.return_book = staticmethod(_return_book)
    database.IssueRepo.list_issued = staticmethod(_list_issued)
    database.IssueRepo.list_returns = classmethod(lambda cls, term=None, limit=500: _list_returns(term, limit))
    database.IssueRepo.list_history = classmethod(lambda cls, term=None, limit=1000: _list_history(term, limit))

    # ---- FineRepo ----
    def _fines_by_status(status, term=None):
        q = (term or "").strip().lower()
        out = []
        for f in fines_store:
            if f["status"] != status:
                continue
            r = _find(returns_store, "return_id", f["return_id"])
            ir = _find(issues_store, "issue_id", r["issue_id"])
            s = _find(students_store, "student_id", f["student_id"])
            b = _find(books_store, "book_id", ir["book_id"])
            if q and not any(q in v.lower() for v in (s["full_name"], s["roll_number"], b["title"])):
                continue
            out.append({
                "fine_id": f["fine_id"], "return_id": f["return_id"], "roll_number": s["roll_number"],
                "full_name": s["full_name"], "title": b["title"], "due_date": ir["due_date"],
                "return_date": r["return_date"], "days_overdue": r["days_overdue"],
                "amount": f["amount"], "status": f["status"], "payment_date": f["payment_date"],
                "payment_method": f["payment_method"],
                "collected_by_name": _user_name(f["collected_by"]) if f["collected_by"] else "",
            })
        return out

    def _fine_summary():
        pending = sum((f["amount"] for f in fines_store if f["status"] == "Pending"), Decimal("0.00"))
        collected = sum((f["amount"] for f in fines_store if f["status"] == "Paid"), Decimal("0.00"))
        accruing = sum((i["fine_due"] for i in _list_issued(overdue_only=True)), Decimal("0.00"))
        return {"pending": pending, "collected": collected, "accruing": accruing}

    def _pay_fine(fine_id, method, user_id):
        f = _find(fines_store, "fine_id", fine_id)
        if not f or f["status"] == "Paid":
            raise BusinessRuleError("This fine has already been paid or does not exist.")
        f["status"] = "Paid"
        f["payment_date"] = datetime.now()
        f["payment_method"] = method
        f["collected_by"] = user_id

    database.FineRepo.by_status = classmethod(lambda cls, status, term=None: _fines_by_status(status, term))
    database.FineRepo.summary = staticmethod(_fine_summary)
    database.FineRepo.record_payment = staticmethod(_pay_fine)

    # ---- DashboardRepo ----
    def _dash_stats():
        return {
            "total_books": sum(b["total_quantity"] for b in books_store),
            "total_titles": len(books_store),
            "total_students": len(students_store),
            "available_books": sum(b["available_quantity"] for b in books_store),
            "issued_books": sum(1 for i in issues_store if i["status"] == "Issued"),
            "overdue_books": sum(1 for i in issues_store if i["status"] == "Issued" and i["due_date"] < date.today()),
            "fines_collected": sum((f["amount"] for f in fines_store if f["status"] == "Paid"), Decimal("0.00")),
            "fines_pending": sum((f["amount"] for f in fines_store if f["status"] == "Pending"), Decimal("0.00")),
        }

    def _cat_dist():
        return sorted(
            [{"category_name": c["category_name"],
              "copies": sum(b["total_quantity"] for b in books_store if b["category_id"] == c["category_id"])}
             for c in categories_store if any(b["category_id"] == c["category_id"] for b in books_store)],
            key=lambda x: x["copies"], reverse=True,
        )

    def _monthly(months=6):
        return {
            "labels": ["Jul 26", "Aug 26", "Sep 26", "Oct 26", "Nov 26", "Dec 26"][-months:],
            "issued": [2, 4, 3, 6, 5, len(issues_store)][-months:],
            "returned": [1, 3, 2, 4, 4, len(returns_store)][-months:],
        }

    def _recent(limit=10):
        rows = []
        for i in issues_store:
            s = _find(students_store, "student_id", i["student_id"])
            b = _find(books_store, "book_id", i["book_id"])
            rows.append({
                "activity_date": i["issue_date"], "activity": "Issued",
                "roll_number": s["roll_number"], "full_name": s["full_name"],
                "title": b["title"], "staff_name": _user_name(i["issued_by"]), "ref": i["issue_id"],
            })
        for r in returns_store:
            ir = _find(issues_store, "issue_id", r["issue_id"])
            s = _find(students_store, "student_id", ir["student_id"])
            b = _find(books_store, "book_id", ir["book_id"])
            rows.append({
                "activity_date": r["return_date"], "activity": "Returned",
                "roll_number": s["roll_number"], "full_name": s["full_name"],
                "title": b["title"], "staff_name": _user_name(r["processed_by"]), "ref": r["issue_id"],
            })
        return sorted(rows, key=lambda x: (x["activity_date"], x["ref"]), reverse=True)[:limit]

    database.DashboardRepo.stats = staticmethod(_dash_stats)
    database.DashboardRepo.category_distribution = staticmethod(_cat_dist)
    database.DashboardRepo.monthly_activity = staticmethod(_monthly)
    database.DashboardRepo.recent_activity = staticmethod(_recent)

    # ---- ReportRepo ----
    def _run_report(key, student_id=None):
        if key in ("all_books", "available_books"):
            cols = ["Book ID", "ISBN", "Title", "Author", "Publisher", "Category", "Year", "Total", "Available"]
            src = _list_books() if key == "all_books" else [b for b in _list_books() if b["available_quantity"] > 0]
            return cols, [[b["book_id"], b["isbn"], b["title"], b["author"], b["publisher"],
                           b["category_name"], b["publication_year"], b["total_quantity"], b["available_quantity"]] for b in src]
        if key == "issued_books":
            cols = ["Issue ID", "Roll No", "Student", "ISBN", "Book", "Issue Date", "Due Date", "Days Overdue"]
            return cols, [[i["issue_id"], i["roll_number"], i["full_name"], i["isbn"], i["title"],
                           i["issue_date"], i["due_date"], i["days_overdue"]] for i in _list_issued()]
        if key == "returned_books":
            cols = ["Return ID", "Roll No", "Student", "Book", "Return Date", "Days Overdue", "Fine Amount"]
            return cols, [[r["return_id"], r["roll_number"], r["full_name"], r["title"],
                           r["return_date"], r["days_overdue"], r["fine_amount"]] for r in _list_returns()]
        if key == "overdue_books":
            cols = ["Issue ID", "Roll No", "Student", "Book", "Due Date", "Days Overdue", "Estimated Fine"]
            return cols, [[i["issue_id"], i["roll_number"], i["full_name"], i["title"],
                           i["due_date"], i["days_overdue"], i["fine_due"]] for i in _list_issued(overdue_only=True)]
        if key == "student_history":
            if not student_id:
                raise BusinessRuleError("Please select a student for this report.")
            cols = ["Issue ID", "Book", "ISBN", "Issue Date", "Due Date", "Return Date", "Status", "Days Late", "Fine", "Fine Status"]
            return cols, [[h["issue_id"], h["title"], h["isbn"], h["issue_date"], h["due_date"],
                           h["return_date"], h["status"], h["days_overdue"], h["fine_amount"], h["fine_status"]]
                          for h in _student_history(student_id)]
        if key == "fine_collection":
            cols = ["Fine ID", "Roll No", "Student", "Book", "Days Late", "Amount", "Status", "Payment Date", "Method"]
            all_f = _fines_by_status("Pending") + _fines_by_status("Paid")
            return cols, [[f["fine_id"], f["roll_number"], f["full_name"], f["title"],
                           f["days_overdue"], f["amount"], f["status"], f["payment_date"], f["payment_method"]] for f in all_f]
        raise BusinessRuleError("Unknown report type.")

    database.ReportRepo.run = classmethod(lambda cls, key, student_id=None: _run_report(key, student_id))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LibraryPro frontend without MySQL.")
    parser.add_argument("mode", nargs="?", choices=("web", "desktop"), default="web")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    install_in_memory_backend()

    if args.mode == "desktop":
        from main import App
        print("Launching Desktop Frontend (Demo Mode) — Login: admin / Admin@123")
        App().mainloop()
    else:
        from webapp import create_app
        app = create_app({"SESSION_COOKIE_SECURE": False, "DEMO_MODE": True})
        print(f"Launching Web Frontend (Demo Mode) on http://localhost:{args.port} — Login: admin / Admin@123")
        app.run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()
