"""Document nodes (docs/nodes/documents/README.md), in Documents' Document, PDF and Spreadsheet:
documents read as Markdown (`reading`) and written from it and converted (`writing`), PDFs read by
PDFium (`pdf`), and changed (`pdf_pages`) and their metadata, forms and encryption set
(`pdf_fields`) by pypdf, and spreadsheets read by calamine and written (`spreadsheets`), changed
(`spreadsheet_edits`), and sorted, filtered and filled from a CSV (`sheet_data`), each through an
operation. A document is its file, by path, and its text is a string, so the text nodes, prompts
and agents take it as it is."""

from . import (
    pdf,
    pdf_fields,
    pdf_pages,
    reading,
    sheet_data,
    spreadsheet_edits,
    spreadsheets,
    writing,
)

MODULES = (
    reading,
    writing,
    pdf,
    pdf_pages,
    pdf_fields,
    spreadsheets,
    spreadsheet_edits,
    sheet_data,
)
