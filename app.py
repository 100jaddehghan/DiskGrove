from dataclasses import dataclass
import os
from pathlib import Path
from stat import S_ISDIR, S_ISREG, FILE_ATTRIBUTE_REPARSE_POINT
import sys

from PyQt6.QtCore import QRectF, QPointF, QObject, QRunnable, QThreadPool, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QFont, QLinearGradient, QIcon
from PyQt6.QtWidgets import QApplication, QFileDialog, QLabel, QPushButton, QWidget, QHBoxLayout, QVBoxLayout, QFrame, QProgressBar


@dataclass
class Item:
    path: Path
    size: int
    folder: bool


def scan(root):
    totals, skipped = [], 0
    with os.scandir(root) as entries:
        for first in entries:
            total, folder = 0, False
            pending = [first]
            while pending:
                entry = pending.pop()
                try:
                    info = entry.stat(follow_symlinks=False)
                    if entry.is_symlink() or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT:
                        continue
                    if S_ISDIR(info.st_mode):
                        folder = True
                        with os.scandir(entry.path) as children:
                            pending.extend(children)
                    elif S_ISREG(info.st_mode):
                        total += info.st_size
                except OSError:
                    skipped += 1
            if total:
                totals.append(Item(Path(first.path), total, folder))
    return sorted(totals, key=lambda item: item.size, reverse=True), skipped


def tiles(items, rect):
    if len(items) == 1:
        yield items[0], rect
    elif items:
        half = sum(item.size for item in items) / 2
        split, subtotal = 0, 0
        while split < len(items)-1 and subtotal < half:
            subtotal += items[split].size
            split += 1
        fraction = subtotal / (half * 2)
        x, y, w, h = rect.getRect()
        if w >= h:
            a, b = QRectF(x,y,w*fraction,h), QRectF(x+w*fraction,y,w*(1-fraction),h)
        else:
            a, b = QRectF(x,y,w,h*fraction), QRectF(x,y+h*fraction,w,h*(1-fraction))
        yield from tiles(items[:split], a)
        yield from tiles(items[split:], b)


def size_text(size):
    for suffix in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or suffix == "TiB":
            return f"{size:,.1f} {suffix}" if suffix != "B" else f"{size:,.0f} B"
        size /= 1024


class Signal(QObject):
    finished = pyqtSignal(object, object)


class ScanJob(QRunnable):
    def __init__(self, folder):
        super().__init__()
        self.folder = folder
        self.signal = Signal()

    def run(self):
        try:
            result = scan(self.folder)
        except OSError as error:
            self.signal.finished.emit(self.folder, str(error))
        else:
            self.signal.finished.emit(self.folder, result)


