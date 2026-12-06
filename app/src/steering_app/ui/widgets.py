"""Small reusable widgets: parameter field rows and the info bar."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import (QApplication, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QWidget)

from ..config.schema import Field, format_display
from . import theme
from .icons import pixmap


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


class InfoBar(QFrame):
    """Message strip: kind = 'error' | 'warn' | 'info' | 'ok'."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("InfoBar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 5, 8, 5)
        lay.setSpacing(8)
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.RichText)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.icon, 0, Qt.AlignTop)
        lay.addWidget(self.text, 1)
        self.action = QPushButton()
        self.action.setObjectName("LinkButton")
        self.action.hide()
        lay.addWidget(self.action)
        self._conn = None
        self.hide()

    def show_message(self, kind: str, html: str, action_text: str = "", action=None):
        names = {"error": "error", "warn": "warn", "info": "info", "ok": "ok"}
        self.setProperty("kind", kind)
        self.icon.setPixmap(pixmap(names[kind], 16))
        self.text.setText(html)
        if self._conn is not None:
            self.action.clicked.disconnect(self._conn)
            self._conn = None
        if action_text and action:
            self.action.setText(action_text)
            self._conn = action
            self.action.clicked.connect(action)
            self.action.show()
        else:
            self.action.hide()
        repolish(self)
        self.show()


class ParamField(QWidget):
    """One input row in a grid: label (+symbol), editor, unit, error text."""
    edited = Signal()

    def __init__(self, f: Field, grid: QGridLayout, row: int):
        super().__init__()
        self.f = f
        txt = f.label + (f' <span style="color:{theme.MUTED}">{f.symbol}</span>' if f.symbol else "")
        self.label = QLabel(txt)
        self.label.setTextFormat(Qt.RichText)
        if f.kind == "choice":
            self.editor = QComboBox()
            for val, text in f.choices:
                self.editor.addItem(text, val)
            self.editor.currentIndexChanged.connect(lambda *_: self.edited.emit())
            self.editor.setMinimumWidth(190)
        else:
            self.editor = QLineEdit()
            self.editor.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.editor.setFixedWidth(96)
            self.editor.textEdited.connect(self._on_edit)
        self.editor.setAccessibleName(f.label)
        if f.tip:
            self.label.setToolTip(f.tip)
            self.editor.setToolTip(f.tip)
        self.unit = QLabel(f.unit.label if f.kind != "choice" else "")
        self.unit.setObjectName("FieldUnit")
        self.unit.setMinimumWidth(40)
        self.msg = QLabel()
        self.msg.setObjectName("FieldError")
        self.msg.setWordWrap(True)
        self.msg.hide()
        grid.addWidget(self.label, row, 0)
        if f.kind == "choice":
            grid.addWidget(self.editor, row, 1, 1, 2)
        else:
            grid.addWidget(self.editor, row, 1)
            grid.addWidget(self.unit, row, 2)
        grid.addWidget(self.msg, row + 1, 0, 1, 3)

    def set_si(self, value):
        if self.f.kind == "choice":
            i = self.editor.findData(value)
            self.editor.blockSignals(True)
            self.editor.setCurrentIndex(max(i, 0))
            self.editor.blockSignals(False)
        else:
            self.editor.setText(format_display(self.f.unit.from_si(float(value))))
            self.editor.setCursorPosition(0)
        self.set_error(None)

    def text(self) -> str:
        return self.editor.currentData() if self.f.kind == "choice" else self.editor.text()

    def _on_edit(self, *_):
        self.set_error(None)
        self.edited.emit()

    def set_error(self, msg: str | None):
        if self.f.kind != "choice":
            self.editor.setProperty("error", bool(msg))
            repolish(self.editor)
        self.msg.setText(msg or "")
        self.msg.setVisible(bool(msg))

    def set_active(self, active: bool):
        self.editor.setEnabled(active)
        self.label.setEnabled(active)
        self.unit.setEnabled(active)
        if not active and self.f.inactive_note:
            self.editor.setToolTip(f"Not used: {self.f.inactive_note}")
        elif self.f.tip:
            self.editor.setToolTip(self.f.tip)


def scroll(inner: QWidget):
    from PySide6.QtWidgets import QScrollArea
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setWidget(inner)
    return sa


class RichTextDelegate(QStyledItemDelegate):
    """Paints an item's text as HTML so symbols can carry italics and subscripts."""

    def __init__(self, parent=None, colour: str = "#1A1A1A"):
        super().__init__(parent)
        self.colour = colour

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        html_text = opt.text
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        doc = QTextDocument()
        doc.setDefaultFont(opt.font)
        doc.setDocumentMargin(0)
        colour = "#FFFFFF" if opt.state & QStyle.State_Selected else self.colour
        doc.setHtml(f"<span style='color:{colour}'>{html_text}</span>")
        rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget)
        painter.save()
        painter.translate(rect.left() + 2, rect.top() + (rect.height() - doc.size().height()) / 2)
        doc.drawContents(painter)
        painter.restore()

    def sizeHint(self, option, index):
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setHtml(index.data() or "")
        s = super().sizeHint(option, index)
        return QSize(int(doc.idealWidth()) + 6, s.height())
