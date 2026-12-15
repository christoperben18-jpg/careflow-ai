"""Build two editable CareFlow AI portfolio presentations from verified assets."""

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "portfolio"
SHOTS = ROOT / "docs" / "screenshots" / "interview"
OUT.mkdir(exist_ok=True)
PREVIEW = OUT / ".build"
PREVIEW.mkdir(exist_ok=True)

NAVY = RGBColor(15, 48, 60)
TEAL = RGBColor(0, 122, 111)
INK = RGBColor(30, 52, 62)
MUTED = RGBColor(91, 110, 119)
WHITE = RGBColor(255, 255, 255)
PALE = RGBColor(244, 249, 248)


def text(slide, value, x, y, w, h, size=20, color=INK, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    tf.text = value
    for para in tf.paragraphs:
        para.font.name = "Aptos"
        para.font.size = Pt(size)
        para.font.bold = bold
        para.font.color.rgb = color
        para.space_after = Pt(8)
    return box


def slide(prs, title, body="", shot=None, dark=False, note=""):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = NAVY if dark else WHITE
    fg = WHITE if dark else INK
    text(s, "CareFlow AI", 0.55, 0.32, 3, 0.35, 15, TEAL if not dark else WHITE, True)
    text(s, title, 0.55, 0.98, 12.1, 1.1, 32, fg, True)
    if shot:
        text(s, body, 0.58, 2.20, 4.05, 3.75, 21, fg)
        image = Image.open(SHOTS / shot)
        desired = 7.85 / 4.72
        width, height = image.size
        if width / height < desired:
            height = int(width / desired)
            image = image.crop((0, 0, width, height))
        else:
            width = int(height * desired)
            image = image.crop((0, 0, width, height))
        preview = PREVIEW / ("preview-" + shot)
        image.save(preview)
        s.shapes.add_picture(str(preview), Inches(4.85), Inches(2.05), width=Inches(7.85), height=Inches(4.72))
    else:
        text(s, body, 0.7, 2.28, 11.7, 4.2, 24 if dark else 22, fg)
    text(s, "Synthetic data · Local engineering demo", 0.55, 7.05, 9, 0.25, 11, WHITE if dark else MUTED)
    if note:
        s.notes_slide.notes_text_frame.text = note
    return s


def new():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


cold = new()
slide(cold, "Healthcare documents, with traceable answers",
      "A synthetic portfolio prototype showing document review, patient-scoped AI and FHIR exchange.",
      dark=True, note="Lead with the engineering problem. This is an independent synthetic demonstration, with no customer or clinical-use claim.")
slide(cold, "From a source file to an approved record",
      "A reviewer sees the source, corrects an intentionally injected 12.3 g/dL draft to 12.8 g/dL, then approves the record.",
      "07-correction.png", note="The discrepancy is a deliberate fixture. It is not a measured model error.")
slide(cold, "Questions stay tied to evidence",
      "The assistant returns documented values and dates with page citations. It abstains when the record lacks blood type.",
      "09-answer.png", note="Use the source preview in the follow-up meeting to show exact quote verification.")
slide(cold, "The system behind the workflow",
      "Next.js + FastAPI + PostgreSQL/pgvector\nPersistent document worker and human review\nTenant and patient checks on server routes\nFHIR R4 subset and versioned summaries",
      note="All components run locally without Docker. General FHIR conformance and production readiness are unverified.")
slide(cold, "A local demo worth discussing",
      "27 backend tests passed. The 50-case offline development fixture passed 50/50 exact cases. I can show the full workflow and its limits in five minutes.",
      dark=True, note="The 50-case result is deterministic synthetic development evaluation, not clinical accuracy or held-out validation. Ask for a conversation, not a deployment decision.")
cold.save(OUT / "careflow_cold_email.pptx")

live = new()
slide(live, "CareFlow AI | technical walkthrough",
      "Synthetic healthcare SaaS portfolio demonstration\nDocument review · cited AI · FHIR exchange · evaluation",
      dark=True, note="Open with the product problem and the fact that this is an independently built portfolio prototype.")
slide(live, "The workflow problem",
      "Clinical document values can differ across dates and sources. The demonstration preserves page evidence, makes review explicit and keeps answers scoped to one patient.",
      "04-patient.png")
slide(live, "Document processing and human correction",
      "A persistent worker extracts a draft. The reviewer compares it with page one and changes the injected 12.3 g/dL value to 12.8 g/dL.",
      "07-correction.png", note="Explain that offline extraction is label-driven for synthetic source text. OCR is not implemented.")
slide(live, "Approval controls what AI can use",
      "The corrected field becomes an approved record. Source pages, reviewer decisions and the original draft remain available.",
      "08-approved.png")
slide(live, "Grounded answer and safe abstention",
      "The answer lists 12.8 and 13.1 g/dL with dates and citations. A blood-type question receives insufficient evidence.",
      "10-citation.png")
slide(live, "Summaries and interoperability",
      "Summary drafts carry source lines and human review history. FHIR export maps approved records into a defined R4 subset.",
      "12-summary.png", note="FHIR is a supported subset, not a general FHIR server or certified integration.")
slide(live, "Measured offline evaluation",
      "50/50 exact development cases with fixture-selected retrieval. On 24 challenge cases, PostgreSQL keyword, vector and hybrid runs scored 23/24, 24/24 and 24/24 case agreement.",
      "14-evaluations.png", note="These are synthetic development results. Keyword had two unsupported claims among 18, and no independent held-out or live provider result exists.")
slide(live, "Architecture and security boundaries",
      "Next.js → FastAPI → PostgreSQL/pgvector\nNative worker handles extraction and indexing\nSession membership scopes tenant and patient access\nApproved page quotes are rechecked before citation",
      note="Shared demo credentials and local blob storage mean the application is not ready for public use.")
slide(live, "What I would discuss with your team",
      "Review and audit design\nRetrieval trade-offs and failure analysis\nFHIR mapping boundaries\nWhat changes before production deployment",
      dark=True, note="Invite questions about engineering decisions. Avoid claims of clinical validation or HIPAA compliance.")
live.save(OUT / "careflow_follow_up_presentation.pptx")
print("Created", len(cold.slides), "cold-email slides and", len(live.slides), "presentation slides")
