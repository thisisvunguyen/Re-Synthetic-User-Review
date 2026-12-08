# Markdown handoff and presentation PDF

Copy the [standard report template](review-template.md) to a review folder and fill its prompts. Keep its section order, linked priority findings, coverage table, and numbered walkthroughs. For partial coverage, record what was unavailable in the relevant section. Omit the design link if no URL was supplied.

Save the standalone Markdown for every completed review, including quick and partial reviews. Export the landscape PDF from the same Markdown. The PDF puts the task and priorities side by side, then shows the five or more people next to the coverage matrix. Walkthrough pages pair each finding with its screenshot, with room for continuation pages. The closing pages pair what was checked with real-user questions.

## Markdown handoff

Save the completed report as a `.md` file with a descriptive name. It is the source for the PDF and a standalone input for the next design workflow. Keep the task, selected roles, observations, outcomes, imagined reactions, decisions and coverage in the text so the review is usable when the next tool reads only the Markdown.

Put the referenced screenshots and portraits in the review folder and use relative paths. Apply crops or redactions to the referenced image files before delivery so both formats show the same evidence. When the Markdown and images need to travel together, include a ZIP with those files and their relative paths. Include only the assets referenced by the review.

## Presentation PDF

The printed header uses the supplied horizontal SMG logo and a quiet running title. The 16:9 layout uses quieter headings, two columns, and a light treatment for the coverage table. The renderer uses Avenir Next when available and its embedded font fallback on other hosts. The official logo is bundled locally from the [SMG Media Kit](https://swissmarketplace.group/media-kit/).

Use the bundled renderer for the standard 16:9 landscape PDF. It requires Python 3.10 or later, `reportlab`, `markdown-it-py` and `pillow`. Use dependencies already available in the host or install them into an isolated environment. From this skill folder:

```sh
python scripts/render_review_pdf.py /path/to/review.md /path/to/review.pdf
```

The renderer validates the report before writing the PDF, including the linked priorities and coverage table for the current template, five linked walkthroughs and a numbered journey for each person. For a Markdown-only request, run `python scripts/render_review_pdf.py --validate-only /path/to/review.md`. Use `--archived-review` only when re-exporting a completed report created before v0.17. Fix validation errors in the Markdown and rerun. If the host cannot run the validator or export the PDF, check the Markdown against the bundled template and report the limitation in the handoff. Confirm the files exist before linking them.

Start the Markdown with a single H1, then use H2s for the overview, people and closing sections. Use plain paragraphs, lists, quotes and simple tables. Put images on their own line with meaningful alt text. The renderer uses that text as a caption. Put the image files in or under the review Markdown folder and refer to them with relative paths. It reads local screenshots only.

- Keep the template’s page breaks between the priorities, coverage, each person and the closing sections. Check that images stay with their findings, including on continuation pages.
- Use a readable crop of the relevant area when a full screen would leave a page nearly empty. Keep enough surrounding context to identify the state, and use the same crop in Markdown and PDF.
- Capture at 2× scale when available, especially for small labels. Check any saved crop against the original and keep enough context to identify the state. Omit areas with credentials or personal details.
- If the bundled renderer is unavailable, explain the limitation and deliver the filled template as Markdown. If the review needs characters beyond the bundled fonts, use an approved export that preserves the template and explain the change.

## Persona portraits

Find each selected persona by name in the bundled [portrait library](../assets/portraits/portrait-library.md). It covers 20 core Persona Lab profiles, three professional variants and all six profiles from the SMG synthetic-user tester. Copy the matching images into the report folder. Use the same portrait in their overview entry and section heading. The PDF renderer displays both as circles. Put their role from the written profile in the image title on the H2.

Copy the [neutral avatar](../assets/portraits/scenario-variant.png) into the report folder for scenario variants. Use it in their overview entry and walkthrough heading. Give each variant a distinct label and link, and record the starting profile or brief role and the scenario assumption in the text.

In `Whose perspective we used`, give each person a portrait and linked name and role on the first line. Put their mission on the next line using a Markdown hard break. Use a unique lowercase anchor for each person, with hyphens and ASCII letters or digits, such as `persona-noa`. Add the matching anchor at the end of the H2. If a portrait is unavailable, keep the link on the name and use the same anchor on a plain H2.

```markdown
![Portrait of Noa](portraits/noa.jpg) [**Noa · Urgent rental seeker.**](#persona-noa)\
Noa needs to know whether the request went through.

## ![Portrait of Noa](portraits/noa.jpg "Urgent rental seeker") Noa · Sending the first request <a id="persona-noa"></a>
```

Open or render all pages. Check for the running header **SMG Real Estate - Synthetic User Review**, readable text and images, correct roles, circular avatars, and page numbers. Check that each overview avatar and name opens that person’s section in the PDF and each linked priority opens its supporting finding. Check that the Markdown links resolve and screenshots have captions beside the relevant findings. Deliver both files with a short summary and identify the Markdown for reuse and the PDF for presentation.
