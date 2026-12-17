"""
Cổng nghiệm thu cuối G3: Kiểm thử đồng bộ tuyệt đối giữa Artifacts thực nghiệm
và toàn bộ hồ sơ bàn giao cho sinh viên Hà Quang Dự (.md, .docx, .pptx, README.md).
"""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"

FORBIDDEN_STALE_STRINGS = [
    "5.263,9",
    "10.575,8",
    "5.246",
    "9.140",
    "16.265",
    "25,7",
    "51,1",
    "TypeScript",
    "0,1112",
    "< 60 ms",
    "dưới 60 ms",
    "dưới 15 MB",
    "7,7 sản phẩm",
    "Nhóm chúng em",
]


def _extract_docx_text(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def _extract_pptx_text(path: Path) -> tuple[str, int, int]:
    prs = Presentation(str(path))
    parts = []
    notes_count = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        parts.append(cell.text)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            notes_count += 1
            parts.append(slide.notes_slide.notes_text_frame.text)
    return "\n".join(parts), len(prs.slides), notes_count


def test_markdown_and_readme_free_of_stale_claims():
    targets = [
        ROOT / "README.md",
        DOCS_DIR / "01_Bao_Cao_DATN_353_Ha_Quang_Du.md",
        DOCS_DIR / "02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.md",
        DOCS_DIR / "04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.md",
    ]
    for path in targets:
        assert path.exists(), f"Thiếu tệp {path}"
        content = path.read_text(encoding="utf-8")
        for bad in FORBIDDEN_STALE_STRINGS:
            assert bad not in content, f"Phát hiện chuỗi cũ '{bad}' trong {path.name}"


def test_word_deliverables_synced_and_images_embedded():
    thesis_docx = DOCS_DIR / "01_Bao_Cao_DATN_353_Ha_Quang_Du.docx"
    study_docx = DOCS_DIR / "02_Cam_Nang_Tu_Hoc_Code_Va_30_Cau_Van_Dap_Ha_Quang_Du.docx"
    demo_docx = DOCS_DIR / "04_Kich_Ban_Thuyet_Trinh_Demo_90s_Va_Huong_Dan_Git.docx"

    for p in (thesis_docx, study_docx, demo_docx):
        assert p.exists() and p.stat().st_size > 20_000, f"Tệp Word {p.name} chưa được xuất hợp lệ"
        txt = _extract_docx_text(p)
        for bad in FORBIDDEN_STALE_STRINGS:
            assert bad not in txt, f"Phát hiện chuỗi cũ '{bad}' trong {p.name}"

    thesis_txt = _extract_docx_text(thesis_docx)
    # Đối chiếu số Bảng 4.9 mới từ replenishment_plan_28d.json
    for expected in ["2.627,3", "10,02", "28,78", "3.414", "5.319,0", "10,10", "6.097", "10.722,2", "10,16", "11.521"]:
        assert expected in thesis_txt, f"Thiếu số tồn kho chuẩn hóa '{expected}' trong quyển báo cáo Word"

    # Kiểm tra đủ 13 hình nhúng trong quyển báo cáo (3 sơ đồ kiến trúc + 6 biểu đồ ML 300 DPI + 4 ảnh chụp Web thật)
    doc = Document(str(thesis_docx))
    assert len(doc.inline_shapes) == 13, f"Kỳ vọng 13 hình nhúng trong báo cáo Word, thực tế có {len(doc.inline_shapes)}"


def test_pptx_slides_synced_with_notes_and_inventory():
    pptx_path = DOCS_DIR / "03_Slide_Bao_Ve_DATN_353_Ha_Quang_Du.pptx"
    assert pptx_path.exists() and pptx_path.stat().st_size > 500_000
    ppt_txt, n_slides, n_notes = _extract_pptx_text(pptx_path)
    assert n_slides == 16, f"Kỳ vọng 16 slide, thực tế {n_slides}"
    assert n_notes == 16, f"Kỳ vọng đủ 16 Speaker Notes cho Hà Quang Dự, thực tế {n_notes}"

    for bad in FORBIDDEN_STALE_STRINGS:
        assert bad not in ppt_txt, f"Phát hiện chuỗi cũ '{bad}' trong Slide PPTX"

    for expected in ["2.627,3", "10,02", "3.414", "5.319,0", "10,10", "6.097", "10.722,2", "10,16", "11.521"]:
        assert expected in ppt_txt, f"Thiếu số tồn kho chuẩn hóa '{expected}' trên Slide 11"


def test_offline_swagger_and_artifacts_present():
    assert (ROOT / "backend" / "static" / "swagger" / "swagger-ui-bundle.js").exists()
    assert (ROOT / "frontend" / "dist" / "index.html").exists()
    repl = json.loads((ROOT / "artifacts" / "inventory" / "replenishment_plan_28d.json").read_text(encoding="utf-8"))
    assert len(repl) == 120
