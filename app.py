from __future__ import annotations

import base64
import csv
import hashlib
import html
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


APP_TITLE = "PageGuide Task Annotator"
WEBSITES_DIR = Path("websites")
DATA_DIR = Path("annotations")
JSON_PATH = DATA_DIR / "annotations.json"
CSV_PATH = DATA_DIR / "annotations.csv"
COMPONENT_DIR = Path(__file__).parent / "pageguide_viewer"
pageguide_viewer = components.declare_component("pageguide_viewer", path=COMPONENT_DIR)

CSV_COLUMNS = [
    "id",
    "url",
    "domain",
    "question",
    "choice_A",
    "choice_B",
    "choice_C",
    "choice_D",
    "correct_choice",
    "evidence_span",
    "evidence_selector",
]


def ensure_dirs() -> None:
    WEBSITES_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)


def load_annotations() -> list[dict[str, Any]]:
    if not JSON_PATH.exists():
        return []

    try:
        data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        st.warning(f"Could not parse {JSON_PATH}. Starting with an empty annotation list.")
        return []

    if isinstance(data, list):
        return data
    return []


def save_annotations(annotations: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    JSON_PATH.write_text(json.dumps(annotations, indent=2, ensure_ascii=False), encoding="utf-8")

    with CSV_PATH.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for annotation in annotations:
            writer.writerow({column: annotation.get(column, "") for column in CSV_COLUMNS})


def list_webpages() -> list[Path]:
    if not WEBSITES_DIR.exists():
        return []

    allowed_suffixes = {
        ".html",
        ".htm",
        ".mhtml",
        ".txt",
        ".md",
        ".xhtml",
        ".xml",
    }
    return sorted(
        [path for path in WEBSITES_DIR.rglob("*") if path.is_file() and path.suffix.lower() in allowed_suffixes],
        key=lambda path: str(path.relative_to(WEBSITES_DIR)).lower(),
    )


def stable_annotation_id(url: str, question: str) -> str:
    if question.strip():
        digest = hashlib.sha1(f"{url}|{question.strip()}".encode("utf-8")).hexdigest()[:12]
        return f"pg-{digest}"
    return f"pg-{uuid.uuid4().hex[:12]}"


def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


NEW_QUESTION_ID = "__new_question__"


def annotations_for_url(annotations: list[dict[str, Any]], url: str) -> list[dict[str, Any]]:
    return [annotation for annotation in annotations if annotation.get("url") == url and annotation.get("id")]


def annotation_by_id(annotations: list[dict[str, Any]], annotation_id: str) -> dict[str, Any] | None:
    return next((annotation for annotation in annotations if annotation.get("id") == annotation_id), None)


def latest_annotation_for_url(annotations: list[dict[str, Any]], url: str) -> dict[str, Any] | None:
    for annotation in reversed(annotations):
        if annotation.get("url") == url:
            return annotation
    return None


def annotation_label(annotation: dict[str, Any]) -> str:
    question = " ".join(str(annotation.get("question", "")).split())
    if not question:
        return "Untitled question"
    return question[:72] + ("..." if len(question) > 72 else "")


def split_evidence_spans(evidence_span: str) -> list[str]:
    return [part.strip() for part in evidence_span.split(";") if part.strip()]


def load_annotation_into_session(annotation: dict[str, Any] | None, selected_url: str) -> None:
    st.session_state.loaded_url = selected_url
    st.session_state.selected_annotation_id = annotation.get("id", NEW_QUESTION_ID) if annotation else NEW_QUESTION_ID
    st.session_state.domain = annotation.get("domain", "medical") if annotation else "medical"
    if st.session_state.domain not in {"medical", "legal", "financial"}:
        st.session_state.domain = "medical"
    st.session_state.question = annotation.get("question", "") if annotation else ""
    st.session_state.choice_A = annotation.get("choice_A", "") if annotation else ""
    st.session_state.choice_B = annotation.get("choice_B", "") if annotation else ""
    st.session_state.choice_C = annotation.get("choice_C", "") if annotation else ""
    st.session_state.choice_D = annotation.get("choice_D", "") if annotation else ""
    st.session_state.correct_choice = annotation.get("correct_choice", "A") if annotation else "A"
    if st.session_state.correct_choice not in {"A", "B", "C", "D"}:
        st.session_state.correct_choice = "A"
    st.session_state.evidence_span = annotation.get("evidence_span", "") if annotation else ""
    st.session_state.evidence_selector = annotation.get("evidence_selector", "") if annotation else ""
    st.session_state.last_evidence_event_id = ""


def make_file_data_url(path: Path) -> str:
    raw = path.read_bytes()
    encoded = base64.b64encode(raw).decode("ascii")
    mime = "text/html" if path.suffix.lower() in {".html", ".htm", ".xhtml"} else "text/plain"
    return f"data:{mime};base64,{encoded}"


def read_html(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def read_text_preview(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def append_semicolon_value(existing: str, new_value: str) -> str:
    cleaned = " ".join(new_value.split()).strip()
    if not cleaned:
        return existing

    parts = [part.strip() for part in existing.split(";") if part.strip()]
    if cleaned in parts:
        return existing
    parts.append(cleaned)
    return "; ".join(parts)


def render_webpage_preview(
    path: Path,
    preview_zoom: float,
    preview_width: int,
    preview_height: int,
    evidence_span: str,
) -> dict[str, str] | None:
    suffix = path.suffix.lower()
    relative_path = path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path
    st.markdown('<div class="section-title">Webpage Preview</div>', unsafe_allow_html=True)
    st.caption(str(relative_path))

    if suffix in {".html", ".htm", ".xhtml", ".mhtml"}:
        try:
            html_content = read_html(path) if suffix in {".html", ".htm", ".xhtml"} else ""
            data_url = "" if html_content else make_file_data_url(path)
        except OSError as exc:
            st.error(f"Unable to load webpage: {exc}")
            return None

        return pageguide_viewer(
            html_content=html_content,
            data_url=data_url,
            preview_zoom=preview_zoom,
            preview_width=preview_width,
            preview_height=preview_height,
            evidence_spans=split_evidence_spans(evidence_span),
            height=preview_height,
            default=None,
            key=f"viewer-{path}",
        )
    else:
        text = read_text_preview(path)
        st.text_area("Saved page text", value=text, height=max(preview_height - 80, 500), label_visibility="collapsed")
        return None


def render_empty_state() -> None:
    st.info("Add saved webpages to ./websites, then refresh this app.")
    st.markdown(
        """
        Supported file types: `.html`, `.htm`, `.mhtml`, `.xhtml`, `.txt`, `.md`, `.xml`.
        """
    )


def apply_styles() -> None:
    st.markdown(
        """
        <style>
          :root {
            --pg-border: #d8dee8;
            --pg-panel: #ffffff;
            --pg-muted: #647084;
            --pg-ink: #172033;
            --pg-blue: #2563eb;
            --pg-blue-dark: #1d4ed8;
            --pg-bg: #f6f8fb;
          }

          .stApp {
            background: var(--pg-bg);
            color: var(--pg-ink);
          }

          .main .block-container {
            max-width: 2160px;
            padding-top: 1rem;
            padding-bottom: 2.5rem;
            padding-left: 1rem;
            padding-right: 1rem;
          }

          .app-header {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            align-items: flex-end;
            border-bottom: 1px solid var(--pg-border);
            padding-bottom: 1rem;
            margin-bottom: 1rem;
          }

          .app-header h1 {
            font-size: 1.55rem;
            line-height: 1.15;
            margin: 0;
            letter-spacing: 0;
          }

          .progress-pill {
            border: 1px solid var(--pg-border);
            background: #eef4ff;
            color: #1e3a8a;
            border-radius: 999px;
            font-weight: 650;
            padding: 0.45rem 0.75rem;
            white-space: nowrap;
          }

          .card {
            background: var(--pg-panel);
            border: 1px solid var(--pg-border);
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            margin-bottom: 1rem;
          }

          .section-title {
            font-size: 0.86rem;
            font-weight: 750;
            color: #25324a;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.45rem;
          }

          .viewer-shell {
            background: #ffffff;
            border: 1px solid #d8dee8;
            border-radius: 8px;
            overflow: hidden;
            width: 100%;
          }

          .viewer-toolbar {
            min-height: 42px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 8px 10px;
            border-bottom: 1px solid #d8dee8;
            background: #f8fafc;
            color: #475569;
            font: 13px/1.35 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          }

          .viewer-toolbar button {
            border: 1px solid #1d4ed8;
            background: #2563eb;
            color: #ffffff;
            border-radius: 6px;
            padding: 6px 10px;
            font-weight: 650;
            cursor: pointer;
            white-space: nowrap;
          }

          .viewer-toolbar button:hover {
            background: #1d4ed8;
          }

          #page-frame {
            display: block;
            width: 100%;
            border: 0;
            background: #ffffff;
          }

          div[data-testid="stVerticalBlock"] > div:has(> .card-start) {
            background: #ffffff;
            border: 1px solid var(--pg-border);
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            margin-bottom: 1rem;
          }

          .stButton > button,
          .stDownloadButton > button {
            border-radius: 7px;
            font-weight: 700;
            min-height: 42px;
            white-space: nowrap;
          }

          .stButton > button[kind="primary"] {
            background: var(--pg-blue);
            border-color: var(--pg-blue);
          }

          .stButton > button[kind="primary"]:hover {
            background: var(--pg-blue-dark);
            border-color: var(--pg-blue-dark);
          }

          label {
            font-weight: 650 !important;
            color: #263448 !important;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon=":memo:", layout="wide")
    ensure_dirs()
    apply_styles()

    webpages = list_webpages()
    annotations = load_annotations()

    if "page_index" not in st.session_state:
        st.session_state.page_index = 0
    if webpages:
        st.session_state.page_index = min(st.session_state.page_index, len(webpages) - 1)
    else:
        st.session_state.page_index = 0

    if "last_save_message" not in st.session_state:
        st.session_state.last_save_message = ""
    if "evidence_span" not in st.session_state:
        st.session_state.evidence_span = ""
    if "evidence_selector" not in st.session_state:
        st.session_state.evidence_selector = ""
    if "last_evidence_event_id" not in st.session_state:
        st.session_state.last_evidence_event_id = ""
    if "loaded_url" not in st.session_state:
        st.session_state.loaded_url = ""
    if "selected_annotation_id" not in st.session_state:
        st.session_state.selected_annotation_id = NEW_QUESTION_ID

    progress = f"Website {st.session_state.page_index + 1} of {len(webpages)}" if webpages else "Website 0 of 0"
    st.markdown(
        f"""
        <div class="app-header">
          <h1>{APP_TITLE}</h1>
          <div class="progress-pill">{html.escape(progress)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not webpages:
        render_empty_state()
        return

    selected_path = webpages[st.session_state.page_index]
    selected_url = str(selected_path)
    relative_options = [str(path.relative_to(WEBSITES_DIR)) for path in webpages]
    selected_label = str(selected_path.relative_to(WEBSITES_DIR))
    webpage_annotations = annotations_for_url(annotations, selected_url)

    if st.session_state.loaded_url != selected_url:
        load_annotation_into_session(latest_annotation_for_url(annotations, selected_url), selected_url)

    with st.sidebar:
        st.subheader("Webpages")
        chosen_label = st.selectbox(
            "Current webpage",
            relative_options,
            index=relative_options.index(selected_label),
        )
        if chosen_label != selected_label:
            st.session_state.page_index = relative_options.index(chosen_label)
            st.rerun()

        question_options = [NEW_QUESTION_ID] + [annotation["id"] for annotation in webpage_annotations]
        if st.session_state.selected_annotation_id not in question_options:
            st.session_state.selected_annotation_id = NEW_QUESTION_ID
        selected_question_id = st.selectbox(
            "Question for this webpage",
            question_options,
            index=question_options.index(st.session_state.selected_annotation_id),
            format_func=lambda option: "New question"
            if option == NEW_QUESTION_ID
            else annotation_label(annotation_by_id(webpage_annotations, option) or {}),
        )
        if selected_question_id != st.session_state.selected_annotation_id:
            selected_annotation = annotation_by_id(webpage_annotations, selected_question_id)
            load_annotation_into_session(selected_annotation, selected_url)
            st.rerun()

        if st.button("Start New Question", use_container_width=True):
            load_annotation_into_session(None, selected_url)
            st.session_state.last_save_message = ""
            st.rerun()

        preview_zoom = st.slider(
            "Preview zoom",
            min_value=0.75,
            max_value=2.5,
            value=0.75,
            step=0.05,
            help="Increase this if the saved webpage appears too small.",
        )
        preview_width = st.slider(
            "Preview width",
            min_value=700,
            max_value=1800,
            value=750,
            step=50,
            help="Increase this to give the embedded webpage a normal desktop width.",
        )
        preview_height = st.slider(
            "Preview height",
            min_value=700,
            max_value=2200,
            value=1700,
            step=100,
            help="Increase this to show more of the saved webpage at once.",
        )
        st.caption(f"Saving to {JSON_PATH} and {CSV_PATH}")

    left, right = st.columns([3.2, 1], gap="medium")

    with left:
        st.markdown('<div class="card-start"></div>', unsafe_allow_html=True)
        selected_evidence = render_webpage_preview(
            selected_path,
            preview_zoom,
            preview_width,
            preview_height,
            st.session_state.evidence_span,
        )

    if isinstance(selected_evidence, dict):
        event_id = selected_evidence.get("event_id", "")
        if event_id and event_id != st.session_state.last_evidence_event_id:
            changed_evidence = False
            if selected_evidence.get("evidence_span"):
                st.session_state.evidence_span = append_semicolon_value(
                    st.session_state.evidence_span,
                    selected_evidence["evidence_span"],
                )
                changed_evidence = True
            if selected_evidence.get("evidence_selector"):
                st.session_state.evidence_selector = append_semicolon_value(
                    st.session_state.evidence_selector,
                    selected_evidence["evidence_selector"],
                )
                changed_evidence = True
            st.session_state.last_evidence_event_id = event_id
            if changed_evidence:
                st.rerun()

    with right:
        st.markdown('<div class="card-start"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Task Annotation</div>', unsafe_allow_html=True)
        if st.session_state.selected_annotation_id == NEW_QUESTION_ID:
            st.caption("Creating a new question for this webpage.")
        else:
            st.caption("Editing the selected saved question.")
        domain = st.selectbox("domain", ["medical", "legal", "financial"], key="domain")
        question = st.text_area("question", height=95, key="question")

        st.markdown('<div class="card-start"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Answer Choices</div>', unsafe_allow_html=True)
        choice_a = st.text_input("choice_A", key="choice_A")
        choice_b = st.text_input("choice_B", key="choice_B")
        choice_c = st.text_input("choice_C", key="choice_C")
        choice_d = st.text_input("choice_D", key="choice_D")
        correct_choice = st.radio("correct_choice", ["A", "B", "C", "D"], horizontal=True, key="correct_choice")

        st.markdown('<div class="card-start"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Evidence Span</div>', unsafe_allow_html=True)
        evidence_span = st.text_area(
            "evidence supporting span",
            height=115,
            key="evidence_span",
            help="Select text in the preview and click Use selected text, or paste the evidence manually.",
        )
        evidence_selector = st.text_input(
            "evidence_selector",
            key="evidence_selector",
            help="Auto-filled when the preview can derive a CSS selector. You can also paste an XPath or selector manually.",
        )

        st.markdown('<div class="card-start"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Export Controls</div>', unsafe_allow_html=True)
        nav_prev, nav_next = st.columns(2, gap="small")

        with nav_prev:
            if st.button("Previous", use_container_width=True, disabled=st.session_state.page_index <= 0):
                st.session_state.page_index -= 1
                st.rerun()

        with nav_next:
            if st.button("Next", use_container_width=True, disabled=st.session_state.page_index >= len(webpages) - 1):
                st.session_state.page_index += 1
                st.rerun()

        save_col, export_col = st.columns(2, gap="small")
        with save_col:
            save_clicked = st.button("Save", type="primary", use_container_width=True)

        with export_col:
            csv_bytes = CSV_PATH.read_bytes() if CSV_PATH.exists() else ",".join(CSV_COLUMNS).encode("utf-8")
            st.download_button(
                "Export CSV",
                data=csv_bytes,
                file_name="pageguide_annotations.csv",
                mime="text/csv",
                use_container_width=True,
            )

        if save_clicked:
            required_missing = [
                label
                for label, value in {
                    "question": question,
                    "choice_A": choice_a,
                    "choice_B": choice_b,
                    "choice_C": choice_c,
                    "choice_D": choice_d,
                    "evidence_span": evidence_span,
                }.items()
                if not str(value).strip()
            ]

            if required_missing:
                st.error(f"Fill required fields before saving: {', '.join(required_missing)}")
            else:
                selected_annotation_id = st.session_state.selected_annotation_id
                annotation_id = (
                    selected_annotation_id
                    if selected_annotation_id != NEW_QUESTION_ID
                    else stable_annotation_id(selected_url, question)
                )
                annotation = {
                    "id": annotation_id,
                    "url": selected_url,
                    "domain": domain,
                    "question": question.strip(),
                    "choice_A": choice_a.strip(),
                    "choice_B": choice_b.strip(),
                    "choice_C": choice_c.strip(),
                    "choice_D": choice_d.strip(),
                    "correct_choice": correct_choice,
                    "evidence_span": evidence_span.strip(),
                    "evidence_selector": evidence_selector.strip(),
                    "created_at": current_timestamp(),
                }

                existing_index = next(
                    (
                        index
                        for index, item in enumerate(annotations)
                        if item.get("id") == annotation["id"]
                    ),
                    None,
                )
                if existing_index is None:
                    annotations.append(annotation)
                else:
                    annotation["created_at"] = annotations[existing_index].get("created_at", annotation["created_at"])
                    annotation["updated_at"] = current_timestamp()
                    annotations[existing_index] = annotation

                save_annotations(annotations)
                st.session_state.selected_annotation_id = annotation["id"]
                st.session_state.loaded_url = selected_url
                st.session_state.last_save_message = f"Saved annotation for {selected_label}."
                st.rerun()

        elif st.session_state.last_save_message:
            st.success(st.session_state.last_save_message)

        preview_rows = [{column: row.get(column, "") for column in CSV_COLUMNS} for row in annotations[-8:]]
        st.markdown('<div class="section-title">Saved Annotations Preview</div>', unsafe_allow_html=True)
        if preview_rows:
            st.dataframe(pd.DataFrame(preview_rows), use_container_width=True, hide_index=True, height=230)
        else:
            st.caption("No annotations saved yet.")


if __name__ == "__main__":
    main()
