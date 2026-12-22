"""Offline tests for the original teacher prompts and isolated native document context."""
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"brain"))
from pdf_teacher import PDFTeacher, MAX_PDF_BYTES, MAX_CONTEXT
from teacher_prompts import PROMPTS
from providers import InlinePDF

class FakeProvider:
    def __init__(self):
        self.calls=[]
        self.response="answer"
    def generate(self, messages, instruction, doc):
        self.calls.append((messages,instruction,doc))
        if self.response is None:
            raise RuntimeError("PRIVATE_CONTEXT")
        return self.response

class PDFTests(unittest.TestCase):
    def test_invalid_doc_and_lazy_provider(self):
        for data in [b"",b"not pdf",b"%PDF-",b"%PDF-"+b"x"*MAX_PDF_BYTES]:
            with self.assertRaises(ValueError):
                PDFTeacher(data)
        tutor=PDFTeacher(b"%PDF-1.4 fixture",lambda:self.fail("provider must not start"))
        self.assertFalse(tutor.ask("","chill")["ok"])
        self.assertFalse(tutor.ask("hello",None)["ok"])
    def test_original_presets_followups_and_isolated_document(self):
        fake=FakeProvider()
        tutor=PDFTeacher(b"%PDF-1.4 A",lambda:fake)
        for name in ("summary","terms","quiz"):
            self.assertTrue(tutor.ask("/"+name,"caring")["ok"])
            messages,instruction,doc=fake.calls[-1]
            self.assertEqual(messages[-1]["text"],PROMPTS[name])
            self.assertIn("patient teacher",instruction)
            self.assertIn("Caring:",instruction)
            self.assertIn("reference data",instruction)
            self.assertIsInstance(doc,InlinePDF)
        self.assertTrue(tutor.ask("student answer","playful")["ok"])
        self.assertIn(PROMPTS["quiz"],str(fake.calls[-1][0]))
        self.assertIn("Playful:",fake.calls[-1][1])
        new=PDFTeacher(b"%PDF-1.4 B",lambda:fake)
        new.ask("new question","chill")
        self.assertEqual(fake.calls[-1][0],[{"role":"user","text":"new question"}])
        self.assertEqual(fake.calls[-1][2].data,b"%PDF-1.4 B")
    def test_failure_not_saved_and_history_bounded(self):
        fake=FakeProvider();tutor=PDFTeacher(b"%PDF-1.4 fixture",lambda:fake)
        fake.response=None
        self.assertNotIn("PRIVATE_CONTEXT",tutor.ask("failed marker","chill")["text"])
        fake.response="A"*12000
        for i in range(15):
            out=tutor.ask("question "+str(i),"chill")
            self.assertTrue(out["ok"])
            self.assertLessEqual(sum(len(x["text"]) for x in fake.calls[-1][0]),MAX_CONTEXT)
            self.assertNotIn("failed marker",str(fake.calls[-1][0]))
        self.assertNotIn("question 0'",str(fake.calls[-1][0]))
