"""GPRD Depositional Environment Interpretation page."""
import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QDialog, QFormLayout, QDialogButtonBox, QTextEdit, QAbstractItemView,
    QSplitter, QGroupBox,
)

from database.session import get_session
from database.models import (
    PetrographicAnalysis, RockClassification, DepositionalEnvironment,
)
from services.reference_service import ReferenceService
from services.depositional_environment_service import DepositionalEnvironmentService


STRENGTH_LABELS = {
    "strongly_supported":   "Strongly supported",
    "moderately_supported": "Moderately supported",
    "weakly_supported":     "Weakly supported",
    "insufficient_evidence": "Insufficient evidence",
}
STATUS_LABELS = {
    "proposed": "Proposed",
    "accepted": "Accepted",
    "modified": "Modified",
    "rejected": "Rejected",
}


# =========================================================================
# Dialogs
# =========================================================================

class ModifyInterpretationDialog(QDialog):
    def __init__(self, environments, current_code=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Modify Interpretation")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.env_combo = QComboBox()
        for env in environments:
            self.env_combo.addItem(env.name, env.code)
            if current_code and env.code == current_code:
                self.env_combo.setCurrentIndex(self.env_combo.count() - 1)
        form.addRow("New primary environment:", self.env_combo)

        self.by_edit = QLineEdit()
        self.by_edit.setPlaceholderText("Your name")
        form.addRow("Validated by:", self.by_edit)

        self.comment_edit = QTextEdit()
        self.comment_edit.setPlaceholderText("Reason for modification...")
        self.comment_edit.setMinimumHeight(90)
        form.addRow("Comments:", self.comment_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return (
            self.env_combo.currentData(),
            self.comment_edit.toPlainText().strip(),
            self.by_edit.text().strip() or None,
        )


class RejectInterpretationDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Reject Interpretation")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.by_edit = QLineEdit()
        self.by_edit.setPlaceholderText("Your name")
        form.addRow("Rejected by:", self.by_edit)

        self.reason_edit = QTextEdit()
        self.reason_edit.setPlaceholderText("Explain why the interpretation is rejected...")
        self.reason_edit.setMinimumHeight(110)
        form.addRow("Reason:", self.reason_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return (
            self.reason_edit.toPlainText().strip(),
            self.by_edit.text().strip() or None,
        )


# =========================================================================
# Main page
# =========================================================================

class DepositionalEnvironmentPage(QWidget):
    """Interpret, review and validate depositional environments."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.refresh_data()

    # ---------------------------------------------------------------------
    # UI construction
    # ---------------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 22)
        root.setSpacing(12)

        title = QLabel("Depositional Environment")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Suggest, review and validate the depositional setting for classified analyses."
        )
        subtitle.setObjectName("pageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # --- toolbar ---
        bar = QHBoxLayout()
        self.btn_interpret = QPushButton("Interpret Selected")
        self.btn_interpret.setObjectName("addButton")
        self.btn_interpret.clicked.connect(self._on_interpret)
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self.refresh_data)

        self.status_filter = QComboBox()
        self.status_filter.addItem("All analyses", None)
        self.status_filter.addItem("Proposed", "proposed")
        self.status_filter.addItem("Accepted", "accepted")
        self.status_filter.addItem("Modified", "modified")
        self.status_filter.addItem("Rejected", "rejected")
        self.status_filter.currentIndexChanged.connect(self.refresh_data)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search analysis code, sample, rock name...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh_data)

        bar.addWidget(self.btn_interpret)
        bar.addWidget(self.btn_refresh)
        bar.addSpacing(8)
        bar.addWidget(QLabel("Status:"))
        bar.addWidget(self.status_filter)
        bar.addWidget(self.search_edit, 1)
        root.addLayout(bar)

        self.info_label = QLabel("0 analyses")
        self.info_label.setObjectName("pageSubtitle")
        root.addWidget(self.info_label)

        # --- split: table (left) + detail (right) ---
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left — table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Analysis", "Sample", "Final Rock Name",
            "Primary Environment", "Evidence", "Status",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.table)

        # Right — detail panel
        right_scroll_widget = QWidget()
        right_layout = QVBoxLayout(right_scroll_widget)
        right_layout.setContentsMargins(6, 0, 0, 0)

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setStyleSheet(
            "background-color: #FAFBFC; border: 1px solid #D8E0E8; padding: 10px;"
        )
        right_layout.addWidget(self.detail_text, 1)

        actions = QGroupBox("Actions")
        actions_layout = QHBoxLayout(actions)
        self.btn_accept = QPushButton("Accept")
        self.btn_accept.setStyleSheet("background: #C8E6C9; font-weight: bold;")
        self.btn_accept.clicked.connect(self._on_accept)
        self.btn_modify = QPushButton("Modify…")
        self.btn_modify.clicked.connect(self._on_modify)
        self.btn_reject = QPushButton("Reject…")
        self.btn_reject.setStyleSheet("background: #FFCDD2;")
        self.btn_reject.clicked.connect(self._on_reject)
        self.btn_rerun = QPushButton("Re-run Interpretation")
        self.btn_rerun.clicked.connect(self._on_rerun)

        actions_layout.addWidget(self.btn_accept)
        actions_layout.addWidget(self.btn_modify)
        actions_layout.addWidget(self.btn_reject)
        actions_layout.addStretch()
        actions_layout.addWidget(self.btn_rerun)

        right_layout.addWidget(actions)
        splitter.addWidget(right_scroll_widget)
        splitter.setSizes([520, 640])

        root.addWidget(splitter, 1)

        self._set_action_buttons_enabled(False)

        # styling (matches samples_page tone)
        self.setStyleSheet("""
            QWidget { color: #243447; }
            QLabel#pageTitle { color: #1D3557; font-size: 22px; font-weight: 700; }
            QLabel#pageSubtitle { color: #536579; }
            QLineEdit, QComboBox {
                background: #FFFFFF; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 7px;
            }
            QTableWidget {
                background: #FFFFFF; alternate-background-color: #F3F6FA;
                color: #243447; gridline-color: #D8E0E8; border: 1px solid #CFD8E3;
                selection-background-color: #D6E8FA; selection-color: #17324D;
            }
            QHeaderView::section {
                background: #E7EDF4; color: #243447; padding: 8px;
                border: 0; border-bottom: 1px solid #C7D2DE; font-weight: 600;
            }
            QPushButton {
                background: #E5ECF3; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 8px 12px; font-weight: 600;
            }
            QPushButton:hover { background: #D6E4F0; }
            QPushButton#addButton {
                background: #287A4B; color: white; border: 1px solid #236B42;
            }
            QPushButton#addButton:hover { background: #21683F; }
        """)

    # ---------------------------------------------------------------------
    # Data loading
    # ---------------------------------------------------------------------
    def refresh_data(self, *_args):
        try:
            status = self.status_filter.currentData()
            keyword = self.search_edit.text().strip().lower()

            with get_session() as session:
                query = (
                    session.query(PetrographicAnalysis)
                    .filter(PetrographicAnalysis.classification.has())
                )
                analyses = query.order_by(PetrographicAnalysis.id.desc()).all()

                rows = []
                for a in analyses:
                    cls = a.classification
                    interp = a.depositional_interpretation

                    if status and (not interp or interp.status != status):
                        continue

                    final_name = cls.final_name if cls else None
                    sample_text = a.sample.sample_code if a.sample else "—"
                    analysis_code = a.analysis_code

                    # text search
                    haystack = " ".join(filter(None, [
                        analysis_code, sample_text, final_name or "",
                    ])).lower()
                    if keyword and keyword not in haystack:
                        continue

                    primary_env = (
                        interp.primary_environment.name
                        if interp and interp.primary_environment else "—"
                    )
                    strength = (
                        STRENGTH_LABELS.get(interp.evidence_strength, interp.evidence_strength)
                        if interp else "—"
                    )
                    status_text = (
                        STATUS_LABELS.get(interp.status, interp.status)
                        if interp else "Not interpreted"
                    )

                    rows.append({
                        "analysis_id": a.id,
                        "values": [
                            analysis_code,
                            sample_text,
                            final_name or "(not finalised)",
                            primary_env,
                            strength,
                            status_text,
                        ],
                    })

            self._populate_table(rows)
            self.info_label.setText(f"{len(rows)} analysis(es)")
        except Exception as exc:
            QMessageBox.critical(
                self, "Depositional Environment",
                f"Could not load data:\n{exc}",
            )

    def _populate_table(self, rows):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        for record in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, value in enumerate(record["values"]):
                cell = QTableWidgetItem(str(value))
                cell.setData(Qt.ItemDataRole.UserRole, record["analysis_id"])
                self.table.setItem(row, column, cell)
        self.table.setSortingEnabled(True)

    # ---------------------------------------------------------------------
    # Selection → load detail
    # ---------------------------------------------------------------------
    def _selected_analysis_id(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return None
        cell = self.table.item(selected[0].row(), 0)
        return cell.data(Qt.ItemDataRole.UserRole) if cell else None

    def _on_selection_changed(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            self.detail_text.setHtml(
                "<p style='color:#777;font-style:italic'>"
                "Select an analysis on the left.</p>"
            )
            self._set_action_buttons_enabled(False)
            return

        with get_session() as session:
            svc = DepositionalEnvironmentService(session)
            vm = svc.get_view_model(analysis_id)

            # Load classification info for the header
            analysis = (
                session.query(PetrographicAnalysis)
                .filter_by(id=analysis_id).first()
            )
            cls = analysis.classification if analysis else None
            final_name = cls.final_name if cls else None

        self._render_detail(analysis_id, final_name, vm)

    def _render_detail(self, analysis_id, final_name, vm):
        html = f"<h3 style='margin-top:0;color:#1D3557'>Analysis #{analysis_id}</h3>"
        if final_name:
            html += f"<p><b>Final classification:</b> <span style='color:#1565c0'>{final_name}</span></p>"

        if vm is None:
            html += (
                "<p style='color:#b71c1c;font-style:italic'>"
                "No interpretation yet. Select this row and click "
                "<b>Interpret Selected</b>.</p>"
            )
            self.detail_text.setHtml(html)
            self._set_action_buttons_enabled(False)
            self.btn_rerun.setEnabled(False)
            return

        # Primary + strength + status
        html += "<hr>"
        html += (
            f"<p><b>Primary environment:</b> "
            f"<span style='font-size:13pt;color:#2e7d32'>{vm['primary_environment'] or '—'}</span><br>"
            f"<b>Evidence strength:</b> {STRENGTH_LABELS.get(vm['evidence_strength'], vm['evidence_strength'])}<br>"
            f"<b>Status:</b> {STATUS_LABELS.get(vm['status'], vm['status'])}"
        )
        if vm["validated_by"]:
            html += f" <span style='color:#666'>(validated by {vm['validated_by']})</span>"
        html += "</p>"

        # Diagnostic evidence
        html += "<h4 style='color:#1D3557'>Diagnostic evidence</h4>"
        html += self._format_diagnostic(vm["diagnostic_features_json"])

        # Reasoning
        if vm["reasoning"]:
            html += "<h4 style='color:#1D3557'>Reasoning</h4>"
            html += (
                f"<p style='white-space:pre-wrap;color:#333'>"
                f"{vm['reasoning']}</p>"
            )

        # User comments if modified/rejected
        if vm["user_comments"]:
            html += "<h4 style='color:#1D3557'>Geologist's comments</h4>"
            html += (
                f"<p style='white-space:pre-wrap;color:#666;font-style:italic'>"
                f"{vm['user_comments']}</p>"
            )

        # Evidence passages with citations
        if vm["evidence"]:
            html += "<h4 style='color:#1D3557'>Supporting passages</h4>"
            for i, ev in enumerate(vm["evidence"], 1):
                page_ref = (
                    ev["printed_page"] if ev["printed_page"]
                    else f"PDF p.{ev['pdf_page_index'] + 1}" if ev["pdf_page_index"] is not None
                    else "p.?"
                )
                score = f" — relevance {ev['relevance_score']:.2f}" if ev.get("relevance_score") else ""
                html += (
                    f"<div style='margin:8px 0;padding:8px;background:#F5F9FC;"
                    f"border-left:3px solid #1565c0'>"
                    f"<b>[{i}] {ev['reference_code']}, {page_ref}</b>{score}<br>"
                    f"<i style='color:#666'>{ev['reference_title']}</i>"
                    f"<p style='margin:4px 0 0 0;color:#333'>"
                    f"{self._escape(ev['passage_text'][:600])}"
                    f"{'…' if len(ev['passage_text']) > 600 else ''}</p></div>"
                )
        else:
            html += (
                "<h4 style='color:#1D3557'>Supporting passages</h4>"
                "<p style='color:#777;font-style:italic'>"
                "No reference passages retrieved. Add eBooks to the Reference Library "
                "or run the interpretation with the FTS index available.</p>"
            )

        # Alternatives
        if vm["alternatives"]:
            html += "<h4 style='color:#1D3557'>Alternative environments</h4><ul>"
            for alt in vm["alternatives"]:
                html += (
                    f"<li><b>{alt['environment_name']}</b> "
                    f"({STRENGTH_LABELS.get(alt['evidence_strength'], alt['evidence_strength'])})"
                    f"<br><span style='color:#666;font-size:9pt'>{alt['reasoning']}</span></li>"
                )
            html += "</ul>"

        self.detail_text.setHtml(html)

        # Enable actions
        is_validated = vm["status"] in ("accepted", "modified", "rejected")
        self._set_action_buttons_enabled(True)
        self.btn_accept.setEnabled(vm["status"] in ("proposed", "rejected"))
        self.btn_modify.setEnabled(vm["status"] != "modified" or True)
        self.btn_reject.setEnabled(vm["status"] != "rejected")
        self.btn_rerun.setEnabled(True)

    @staticmethod
    def _format_diagnostic(json_str):
        if not json_str:
            return "<p style='color:#777;font-style:italic'>No diagnostic data stored.</p>"
        try:
            d = json.loads(json_str)
        except Exception:
            return f"<pre>{json_str}</pre>"

        lines = []
        if d.get("rock_family"):
            lines.append(f"<b>Rock family:</b> {d['rock_family']}")
        if d.get("final_name"):
            scheme = d.get("final_scheme") or "?"
            lines.append(f"<b>Final classification:</b> {d['final_name']} ({scheme})")
        if d.get("candidate_facies"):
            lines.append(f"<b>Facies terms:</b> {', '.join(d['candidate_facies'][:6])}")
        if d.get("support_style") and d["support_style"] != "unknown":
            lines.append(f"<b>Support style:</b> {d['support_style']}")

        tex = d.get("texture") or {}
        parts = [f"{k.replace('_pct','')}={v}" for k, v in tex.items() if v]
        if parts:
            lines.append(f"<b>Texture:</b> {', '.join(parts)}")

        comps = d.get("components") or {}
        if comps:
            parts = [
                f"{k}: {v:.1f}%" if v else k
                for k, v in list(comps.items())[:12]
            ]
            lines.append(f"<b>Components:</b> {', '.join(parts)}")

        if not lines:
            return "<p style='color:#777;font-style:italic'>No structured evidence.</p>"
        return "<p style='color:#333'>" + "<br>".join(lines) + "</p>"

    @staticmethod
    def _escape(text):
        return (
            text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
        )

    def _set_action_buttons_enabled(self, enabled: bool):
        self.btn_accept.setEnabled(enabled)
        self.btn_modify.setEnabled(enabled)
        self.btn_reject.setEnabled(enabled)
        self.btn_rerun.setEnabled(enabled)

    # ---------------------------------------------------------------------
    # Actions
    # ---------------------------------------------------------------------
    def _on_interpret(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            QMessageBox.information(self, "Select an analysis",
                "Choose an analysis in the table first.")
            return
        try:
            with get_session() as session:
                ref_svc = ReferenceService(session)
                svc = DepositionalEnvironmentService(session, ref_svc)
                svc.interpret(analysis_id, keep_existing=True)
            self.refresh_data()
            self._on_selection_changed()
        except Exception as exc:
            QMessageBox.critical(self, "Interpretation failed", str(exc))

    def _on_rerun(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            return

        with get_session() as session:
            svc = DepositionalEnvironmentService(session)
            interp = svc.get_interpretation(analysis_id)
            if interp and interp.status in ("accepted", "modified"):
                reply = QMessageBox.question(
                    self, "Overwrite validated interpretation?",
                    "This interpretation has been validated "
                    f"(status: {interp.status}). Re-running will discard the "
                    "current interpretation and evidence. Continue?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

        try:
            with get_session() as session:
                ref_svc = ReferenceService(session)
                svc = DepositionalEnvironmentService(session, ref_svc)
                svc.interpret(analysis_id, keep_existing=False)
            self.refresh_data()
            self._on_selection_changed()
        except Exception as exc:
            QMessageBox.critical(self, "Re-run failed", str(exc))

    def _on_accept(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            return
        try:
            with get_session() as session:
                svc = DepositionalEnvironmentService(session)
                ok = svc.accept_interpretation(analysis_id, validated_by="Geologist")
            if ok:
                QMessageBox.information(self, "Accepted",
                    "Interpretation marked as accepted.")
                self.refresh_data()
                self._on_selection_changed()
        except Exception as exc:
            QMessageBox.critical(self, "Accept failed", str(exc))

    def _on_modify(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            return

        with get_session() as session:
            environments = (
                session.query(DepositionalEnvironment)
                .filter_by(is_active=True)
                .order_by(DepositionalEnvironment.name)
                .all()
            )
            svc = DepositionalEnvironmentService(session)
            interp = svc.get_interpretation(analysis_id)
            current_code = (
                interp.primary_environment.code
                if interp and interp.primary_environment else None
            )
            env_list = [
                {"code": e.code, "name": e.name} for e in environments
            ]

        class _Env:
            def __init__(self, d): self.code, self.name = d["code"], d["name"]

        dlg = ModifyInterpretationDialog(
            [_Env(e) for e in env_list],
            current_code=current_code, parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_code, comments, by = dlg.get_data()
        try:
            with get_session() as session:
                svc = DepositionalEnvironmentService(session)
                svc.modify_interpretation(
                    analysis_id, new_code, comments, validated_by=by,
                )
            self.refresh_data()
            self._on_selection_changed()
        except Exception as exc:
            QMessageBox.critical(self, "Modify failed", str(exc))

    def _on_reject(self):
        analysis_id = self._selected_analysis_id()
        if analysis_id is None:
            return
        dlg = RejectInterpretationDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        reason, by = dlg.get_data()
        if not reason:
            QMessageBox.warning(self, "Reason required",
                "Please enter a rejection reason.")
            return
        try:
            with get_session() as session:
                svc = DepositionalEnvironmentService(session)
                svc.reject_interpretation(analysis_id, reason, validated_by=by)
            self.refresh_data()
            self._on_selection_changed()
        except Exception as exc:
            QMessageBox.critical(self, "Reject failed", str(exc))