class Map(QWidget):
    opened = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.items, self.regions = [], []
        self.hovered = None
        self.setMouseTracking(True)
        self.setMinimumHeight(330)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#111a2b"))
        self.regions = list(tiles(self.items[:80], QRectF(self.rect()).adjusted(9,9,-9,-9)))
        if not self.regions:
            painter.setPen(QColor("#a9bbc7"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Choose a folder to explore")
        for index, (item, region) in enumerate(self.regions):
            rect = region.adjusted(3,3,-3,-3)
            if rect.width() < 1 or rect.height() < 1:
                continue
            colors = ("#12665e","#22637e","#415599") if item.folder else ("#754d88","#655499","#874f69")
            color = QColor(colors[index % len(colors)])
            gradient = QLinearGradient(rect.topLeft(),rect.bottomRight())
            gradient.setColorAt(0,color.lighter(128 if item is self.hovered else 114))
            gradient.setColorAt(1,color.darker(133))
            painter.setBrush(gradient)
            painter.setPen(QColor("#adebdb") if item is self.hovered else color.lighter(120))
            painter.drawRoundedRect(rect, 11, 11)
            if rect.width() > 78 and rect.height() > 44:
                painter.save()
                painter.setClipRect(rect)
                font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
                painter.setFont(font)
                painter.setPen(QColor("#ffffff"))
                label = painter.fontMetrics().elidedText(item.path.name, Qt.TextElideMode.ElideRight, int(rect.width()-24))
                painter.drawText(rect.adjusted(12,9,-12,-7), Qt.AlignmentFlag.AlignTop, label)
                painter.setFont(QFont("Segoe UI", 9))
                painter.setPen(QColor("#d1ebe9"))
                painter.drawText(rect.adjusted(12,26,-12,-7), Qt.AlignmentFlag.AlignTop, size_text(item.size))
                painter.restore()

    def mouseMoveEvent(self, event):
        item = next((item for item, area in self.regions if area.contains(event.position())), None)
        if item is not self.hovered:
            self.hovered = item
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if item and item.folder else Qt.CursorShape.ArrowCursor)
        self.setToolTip(f"{item.path}\n{size_text(item.size)}" if item else "")

    def leaveEvent(self, event):
        self.hovered = None
        self.update()
        super().leaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        for item, area in self.regions:
            if item.folder and area.contains(event.position()):
                self.opened.emit(item.path)
                return


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.folder = None
        self.job = None
        self.setWindowTitle("DiskGrove")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("diskgrove.png"))))
        self.resize(1080, 700)
        self.setMinimumSize(760, 520)
        self.setStyleSheet("""
            QWidget {background:#0c1322;color:#e9effa;font:14px 'Segoe UI'}
            QFrame#panel {background:#141f32;border:1px solid #2b3951;border-radius:15px}
            QLabel {background:transparent}
            QLabel#brand {font-size:31px;font-weight:700;color:#f4f7ff}
            QLabel#major {font-size:18px;font-weight:650}
            QLabel#minor {color:#a9b9d1}
            QLabel#metric {font-size:23px;font-weight:700;color:#a0eed9}
            QPushButton {padding:9px 15px;background:#1b2b43;border:1px solid #43536b;border-radius:8px}
            QPushButton:hover {background:#2a405a}
            QPushButton:focus {border-color:#a0eed9}
            QPushButton:disabled {color:#78889d}
            QPushButton#primary {background:#a0eed9;color:#123b34;font-weight:700;border-color:#a0eed9}
            QPushButton#primary:hover {background:#c0fae9}
            QProgressBar {background:#28374e;border:0;border-radius:3px;max-height:6px}
            QProgressBar::chunk {background:#76cdbb;border-radius:3px}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24,22,24,22)
        layout.setSpacing(15)
        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        intro.addWidget(self.label("DiskGrove","brand"))
        intro.addWidget(self.label("See where your disk space goes.","minor"))
        mark = QLabel()
        mark.setPixmap(QIcon(str(Path(__file__).with_name("diskgrove.png"))).pixmap(46,46))
        mark.setAccessibleName("DiskGrove")
        header.addWidget(mark)
        header.addLayout(intro)
        header.addStretch()
        self.up = QPushButton("Up one folder")
        self.up.setEnabled(False)
        self.up.clicked.connect(lambda: self.load(self.folder.parent))
        header.addWidget(self.up)
        self.open_button = QPushButton("Choose folder")
        self.open_button.setObjectName("primary")
        self.open_button.clicked.connect(self.choose)
        header.addWidget(self.open_button)
        layout.addLayout(header)
        path_card = QFrame()
        path_card.setObjectName("panel")
        path_line = QHBoxLayout(path_card)
        path_line.setContentsMargins(14,9,14,9)
        self.status = self.label("Select a folder to scan","minor")
        self.status.setWordWrap(True)
        path_line.addWidget(self.status,1)
        self.size = self.label("—","metric")
        path_line.addWidget(self.size)
        layout.addWidget(path_card)
        body = QHBoxLayout()
        body.setSpacing(15)
        map_card = QFrame()
        map_card.setObjectName("panel")
        map_layout = QVBoxLayout(map_card)
        map_layout.setContentsMargins(12,11,12,12)
        map_title = QHBoxLayout()
        map_title.addWidget(self.label("Disk usage map","major"))
        map_title.addStretch()
        map_title.addWidget(self.label("Double-click a folder to explore","minor"))
        map_layout.addLayout(map_title)
        self.map = Map()
        self.map.opened.connect(self.load)
        map_layout.addWidget(self.map,1)
        body.addWidget(map_card, 1)
        side = QFrame()
        side.setObjectName("panel")
        side.setFixedWidth(250)
        details = QVBoxLayout(side)
        details.setContentsMargins(15,14,15,14)
        details.setSpacing(9)
        details.addWidget(self.label("Largest entries","major"))
        self.count = self.label("Waiting for a scan","minor")
        details.addWidget(self.count)
        self.ranks = []
        for _ in range(5):
            name, size = self.label(""), self.label("","minor")
            meter = QProgressBar()
            meter.setTextVisible(False)
            row = QHBoxLayout()
            row.addWidget(name,1)
            row.addWidget(size)
            details.addLayout(row)
            details.addWidget(meter)
            self.ranks.append((name,size,meter))
            meter.hide()
        details.addStretch()
        details.addWidget(self.label("Tile area represents file size.","minor"))
        body.addWidget(side)
        layout.addLayout(body,1)

    @staticmethod
    def label(text, name=""):
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setObjectName(name)
        return label

    def choose(self):
        folder = QFileDialog.getExistingDirectory(self,"Choose a folder",str(self.folder or Path.cwd()))
        if folder:
            self.load(Path(folder))

    def load(self, folder):
        if self.job is not None:
            return
        self.open_button.setEnabled(False)
        self.up.setEnabled(False)
        self.status.setText(f"Scanning {folder}…")
        self.job = ScanJob(folder)
        self.job.signal.finished.connect(self.ready)
        QThreadPool.globalInstance().start(self.job)

    def ready(self, folder, result):
        self.job = None
        self.open_button.setEnabled(True)
        if isinstance(result, str):
            message = f"Could not scan {folder}: {result}"
            if self.folder is not None:
                message += f"\nShowing previous results for {self.folder}"
            self.status.setText(message)
            self.up.setEnabled(self.folder is not None and self.folder != self.folder.parent)
            return
        self.folder = folder
        items, skipped = result
        self.map.items = items
        self.map.hovered = None
        self.map.update()
        self.up.setEnabled(folder != folder.parent)
        total = sum(item.size for item in items)
        self.status.setText(str(folder))
        self.size.setText(size_text(total))
        summary = f"{len(items)} entries with data"
        if len(items) > 80:
            summary += "\nLargest 80 shown on map"
        if skipped:
            summary += f"\n{skipped} inaccessible"
        self.count.setText(summary)
        for index, (name,size,meter) in enumerate(self.ranks):
            if index >= len(items):
                name.clear()
                size.clear()
                meter.hide()
                continue
            item = items[index]
            full = item.path.name
            name.setText(name.fontMetrics().elidedText(full,Qt.TextElideMode.ElideRight,126))
            name.setToolTip(full)
            size.setText(size_text(item.size))
            meter.setValue(round(item.size*100/total))
            meter.show()


if __name__ == "__main__":
    initial_folder = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    app = QApplication(sys.argv[:1])
    window = Window()
    window.show()
    if initial_folder is not None:
        window.load(initial_folder)
    sys.exit(app.exec())
