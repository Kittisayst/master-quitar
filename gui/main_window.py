from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.analyzer import analyse_audio, format_time, transpose_chords
from core.chord_sheet import build_chord_sheet, build_chord_sheet_pdf, build_chord_sheet_text
from core.downloader import SUBTITLE_LANGS, download_audio, download_subtitles
from core.ffmpeg_setup import get_ffmpeg_exe
from core.history import load_history, save_to_history
from core.subtitles import parse_vtt


class _DetectionThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(object)  # {"chords": [...], "subtitles": [...], "key": str}
    error = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, url: str, langs: list[str]):
        super().__init__()
        self.url = url
        self.langs = langs

    def run(self):
        try:
            self.progress.emit("Checking FFmpeg…")
            get_ffmpeg_exe()
            if self.isInterruptionRequested():
                self.cancelled.emit()
                return

            self.progress.emit("Downloading audio from YouTube…")
            audio_path = download_audio(self.url, thread=self)
            if self.isInterruptionRequested():
                self.cancelled.emit()
                return

            self.progress.emit("Downloading subtitles…")
            subtitles = []
            try:
                sub_path = download_subtitles(self.url, self.langs)
                if sub_path:
                    subtitles = parse_vtt(sub_path)
            except Exception:
                pass
            if self.isInterruptionRequested():
                self.cancelled.emit()
                return

            self.progress.emit("Analysing audio…")
            chords, key = analyse_audio(audio_path)

            self.finished.emit({"chords": chords, "subtitles": subtitles, "key": key})
        except Exception as exc:
            if self.isInterruptionRequested():
                self.cancelled.emit()
            else:
                self.error.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Master Guitar — Chord Detector")
        self.setMinimumWidth(600)
        self.setMinimumHeight(520)
        self._thread: _DetectionThread | None = None
        self._chords: list = []
        self._subtitles: list = []
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # Title row + key label
        title_row = QHBoxLayout()
        title = QLabel("Chord Detector")
        title.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        title_row.addWidget(title)
        title_row.addStretch()
        self.key_label = QLabel("")
        self.key_label.setFont(QFont("Arial", 12))
        self.key_label.setStyleSheet("color: #1a5fb4; font-weight: bold;")
        title_row.addWidget(self.key_label)
        layout.addLayout(title_row)

        # URL row
        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("YouTube URL:"))
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url_input.returnPressed.connect(self._start_detection)
        url_row.addWidget(self.url_input, stretch=1)
        history_btn = QPushButton("History ▾")
        history_menu = QMenu(history_btn)
        history_menu.aboutToShow.connect(self._populate_history_menu)
        history_btn.setMenu(history_menu)
        url_row.addWidget(history_btn)
        layout.addLayout(url_row)

        # Options + action row
        opt_row = QHBoxLayout()
        opt_row.addWidget(QLabel("Subtitle lang:"))
        self.lang_combo = QComboBox()
        for label in SUBTITLE_LANGS:
            self.lang_combo.addItem(label)
        opt_row.addWidget(self.lang_combo)
        opt_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_detection)
        opt_row.addWidget(self.cancel_btn)
        self.detect_btn = QPushButton("Detect Chords")
        self.detect_btn.clicked.connect(self._start_detection)
        opt_row.addWidget(self.detect_btn)
        layout.addLayout(opt_row)

        # Progress + status
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        # Tabs
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Tab 1 — Chords
        chords_widget = QWidget()
        chords_layout = QVBoxLayout(chords_widget)
        chords_layout.setContentsMargins(0, 8, 0, 0)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Time", "Chord"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        chords_layout.addWidget(self.table)
        self.tabs.addTab(chords_widget, "Chords")

        # Tab 2 — Lyrics
        lyrics_widget = QWidget()
        lyrics_layout = QVBoxLayout(lyrics_widget)
        lyrics_layout.setContentsMargins(0, 8, 0, 0)
        self.lyrics_view = QTextEdit()
        self.lyrics_view.setReadOnly(True)
        self.lyrics_view.setFont(QFont("Consolas", 10))
        self.lyrics_view.setPlaceholderText("Subtitles / lyrics will appear here.")
        lyrics_layout.addWidget(self.lyrics_view)
        self.tabs.addTab(lyrics_widget, "Lyrics")

        # Tab 3 — Chord Sheet
        sheet_widget = QWidget()
        sheet_layout = QVBoxLayout(sheet_widget)
        sheet_layout.setContentsMargins(0, 8, 0, 0)

        # Chord sheet toolbar
        sheet_toolbar = QHBoxLayout()

        sheet_toolbar.addWidget(QLabel("Transpose:"))
        self.transpose_spin = QSpinBox()
        self.transpose_spin.setRange(-6, 6)
        self.transpose_spin.setValue(0)
        self.transpose_spin.setSuffix(" semitones")
        self.transpose_spin.setFixedWidth(130)
        self.transpose_spin.valueChanged.connect(self._on_transpose_changed)
        sheet_toolbar.addWidget(self.transpose_spin)

        sheet_toolbar.addSpacing(16)
        sheet_toolbar.addWidget(QLabel("Font:"))
        self.font_spin = QSpinBox()
        self.font_spin.setRange(10, 28)
        self.font_spin.setValue(14)
        self.font_spin.setSuffix(" px")
        self.font_spin.setFixedWidth(70)
        self.font_spin.valueChanged.connect(self._refresh_chord_sheet)
        sheet_toolbar.addWidget(self.font_spin)

        sheet_toolbar.addStretch()

        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(self._copy_to_clipboard)
        sheet_toolbar.addWidget(copy_btn)

        export_btn = QPushButton("Export ▾")
        export_menu = QMenu(export_btn)
        export_menu.addAction("Export as PDF", self._export_pdf)
        export_menu.addAction("Export as TXT", self._export_txt)
        export_btn.setMenu(export_menu)
        sheet_toolbar.addWidget(export_btn)

        sheet_layout.addLayout(sheet_toolbar)

        self.sheet_view = QTextBrowser()
        self.sheet_view.setOpenExternalLinks(False)
        sheet_layout.addWidget(self.sheet_view)
        self.tabs.addTab(sheet_widget, "Chord Sheet")

    def _start_detection(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Missing URL", "Please enter a YouTube URL.")
            return

        self.detect_btn.setEnabled(False)
        self.cancel_btn.setVisible(True)
        self.table.setRowCount(0)
        self.lyrics_view.clear()
        self.sheet_view.clear()
        self.key_label.setText("")
        self.transpose_spin.setValue(0)
        self._chords = []
        self._subtitles = []
        self.progress_bar.setVisible(True)
        self.status_label.setText("Starting…")

        langs = SUBTITLE_LANGS[self.lang_combo.currentText()]
        self._thread = _DetectionThread(url, langs)
        self._thread.progress.connect(self.status_label.setText)
        self._thread.finished.connect(self._on_finished)
        self._thread.error.connect(self._on_error)
        self._thread.cancelled.connect(self._on_cancelled)
        self._thread.start()

    def _cancel_detection(self):
        if self._thread and self._thread.isRunning():
            self.cancel_btn.setEnabled(False)
            self.status_label.setText("Cancelling…")
            self._thread.requestInterruption()

    def _on_finished(self, payload: dict):
        self.progress_bar.setVisible(False)
        self.detect_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)

        self._chords = payload["chords"]
        self._subtitles = payload["subtitles"]
        key = payload["key"]

        self.key_label.setText(f"Key: {key}")

        # Chords table
        self.table.setRowCount(len(self._chords))
        for row, (ts, chord) in enumerate(self._chords):
            self.table.setItem(row, 0, QTableWidgetItem(format_time(ts)))
            self.table.setItem(row, 1, QTableWidgetItem(chord))

        # Lyrics
        if self._subtitles:
            lines = [
                f"[{format_time(s)} – {format_time(e)}]  {t}"
                for s, e, t in self._subtitles
            ]
            self.lyrics_view.setPlainText("\n".join(lines))
            self.tabs.setTabText(1, f"Lyrics ({len(self._subtitles)})")
        else:
            self.lyrics_view.setPlainText("No subtitles available for this video.")
            self.tabs.setTabText(1, "Lyrics")

        self._refresh_chord_sheet()
        if self._subtitles:
            self.tabs.setCurrentIndex(2)

        save_to_history(self.url_input.text().strip())

        status = f"Done — Key: {key} | {len(self._chords)} chord changes"
        if self._subtitles:
            status += f" | {len(self._subtitles)} subtitle lines"
        self.status_label.setText(status)

    def _on_error(self, message: str):
        self.progress_bar.setVisible(False)
        self.detect_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)
        self.status_label.setText("Error.")
        QMessageBox.critical(self, "Error", message)

    def _on_cancelled(self):
        self.progress_bar.setVisible(False)
        self.detect_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)
        self.status_label.setText("Cancelled.")

    def _on_transpose_changed(self, semitones: int):
        self._refresh_chord_sheet()
        # Update chords table to reflect transpose
        display_chords = transpose_chords(self._chords, semitones)
        self.table.setRowCount(len(display_chords))
        for row, (ts, chord) in enumerate(display_chords):
            self.table.setItem(row, 0, QTableWidgetItem(format_time(ts)))
            self.table.setItem(row, 1, QTableWidgetItem(chord))

    def _get_display_chords(self) -> list:
        return transpose_chords(self._chords, self.transpose_spin.value())

    def _refresh_chord_sheet(self):
        self.sheet_view.setHtml(
            build_chord_sheet(
                self._get_display_chords(),
                self._subtitles,
                font_size=self.font_spin.value(),
            )
        )

    def _copy_to_clipboard(self):
        if not self._subtitles and not self._chords:
            return
        text = build_chord_sheet_text(self._get_display_chords(), self._subtitles)
        QApplication.clipboard().setText(text)
        self.status_label.setText("Copied to clipboard!")

    def _populate_history_menu(self):
        menu: QMenu = self.sender()  # QMenu emits aboutToShow
        menu.clear()
        history = load_history()
        if not history:
            no_action = menu.addAction("(ຍັງບໍ່ມີປະຫວັດ)")
            no_action.setEnabled(False)
        else:
            for url in history:
                display = url if len(url) <= 70 else url[:67] + "…"
                action = menu.addAction(display)
                action.triggered.connect(lambda checked=False, u=url: self.url_input.setText(u))

    def _export_pdf(self):
        if not self._subtitles and not self._chords:
            QMessageBox.information(self, "Export", "No data to export.")
            return
        try:
            from PyQt6.QtCore import QMarginsF
            from PyQt6.QtGui import QPageLayout, QPageSize, QTextDocument
            from PyQt6.QtPrintSupport import QPrinter
        except ImportError:
            QMessageBox.critical(self, "Error", "PDF export requires PyQt6.QtPrintSupport.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export as PDF", "chord_sheet.pdf", "PDF Files (*.pdf)"
        )
        if not path:
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageLayout(
            QPageLayout(
                QPageSize(QPageSize.PageSizeId.A4),
                QPageLayout.Orientation.Portrait,
                QMarginsF(20, 20, 20, 20),  # 20 mm margins
            )
        )

        doc = QTextDocument()
        doc.setHtml(build_chord_sheet_pdf(self._get_display_chords(), self._subtitles))
        doc.print(printer)

    def _export_txt(self):
        if not self._subtitles and not self._chords:
            QMessageBox.information(self, "Export", "No data to export.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export as TXT", "chord_sheet.txt", "Text Files (*.txt)"
        )
        if path:
            content = build_chord_sheet_text(self._get_display_chords(), self._subtitles)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

