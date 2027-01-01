"""Actual browser DOCX evidence regression; generated Office files, no model inference."""
from io import BytesIO
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import zipfile

from docx import Document
from docx.oxml import OxmlElement
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "webapp"
ROW = "Event = Workshop · Register by = 10 January · Starts = 15 January"
HEADER = "Event · Register by · Starts"


def save(doc):
    b = BytesIO()
    doc.save(b)
    return b.getvalue()


def table_doc(rows, explicit=False):
    doc = Document()
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            table.cell(i, j).text = value
    if explicit:
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    return doc, table


def fixtures():
    headerless, _ = table_doc([["Deadline", "10 January"], ["Capacity", "30 seats"]])
    marked, _ = table_doc([["Event", "Register by", "Starts"], ["Workshop", "10 January", "15 January"]], True)
    paragraph = Document()
    paragraph.add_heading("Policy", level=1)
    paragraph.add_paragraph("The reading room is open until 5 pm.")
    merged, t = table_doc([["Merged header", "", ""], ["Fact A", "Fact B", ""]], True)
    t.cell(0, 0).merge(t.cell(0, 1))
    nested, t = table_doc([["Outer", ""], ["A", "B"]])
    t.cell(0, 1).add_table(rows=1, cols=1).cell(0, 0).text = "Nested fact"
    omitted, t = table_doc([["Label", "Value"], ["Only cell", ""]], True)
    row = t.rows[1]._tr
    row.remove(row.tc_lst[-1])
    duplicate, _ = table_doc([["Event", "Date", "Date"], ["Workshop", "10 January", "15 January"]], True)
    false_header, t = table_doc([["Event", "Register by", "Starts"], ["Workshop", "10 January", "15 January"]], True)
    t.rows[0]._tr.trPr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblHeader").set(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", "0")
    workbook = BytesIO()
    with zipfile.ZipFile(workbook, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml",
                   '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                   '<row><c r="A1"><is><t>Event</t></is></c><c r="B1"><is><t>Register by</t></is></c>'
                   '<c r="C1"><is><t>Starts</t></is></c></row>'
                   '<row><c r="A2"><is><t>Workshop</t></is></c><c r="B2"><is><t>10 January</t></is></c>'
                   '<c r="C2"><is><t>15 January</t></is></c></row></sheetData></worksheet>')
    return {
        "headerless.docx": save(headerless), "marked.docx": save(marked),
        "paragraph.docx": save(paragraph), "merged.docx": save(merged),
        "nested.docx": save(nested), "omitted.docx": save(omitted),
        "duplicate.docx": save(duplicate), "false-header.docx": save(false_header),
        "control.xlsx": workbook.getvalue(),
        "control.csv": b"Event,Register by,Starts\nWorkshop,10 January,15 January",
    }


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, base):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
    page.goto(base, wait_until="networkidle")
    page.wait_for_function("() => !!document.querySelector('#filename').textContent && !document.querySelector('#file').disabled")
    data = fixtures()
    questions = {
        "headerless.docx": {
            "What is the deadline?": ["Deadline · 10 January"],
            "What is the capacity?": ["Capacity · 30 seats"],
            "Where is the event located?": [],
        },
        "marked.docx": {
            "When must I register for Workshop?": [ROW],
            "When does Workshop start?": [ROW],
            "Where is Workshop located?": [],
        },
        "paragraph.docx": {"When is the reading room open?": ["The reading room is open until 5 pm."]},
    }

    def inspect(name):
        return page.evaluate("""async ({name,bytes,questions})=>{
            const {read}=await import('./reader.js'),{indexPages,topEvidence}=await import('./analysis.mjs'),
              {retrieve}=await import('./study.mjs'),{directReading,contextAnswer}=await import('./reading.mjs');
            const pages=await read(new File([new Uint8Array(bytes)],name));
            const index=indexPages(pages), answers={};
            for(const q of questions){
                const direct=directReading(index,q,null);
                const rows=direct?.missing?[]:direct?.rows||contextAnswer(index,topEvidence(retrieve(index,q,null).valid),q);
                answers[q]=rows.map(r=>r.text);
            }
            return {blocks:pages[0].blocks,answers};
        }""", {"name": name, "bytes": list(data[name]), "questions": list(questions.get(name, {}))})

    results = {name: inspect(name) for name in data}
    for name, expected in questions.items():
        assert results[name]["answers"] == expected, (name, results[name])
    assert results["headerless.docx"]["blocks"] == [
        {"kind":"fact", "text":"Deadline · 10 January"}, {"kind":"fact", "text":"Capacity · 30 seats"}]
    labeled = [{"kind":"heading", "text":HEADER}, {"kind":"fact", "text":ROW}]
    for name in ("marked.docx", "control.csv", "control.xlsx"):
        assert results[name]["blocks"] == labeled, (name, results[name])
    assert results["paragraph.docx"]["blocks"] == [
        {"kind":"title", "text":"Policy"}, {"kind":"text", "text":"The reading room is open until 5 pm."}]
    # Complex tables must preserve old paragraph extraction and never guess labels.
    for name, expected in {
        "merged.docx":["Merged header", "", "", "Fact A", "Fact B", ""],
        "nested.docx":["Outer", "", "Nested fact", "", "A", "B"],
        "omitted.docx":["Label", "Value", "Only cell"],
    }.items():
        assert results[name]["blocks"] == [{"kind":"text", "text":v} for v in expected], (name,results[name])
    for name in ("duplicate.docx","false-header.docx"):
        assert all(r["kind"]=="fact" and " = " not in r["text"] for r in results[name]["blocks"]), results[name]
    print("Actual Chromium read/index/contextAnswer: exact four labeled facts, two abstentions and unchanged controls", flush=True)
    # The real application upload and chat path, with optional models never enabled.
    for name, expected in questions.items():
        page.locator("#file").set_input_files({"name":name,"mimeType":"application/octet-stream","buffer":data[name]})
        page.wait_for_function("(name)=>document.querySelector('#filename').textContent===name && !document.querySelector('#go').disabled",arg=name)
        for q, rows in expected.items():
            if page.locator("#reset").is_enabled():
                page.locator("#reset").click()
            page.locator("#q").fill(q)
            page.locator("#go").click()
            page.wait_for_function("()=>document.querySelector('#out article .answer') && !document.querySelector('#go').disabled")
            box = page.locator("#out article").last.locator(".answer")
            answer = box.inner_text()
            if rows:
                for text in rows:
                    assert text in answer, (q, answer)
            else:
                assert "yetarli dalil topilmadi" in answer.lower() and "10 January" not in answer and "15 January" not in answer, (q, answer)
            print("Actual Chromium UI DOCX answer:", q, answer.replace("\n", " | "), flush=True)

    # Actual two-document index cap, because paste UI is limited to 180,000.
    prior = "Ariza 10 yanvar kuni topshiriladi."
    fact = "Kutubxona yakshanba kuni ochiq emas."
    pad = "x" * (600000 - len(prior) - 30 - 2)
    page.locator("#file").set_input_files([
        {"name":"Pad.txt","mimeType":"text/plain","buffer":(prior + "\n" + pad).encode()},
        {"name":"Policy.txt","mimeType":"text/plain","buffer":fact.encode()},
    ])
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='2 ta hujjat' && !document.querySelector('#verify').disabled")
    assert "600 000" in page.locator("#info").inner_text()

    def ask(q, selector):
        if page.locator("#reset").is_enabled():
            page.locator("#reset").click()
        page.locator("#q").fill(q)
        page.locator(selector).click()
        page.wait_for_function("()=>document.querySelector('#out article .answer') && !document.querySelector('#go').disabled")
        return page.locator("#out article").last.locator(".answer").inner_text()

    answer = ask("Kutubxona yakshanba kuni ochiq", "#verify")
    assert "yetarli dalil topilmadi" in answer.lower(), answer
    assert prior in ask("Ariza qachon topshiriladi?", "#go")
    print("Actual Chromium multi-document negation cap: opposite claim abstains, preceding exact fact retained", flush=True)

    # Two real TXT file-picker inputs; cap cuts first digit of the second document's fact.
    number = "Kitobni qaytarish muddati 14 kun."
    pad = "x" * (600000 - 27 - 1)
    page.locator("#file").set_input_files([
        {"name":"Pad.txt","mimeType":"text/plain","buffer":pad.encode()},
        {"name":"Policy.txt","mimeType":"text/plain","buffer":number.encode()},
    ])
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='2 ta hujjat' && !document.querySelector('#go').disabled")
    assert "600 000" in page.locator("#info").inner_text()
    answer = ask("Kitobni qaytarish muddati qancha?", "#go")
    assert "yetarli dalil topilmadi" in answer.lower(), answer
    assert "Kitobni qaytarish muddati 1" not in answer
    # Full source remains answerable and source is not marked as clipped.
    page.locator("#file").set_input_files({"name":"Policy.txt","mimeType":"text/plain","buffer":number.encode()})
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='Policy.txt' && !document.querySelector('#go').disabled")
    assert "600 000" not in page.locator("#info").inner_text()
    answer = ask("Kitobni qaytarish muddati qancha?", "#go")
    assert "14 kun" in answer, answer
    print("Actual Chromium multi-document cap: truncated number abstains; full control returns 14 kun", flush=True)

    # A cut CSV row is not accepted as evidence; complete prior row survives.
    csv_head = "Item,Count\\nBooks,14\\n".replace("\\n", "\n")
    csv_raw = csv_head + 'Pens,"1' + ("x" * 600000) + '"\n'
    page.locator("#file").set_input_files({"name":"Counts.csv","mimeType":"text/csv","buffer":csv_raw.encode()})
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='Counts.csv' && !document.querySelector('#go').disabled")
    assert "600 000" in page.locator("#info").inner_text()
    assert "14" in ask("What is the Books count?", "#go")
    answer = ask("Pens 1", "#verify")
    assert "yetarli dalil topilmadi" in answer.lower(), answer
    # The reader's single-TXT cap independently rejects a cut line before indexing.
    raw = prior + "\n" + ("x" * (600000 - len(prior) - 30 - 2)) + "\n" + fact
    page.locator("#file").set_input_files({"name":"ReaderCap.txt","mimeType":"text/plain","buffer":raw.encode()})
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='ReaderCap.txt' && !document.querySelector('#go').disabled")
    assert "600 000" in page.locator("#info").inner_text()
    assert "yetarli dalil topilmadi" in ask("Kutubxona yakshanba kuni ochiq", "#verify").lower()
    assert prior in ask("Ariza qachon topshiriladi?", "#go")
    # An entire clipped block must show an explicit limit rather than silently loading.
    page.locator("#file").set_input_files({"name":"EmptyCap.txt","mimeType":"text/plain","buffer":b"x" * 600001})
    page.wait_for_function("()=>document.querySelector('#info').textContent.includes('EmptyCap.txt · 600 000 belgi chegarasida to‘liq matn qatori topilmadi.') && !document.querySelector('#file').disabled")
    assert page.locator("#filename").inner_text() == "ReaderCap.txt"
    assert prior in ask("Ariza qachon topshiriladi?", "#go")
    print("Actual Chromium CSV and empty-cap controls: prior row retained, cut row excluded, explicit warning", flush=True)

    # Actual claim verifier UI on original fictional evidence; no optional models.
    cases = [
  [
    "Registration closes on 14 February.",
    "Draft date under review: registration closes on 14 February.",
    "fragment"
  ],
  [
    "The fee is 200 USD.",
    "Only if the waiver expires, the fee is 200 USD.",
    "fragment"
  ],
  [
    "To‘lov 200 dollar.",
    "Imtiyoz muddati tugasa, to‘lov 200 dollar.",
    "fragment"
  ],
  [
    "Заявки принимаются до 14 февраля.",
    "Предварительный вариант: заявки принимаются до 14 февраля.",
    "fragment"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February for returning applicants only.",
    "fragment"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February?",
    "question"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February.",
    "quote"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 19 February.",
    "number"
  ],
  [
    "Registration closes on 14 February.",
    "It is not true that registration closes on 14 February.",
    "polarity"
  ],
  [
    "Registration closes on 14 February.",
    "“Registration closes on 14 February?”",
    "question"
  ],
  [
    "To‘lov 200 dollar.",
    "To'lov 200 dollar!",
    "quote"
  ]
]
    cases.extend([
  [
    "The 2027 annual registration fee for returning students is $1200.",
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "The 2027 annual registration fee for returning students is $1200.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $12.345.",
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "The 2027 annual registration fee for returning students is $12.345.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $12345678.",
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "The 2027 annual registration fee for returning students is $12345678.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200.",
    "The 2027 annual registration fee for returning students is −$1200.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is −$1200.",
    "The 2027 annual registration fee for returning students is $1200.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1201.",
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "The 2027 annual registration fee for returning students is $1201.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,234.",
    "The 2027 annual registration fee for returning students is $1234.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1234.",
    "The 2027 annual registration fee for returning students is $1,234.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200; 7%.",
    "The 2027 annual registration fee for returning students is $1,200.00; 7.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200; 7.",
    "The 2027 annual registration fee for returning students is $1,200.00; 7.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $5 and 1200.",
    "The 2027 annual registration fee for returning students is $1200 and 5.",
    "number"
  ]
])
    cases.extend([
  [
    "The annual fee for returning students is $1,234.",
    "The annual fee for returning students is $1.234.",
    "inspect"
  ],
  [
    "The annual fee for returning students is $1.234.",
    "The annual fee for returning students is $1,234.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $1,234.",
    "Talabalar uchun yillik to‘lov $1.234.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $1.234.",
    "Talabalar uchun yillik to‘lov $1,234.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $1,234.",
    "Годовая плата для студентов составляет $1.234.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $1.234.",
    "Годовая плата для студентов составляет $1,234.",
    "inspect"
  ]
])
    verdicts = {
        "inspect": "Bog‘liq parcha topildi. Fikrni tasdiqlash uchun dalil yetarli emas.",
        "fragment": "Bu fikr manbadagi parcha ichida yoki sarlavhada uchraydi; to‘liq fikr tasdiqlanmaydi.",
        "question": "Manba buni savol shaklida keltiradi; bu tasdiq emas.",
        "quote": "Bu matn manbada alohida satr sifatida uchraydi; bu fikrning haqiqatini tasdiqlamaydi.",
        "number": "Raqam eng yaqin parchaga mos kelmadi.",
        "polarity": "Inkor shaklida farq bor.",
    }
    for i, (q, source, kind) in enumerate(cases):
        name = f"Claim{i}.txt"
        page.locator("#file").set_input_files({"name": name, "mimeType": "text/plain", "buffer": source.encode()})
        page.wait_for_function("(name)=>document.querySelector('#filename').textContent===name && !document.querySelector('#verify').disabled", arg=name)
        answer = ask(q, "#verify")
        box = page.locator("#out article").last.locator(".answer")
        assert verdicts[kind] in answer and source in answer, (q, source, kind, answer)
        assert box.locator(".cite").count() == 1, answer
        assert box.locator(".cite").get_attribute("title") == name + " · 1-sahifa · Asl matnni ochish", answer
        print("Actual Chromium claim verifier:", kind, answer.replace("\\n", " | "), flush=True)

    q=cases[0][0]
    page.locator("#file").set_input_files([
        {"name": "Draft.txt", "mimeType": "text/plain", "buffer": cases[0][1].encode()},
        {"name": "Exact.txt", "mimeType": "text/plain", "buffer": cases[6][1].encode()},
        {"name": "Difference.txt", "mimeType": "text/plain", "buffer": cases[7][1].encode()},
        {"name": "Polarity.txt", "mimeType": "text/plain", "buffer": cases[8][1].encode()},
    ])
    page.wait_for_function("()=>document.querySelector('#filename').textContent==='4 ta hujjat' && !document.querySelector('#verify').disabled")
    answer=ask(q, "#verify")
    box=page.locator("#out article").last.locator(".answer")
    assert all(verdicts[k].casefold() in answer.casefold() for k in ("quote", "number", "polarity")), answer
    assert all(cases[i][1] in answer for i in (6,7,8)), answer
    assert cases[0][1] not in answer, answer
    assert [c.get_attribute("title") for c in box.locator(".cite").all()] == [
        "Exact.txt · 1-sahifa · Asl matnni ochish", "Polarity.txt · 1-sahifa · Asl matnni ochish", "Difference.txt · 1-sahifa · Asl matnni ochish"
    ], answer
    print("Actual Chromium multi-document claim:", answer.replace("\\n", " | "), flush=True)
    # Headings are not standalone factual assertions; unrelated or heading-only source abstains.
    for name, source in (("Heading.md", "# Registration closes on 14 February."), ("Unrelated.txt", "The sun is bright.")):
        page.locator("#file").set_input_files({"name":name,"mimeType":"text/plain","buffer":source.encode()})
        page.wait_for_function("(name)=>document.querySelector('#filename').textContent===name && !document.querySelector('#verify').disabled",arg=name)
        answer=ask(q, "#verify")
        assert verdicts["quote"] not in answer and ("yetarli dalil topilmadi" in answer.lower() or verdicts["fragment"] in answer), answer
    print("Actual Chromium claim scope: standalone row preferred; both differences cited, heading/no-evidence fail closed", flush=True)
    assert not errors, errors


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **kw: Handler(*a, directory=str(ROOT), **kw))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                exercise(browser.new_page(), f"http://127.0.0.1:{server.server_port}/")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
