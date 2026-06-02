# PageGuide Task Annotator

A local Streamlit annotator for creating PageGuide high-stakes task data from saved webpages.

## Setup

1. Install dependencies:

```bash
pip install streamlit pandas
```

2. Add saved webpages to the local `websites` folder:

```text
websites/
  example-medical-page.html
  legal/
    saved-case-page.html
```

Supported file types are `.html`, `.htm`, `.mhtml`, `.xhtml`, `.txt`, `.md`, and `.xml`.

3. Run the app:

```bash
streamlit run app.py
```

## Usage

- Select a webpage from the sidebar.
- Use **Question for this webpage** to switch between saved questions for the selected webpage.
- Click **Start New Question** to clear the annotation form and create another question for the same webpage.
- Use the sidebar **Preview zoom** control if the saved webpage text is too small.
- Use the sidebar **Preview width** control if the saved webpage is rendering like a narrow mobile page.
- Use the sidebar **Preview height** control if you want to see more of the webpage vertically.
- Review the webpage preview on the left.
- Fill out the annotation form on the right.
- For HTML pages, select text inside the webpage preview and click **Use selected text** to append it into the evidence span field. The preview uses a local Streamlit component so the selection is sent back into the form.
- Multiple evidence spans are separated with `; ` in `evidence_span`.
- When you return to a webpage with a saved annotation, the latest saved annotation for that webpage is loaded into the form.
- Saved evidence spans are highlighted in the HTML webpage preview for the currently selected question when exact matching text is found.
- If browser or file restrictions prevent direct selection capture, paste the evidence span manually.
- Optionally paste or edit `evidence_selector` with a CSS selector or XPath.
- Click **Save** to persist the annotation.
- Use **Previous** and **Next** to move through webpages.
- Use **Export CSV** to download the current CSV.

## Saved Data

Annotations are automatically saved locally to:

```text
annotations/annotations.json
annotations/annotations.csv
```

The CSV columns are:

```text
id, url, domain, question, choice_A, choice_B, choice_C, choice_D, correct_choice, evidence_span, evidence_selector
```

The JSON file also stores timestamp metadata for created or updated annotations.

## Notes

- Annotation IDs are stable for the same webpage path and question text.
- Saving after **Start New Question** creates another annotation for the same webpage.
- Saving while an existing question is selected updates that question only.
- The app creates `websites/` and `annotations/` automatically if they do not exist.
