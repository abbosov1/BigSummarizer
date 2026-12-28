"""Offline regression tests for local DOCX ingestion (no models or private documents)."""
import unittest
from io import BytesIO

from docx import Document

from ai.parsers.document_parser import parse_document_bytes


def parse(doc):
    buf = BytesIO()
    doc.save(buf)
    return parse_document_bytes(buf.getvalue(), "policy.docx")


class DocxTableTests(unittest.TestCase):
    def test_top_level_table_facts_order_and_empty_cell(self):
        doc = Document()
        doc.add_heading("Policy", level=2)
        doc.add_paragraph("Registrations are open.")
        table = doc.add_table(rows=2, cols=2)
        for i, values in enumerate([("Deadline", "10 January"), ("Capacity", "30 seats")]):
            for j, value in enumerate(values):
                table.cell(i, j).text = value
        other = doc.add_table(rows=1, cols=3)
        other.cell(0, 0).text = "Deposit"
        other.cell(0, 2).text = "−5%"
        doc.add_paragraph("Admission is free.")
        parsed = parse(doc)
        expected = "Registrations are open.\n| Deadline | 10 January |\n| Capacity | 30 seats |\n| Deposit |  | −5% |\nAdmission is free."
        self.assertEqual(parsed.full_text, "## Policy\n" + expected)
        self.assertEqual((parsed.title, parsed.file_type, parsed.page_count), ("policy", "docx", 1))
        self.assertEqual(len(parsed.sections), 1)
        section = parsed.sections[0]
        self.assertEqual((section.title, section.level, section.page_start, section.page_end, section.text),
                         ("Policy", 2, 1, 1, expected))

    def test_paragraph_only_heading_and_virtual_paging_control(self):
        doc = Document()
        doc.add_heading("Policy", level=2)
        doc.add_paragraph("Registrations are open.")
        words = " ".join(["sample"] * 450)
        doc.add_paragraph(words)
        doc.add_paragraph("Admission is free.")
        parsed = parse(doc)
        self.assertEqual([p.text for p in parsed.pages],
                         ["## Policy\nRegistrations are open.\n" + words, "Admission is free."])
        self.assertEqual((parsed.title, parsed.file_type, parsed.page_count), ("policy", "docx", 2))
        self.assertEqual(len(parsed.sections), 1)
        section = parsed.sections[0]
        self.assertEqual((section.title, section.level, section.page_start, section.page_end),
                         ("Policy", 2, 1, 2))
        self.assertEqual(section.text, "Registrations are open.\n" + words + "\nAdmission is free.")

    def test_merged_cells_are_not_repeated_and_single_cell_is_not_heading(self):
        doc = Document()
        doc.add_heading("Policy", level=2)
        table = doc.add_table(rows=2, cols=3)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "Horizontal fact"
        table.cell(0, 2).merge(table.cell(1, 2)).text = "Vertical fact"
        table.cell(1, 0).text = "A"
        table.cell(1, 1).text = "B"
        single = doc.add_table(rows=1, cols=1)
        single.cell(0, 0).text = "1. Literal entry"
        parsed = parse(doc)
        self.assertEqual(parsed.full_text,
                         "## Policy\n| Horizontal fact | Vertical fact |\n| A | B |  |\n| 1. Literal entry |")
        self.assertEqual(len(parsed.sections), 1)
        self.assertEqual(parsed.sections[0].title, "Policy")


if __name__ == "__main__":
    unittest.main()
