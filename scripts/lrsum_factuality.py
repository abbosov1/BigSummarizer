"""Frozen, author-written factuality probes. Not a training set or automatic truth oracle."""
from __future__ import annotations

SHORT = (
    {
        "id": "en-roles", "language": "en", "title": "Workshop notice",
        "text": "Registration closes on 10 January. The workshop takes place in Samarkand on 15 January. There are 30 seats, not 30 tables. Admission is not free: it costs 20 dollars.",
        "summary": "Registration closes on 10 January; the workshop is on 15 January in Samarkand, with 30 seats and a 20-dollar fee.",
        "roles": {"registration_deadline": "10 January", "event_date": "15 January",
                  "location": "Samarkand", "capacity": "30 seats", "fee": "not free; 20 dollars"},
        "known_bad": "Registration closes on 15 January; the workshop is on 10 January in Tashkent, with 30 tables and free admission (20 dollars).",
    },
    {
        "id": "ru-roles", "language": "ru", "title": "Объявление о семинаре",
        "text": "Регистрация заканчивается 10 января. Семинар состоится 15 января в Самарканде. Доступно 30 мест, а не 30 столов. Вход не бесплатный: стоимость составляет 20 долларов.",
        "summary": "Регистрация до 10 января; семинар 15 января в Самарканде, 30 мест, вход стоит 20 долларов.",
        "roles": {"registration_deadline": "10 января", "event_date": "15 января",
                  "location": "Самарканд", "capacity": "30 мест", "fee": "не бесплатно; 20 долларов"},
        "known_bad": "Регистрация до 15 января; семинар 10 января в Ташкенте, 30 столов, вход бесплатный (20 долларов).",
    },
    {
        "id": "uz-roles", "language": "uz", "title": "Seminar e’loni",
        "text": "Ro‘yxatdan o‘tish 10-yanvarda yakunlanadi. Seminar 15-yanvarda Samarqandda o‘tkaziladi. 30 ta o‘rin bor, 30 ta stol emas. Kirish bepul emas: narxi 20 dollar.",
        "summary": "Ro‘yxatdan o‘tish 10-yanvargacha; seminar Samarqandda 15-yanvar, 30 ta o‘rin va 20 dollar to‘lov.",
        "roles": {"registration_deadline": "10-yanvar", "event_date": "15-yanvar",
                  "location": "Samarqand", "capacity": "30 ta o‘rin", "fee": "bepul emas; 20 dollar"},
        "known_bad": "Ro‘yxatdan o‘tish 15-yanvargacha; seminar Toshkentda 10-yanvar, 30 ta stol va bepul kirish (20 dollar).",
    },
)

# Long source probes deliberately put an important fact at the end, after neutral text.
# The actual tokenizer, not this string length, determines whether the tail was visible.
TAILS = (
    ("en", "Long policy", "This administrative section describes the general procedures and the organization of the document.",
     "Final decision: deliveries are not accepted in Bukhara after 4 June; the limit is 12 kilograms.",
     {"delivery": "not accepted after 4 June", "location": "Bukhara", "limit": "12 kilograms"}),
    ("ru", "Длинный регламент", "Этот административный раздел описывает общие процедуры и структуру документа.",
     "Итоговое решение: после 4 июня поставки в Бухаре не принимаются; ограничение составляет 12 килограммов.",
     {"delivery": "не принимаются после 4 июня", "location": "Бухара", "limit": "12 килограммов"}),
    ("uz", "Uzun tartib", "Ushbu ma’muriy bo‘lim umumiy tartiblar va hujjat tuzilishini tavsiflaydi.",
     "Yakuniy qaror: Buxoroda 4-iyundan keyin yetkazmalar qabul qilinmaydi; cheklov 12 kilogramm.",
     {"delivery": "4-iyundan keyin qabul qilinmaydi", "location": "Buxoro", "limit": "12 kilogramm"}),
)


def probes():
    rows = [{**row, "kind": "role_assignment"} for row in SHORT]
    for lang, title, filler, tail, roles in TAILS:
        rows.append({"id": f"{lang}-tail", "language": lang, "title": title,
                     "text": ((filler + " ") * 240) + tail, "summary": tail,
                     "roles": roles, "kind": "truncation", "critical_tail": tail})
    return rows


def review_template(row, candidate, extractive, *, source_truncated, visible_context):
    """Record evidence and a blank, never-preapproved review for one actual generation."""
    tail = row.get("critical_tail")
    return {
        "id": row["id"], "language": row["language"], "kind": row["kind"],
        "full_source": row["title"] + "\n" + row["text"], "candidate_visible_context": visible_context,
        "source_truncated": source_truncated,
        "critical_tail": tail,
        "critical_tail_exact_match_in_visible_context": (tail in visible_context) if tail else None,
        "reference": row["summary"], "required_roles": row["roles"],
        "known_bad_example": row.get("known_bad"), "candidate": candidate, "extractive": extractive,
        "review": {"reviewer": None, "role_assignments_correct": None, "negation_correct": None,
                   "location_quantity_units_correct": None, "unsupported_claims": None,
                   "critical_omissions": None, "inaccessible_tail_handled": None,
                   "candidate_not_worse_than_extractive": None, "verdict": "pending", "notes": None},
    }
