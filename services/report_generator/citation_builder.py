"""APA-like bibliography formatting with consulted / secondary separation.

A reference is written under "Works consulted" only when the publication itself was
read.  A work that is known only through another author's discussion of it is written
under "Secondary citations" and always carries the "cited in" form, so that an
attribution reached through a book can never be presented as a directly consulted
source.
"""
from docx.shared import Inches, Pt


class CitationBuilder:
    def __init__(self, doc):
        self.doc = doc

    @staticmethod
    def _doi_url(doi):
        if not doi:
            return None
        doi = str(doi).strip()
        return doi if doi.startswith("http://") or doi.startswith("https://") else f"https://doi.org/{doi}"

    @staticmethod
    def _year(ref):
        return str(ref.year) if ref.year else "n.d."

    def format_reference(self, ref):
        authors = (ref.authors or "Anonymous").strip().rstrip(".")
        year = self._year(ref)
        title = (ref.title or "Untitled").strip().rstrip(".")
        kind = (ref.source_type or "Book").lower()
        parts = [f"{authors} ({year})."]
        if "paper" in kind or "article" in kind or "journal" in kind:
            parts.append(f"{title}.")
            journal = (ref.journal_name or "").strip()
            if journal:
                journal_part = f"{journal}"
                if ref.volume:
                    journal_part += f", {ref.volume}"
                if ref.issue:
                    journal_part += f"({ref.issue})"
                if ref.page_range:
                    journal_part += f", {ref.page_range}"
                parts.append(journal_part + ".")
        elif "website" in kind or "webpage" in kind or "web" == kind:
            parts.append(f"{title}.")
            if ref.publisher:
                parts.append(f"{ref.publisher}.")
            if ref.access_date:
                parts.append(f"Retrieved {ref.access_date}, from")
            if ref.url:
                parts.append(str(ref.url))
        else:
            if getattr(ref, "edition", None):
                title += f" ({ref.edition})"
            parts.append(f"{title}.")
            if ref.publisher:
                parts.append(f"{ref.publisher}.")
            if ref.isbn:
                parts.append(f"ISBN {ref.isbn}.")
        doi_url = self._doi_url(getattr(ref, "doi", None))
        if doi_url:
            parts.append(doi_url)
        elif ref.url and not ("website" in kind or "webpage" in kind or kind == "web"):
            parts.append(str(ref.url))
        return " ".join(p for p in parts if p)

    #: Source types / fields that mark a reference the generator never opened.
    _SECONDARY_FLAGS = ("cited in", "secondary", "quoted in", "as cited in")

    @classmethod
    def citation_status(cls, ref) -> str:
        """Return 'consulted' or 'secondary' for a reference record."""
        role = str(getattr(ref, "citation_role", "") or "").strip().casefold()
        if role in {"secondary", "cited_in"}:
            return "secondary"
        if role == "consulted":
            return "consulted"
        haystack = " ".join(str(getattr(ref, field, "") or "") for field in
                            ("title", "publisher", "notes", "url", "journal_name")).casefold()
        if any(flag in haystack for flag in cls._SECONDARY_FLAGS):
            return "secondary"
        return "consulted"

    @staticmethod
    def consulted_in(ref):
        for field in ("cited_in", "notes", "publisher"):
            value = getattr(ref, field, None)
            if value and "cited in" in str(value).casefold():
                return str(value)
        return None

    def format_secondary(self, ref) -> str:
        parent = self.consulted_in(ref) or "the consulted source"
        authors = (ref.authors or "Anonymous").strip().rstrip(".")
        surname = authors.split(";")[0].split(" and ")[0].split(" & ")[0].strip()
        year = self._year(ref)
        return (f"{surname} ({year}, cited in {parent}). Not consulted directly; "
                f"bibliographic details unverified.")

    def add_references_section(self, references: list[dict]) -> None:
        self.doc.add_heading("10. References and bibliographic attribution", level=1)
        self.doc.add_paragraph(
            "A reference appears under 10.1 only if the publication itself was consulted. "
            "A work known only through another author's discussion of it appears under 10.2 "
            "in the form \u201cAuthor (year, cited in Source)\u201d and is never described as "
            "consulted."
        )
        unique = {}
        for item in references or []:
            ref = item.get("reference")
            if ref:
                unique[ref.id] = ref
        if not unique:
            self.doc.add_paragraph("No bibliographic references were cited in this report.")
            return

        consulted, secondary = [], []
        for ref in unique.values():
            (secondary if self.citation_status(ref) == "secondary" else consulted).append(ref)

        self.doc.add_heading("10.1. Works consulted", level=2)
        if not consulted:
            self.doc.add_paragraph(
                "No publication was consulted directly; all attributions in this report are "
                "secondary."
            )
        for ref in sorted(consulted, key=lambda r: ((r.authors or "").casefold(),
                                                    str(r.year or ""), (r.title or "").casefold())):
            self._write_reference(ref)

        if secondary:
            self.doc.add_heading(
                "10.2. Secondary citations (originals not consulted)", level=2)
            for ref in sorted(secondary, key=lambda r: ((r.authors or "").casefold(),
                                                        str(r.year or ""), (r.title or "").casefold())):
                para = self.doc.add_paragraph()
                para.paragraph_format.left_indent = Inches(0.5)
                para.paragraph_format.first_line_indent = Inches(-0.5)
                para.add_run(self.format_secondary(ref))

    def _write_reference(self, ref):
        if True:
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.5)
            para.paragraph_format.first_line_indent = Inches(-0.5)
            para.paragraph_format.space_after = Pt(6)
            authors = (ref.authors or "Anonymous").strip().rstrip(".")
            para.add_run(f"{authors} ({self._year(ref)}). ")
            kind = (ref.source_type or "Book").lower()
            title = (ref.title or "Untitled").strip().rstrip(".")

            if "paper" in kind or "article" in kind or "journal" in kind:
                para.add_run(title).italic = True
                para.add_run(". ")
                if ref.journal_name:
                    para.add_run(ref.journal_name).italic = True
                    if ref.volume:
                        para.add_run(f", {ref.volume}").italic = True
                    if ref.issue:
                        para.add_run(f"({ref.issue})")
                    if ref.page_range:
                        para.add_run(f", {ref.page_range}")
                    para.add_run(".")
            elif "website" in kind or "webpage" in kind or kind == "web":
                para.add_run(title).italic = True
                para.add_run(". ")
                if ref.publisher:
                    para.add_run(f"{ref.publisher}. ")
                if ref.access_date:
                    para.add_run(f"Retrieved {ref.access_date}, from ")
                if ref.url:
                    para.add_run(str(ref.url))
            else:
                title_run = para.add_run(title)
                title_run.italic = True
                if getattr(ref, "edition", None):
                    para.add_run(f" ({ref.edition})")
                para.add_run(". ")
                if ref.publisher:
                    para.add_run(f"{ref.publisher}.")
                if ref.isbn:
                    para.add_run(f" ISBN {ref.isbn}.")

            doi_url = self._doi_url(getattr(ref, "doi", None))
            if doi_url:
                para.add_run(f" {doi_url}")
            elif ref.url and not ("website" in kind or "webpage" in kind or kind == "web"):
                para.add_run(f" {ref.url}")