"""读取 Excel (.xlsx), Word (.docx), PDF 文件的文字内容"""

import sys
from pathlib import Path

# 兼容 Windows GBK 控制台编码
if sys.stdout.encoding and sys.stdout.encoding.lower() in ("gbk", "gb2312"):
    _orig_print = print
    def print(*args, **kwargs):
        text = " ".join(str(a) for a in args)
        try:
            _orig_print(text, **kwargs)
        except UnicodeEncodeError:
            _orig_print(text.encode(sys.stdout.encoding, "replace").decode(sys.stdout.encoding), **kwargs)


def read_excel(path: str) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    lines = [f"工作簿: {Path(path).name}"]
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        lines.append(f"\n=== 工作表: {sheet_name} ===")
        for row in ws.iter_rows(values_only=True):
            row_str = "\t".join(str(c) if c is not None else "" for c in row)
            lines.append(row_str)
    wb.close()
    return "\n".join(lines)


def read_word(path: str) -> str:
    from docx import Document
    doc = Document(path)
    lines = [f"文档: {Path(path).name}"]
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            lines.append(text)
    for i, table in enumerate(doc.tables):
        lines.append(f"\n=== 表格 {i + 1} ===")
        for row in table.rows:
            cells = "\t".join(cell.text.strip() for cell in row.cells)
            lines.append(cells)
    return "\n".join(lines)


def read_pdf(path: str) -> str:
    import pdfplumber
    lines = [f"PDF: {Path(path).name}"]
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            if text:
                lines.append(f"\n--- 第 {i + 1} 页 ---")
                lines.append(text.strip())
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        print("用法: python read_docs.py <文件路径1> [文件路径2 ...]")
        sys.exit(1)

    for path in sys.argv[1:]:
        p = Path(path)
        if not p.exists():
            print(f"\n[跳过] 文件不存在: {path}")
            continue

        suffix = p.suffix.lower()
        print(f"\n{'=' * 60}")
        print(f"文件: {p.resolve()}")
        print(f"{'=' * 60}")

        try:
            if suffix in (".xlsx", ".xlsm"):
                content = read_excel(str(p))
            elif suffix == ".docx":
                content = read_word(str(p))
            elif suffix == ".pdf":
                content = read_pdf(str(p))
            else:
                print(f"不支持的文件格式: {suffix}")
                print("支持的格式: .xlsx, .xlsm, .docx, .pdf")
                continue

            print(content if content.strip() else "(无文字内容)")
            print(f"\n--- 提取完成，共 {len(content)} 字符 ---")

        except Exception as e:
            print(f"读取失败: {e}")


if __name__ == "__main__":
    main()
