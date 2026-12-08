# Markdown and PDF delivery

Copy and fill the [report template](review-template.md). Keep section order, linked priorities, the coverage table, and walkthrough page breaks. Give each simulated user a unique anchor. Use relative paths for screenshots or portraits, and include images only when they are permitted for the review. Use plain linked names and headings if there are no portraits.

From the skill directory, run the renderer with Python 3.10 or later and the `reportlab`, `markdown-it-py`, and `pillow` packages installed in an isolated environment:

```sh
python scripts/render_review_pdf.py /path/to/review.md /path/to/review.pdf
```

For Markdown-only delivery, run `python scripts/render_review_pdf.py --validate-only /path/to/review.md`. Fix reported errors, then check the PDF page size, image legibility, and internal links against the Markdown. Give the requester both files by default.
