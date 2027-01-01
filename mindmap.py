import sys
import json
import math
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsView, QGraphicsScene,
    QGraphicsItem, QGraphicsPathItem, QGraphicsTextItem,
    QInputDialog, QFileDialog, QMenu, QDialog, QVBoxLayout,
    QLabel, QLineEdit, QTextEdit, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont, QAction

BG_COLOR = QColor("#18191c")
GRID_COLOR = QColor("#222428")
NODE_BG = QColor("#262b33")
NODE_BORDER = QColor("#4a6b9c")
NODE_SELECTED = QColor("#6ba4ff")
TEXT_COLOR = QColor("#e0e6ed")
DESC_TEXT_COLOR = QColor("#abb2bf")
DESC_INDICATOR = QColor("#98c379")
EDGE_COLOR = QColor("#7a828e")
EDGE_HIGHLIGHT = QColor("#e5c07b")


class NodeEditDialog(QDialog):
    def __init__(self, parent=None, title="", description=""):
        super().__init__(parent)
        self.setWindowTitle("Idea Card")
        self.resize(450, 340)
        self.setStyleSheet(
            "QDialog { background: #1e2127; color: #e0e6ed; }"
            "QLabel { color: #abb2bf; font-weight: bold; margin-top: 6px; }"
            "QLineEdit, QTextEdit { background: #282c34; color: #e0e6ed; border: 1px solid #4a6b9c; border-radius: 5px; padding: 6px; }"
            "QPushButton { background: #3a5378; color: white; border: none; border-radius: 5px; padding: 6px 14px; }"
        )
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Title (on map):"))
        self.title_input = QLineEdit(title)
        layout.addWidget(self.title_input)
        layout.addWidget(QLabel("Detailed description (visible inside the card):"))
        self.desc_input = QTextEdit()
        self.desc_input.setPlainText(description)
        layout.addWidget(self.desc_input)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_data(self):
        return self.title_input.text().strip(), self.desc_input.toPlainText().strip()


class EdgeItem(QGraphicsPathItem):
    def __init__(self, source, dest, label_text=""):
        super().__init__()
        self.source, self.dest, self.label_text = source, dest, label_text
        self.setZValue(-1)
        self.label = QGraphicsTextItem(label_text, self)
        self.label.setDefaultTextColor(EDGE_HIGHLIGHT)
        self.label.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.source.add_edge(self)
        self.dest.add_edge(self)
        self.update_position()

    def update_position(self):
        if not self.source or not self.dest:
            return
        r1 = self.source.mapRectToScene(self.source.box_rect())
        r2 = self.dest.mapRectToScene(self.dest.box_rect())
        p1, p2 = r1.center(), r2.center()
        s_pt = self._intersect(r1, p2, p1)
        e_pt = self._intersect(r2, p1, p2)
        path = QPainterPath(s_pt)
        dx, dy = e_pt.x() - s_pt.x(), e_pt.y() - s_pt.y()
        c1 = QPointF(s_pt.x() + dx * 0.25, s_pt.y() + dy * 0.5)
        c2 = QPointF(e_pt.x() - dx * 0.25, e_pt.y() - dy * 0.5)
        path.cubicTo(c1, c2, e_pt)
        ang = math.atan2(e_pt.y() - c2.y(), e_pt.x() - c2.x())
        for side in (-1, 1):
            path.moveTo(e_pt)
            path.lineTo(QPointF(
                e_pt.x() - 10 * math.cos(ang + side * math.pi / 6),
                e_pt.y() - 10 * math.sin(ang + side * math.pi / 6)
            ))
        self.setPath(path)
        self.setPen(QPen(EDGE_HIGHLIGHT if self.label_text else EDGE_COLOR, 2))
        if self.label_text:
            mid, rect = path.pointAtPercent(0.5), self.label.boundingRect()
            self.label.setPos(mid.x() - rect.width() / 2, mid.y() - rect.height() / 2)

    def _intersect(self, rect, p_out, p_in):
        dx, dy = p_out.x() - p_in.x(), p_out.y() - p_in.y()
        if dx == 0 and dy == 0:
            return p_in
        sx = abs((rect.width() / 2) / dx) if dx else float('inf')
        sy = abs((rect.height() / 2) / dy) if dy else float('inf')
        s = min(sx, sy)
        return QPointF(p_in.x() + dx * s, p_in.y() + dy * s)


class NodeItem(QGraphicsItem):
    def __init__(self, text="New idea", x=0.0, y=0.0, description=""):
        super().__init__()
        self.text, self.description, self.edges = text, description, []
        self.pad, self.max_w, self.gap = 12, 270, 6
        self.setPos(float(x), float(y))
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        # Отключаем кэш текстуры, чтобы не появлялись артефакты и обрезания при движении
        self.setCacheMode(QGraphicsItem.CacheMode.NoCache)

        self.title_item = QGraphicsTextItem(self)
        self.title_item.setDefaultTextColor(TEXT_COLOR)
        self.title_item.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))

        self.desc_item = QGraphicsTextItem(self)
        self.desc_item.setDefaultTextColor(DESC_TEXT_COLOR)
        self.desc_item.setFont(QFont("Segoe UI", 9))

        self.set_content(text, description)

    def set_content(self, text, description):
        self.prepareGeometryChange()
        self.text, self.description = text, description

        self.title_item.setPlainText(text)
        self.title_item.setTextWidth(-1)
        if self.title_item.boundingRect().width() > self.max_w:
            self.title_item.setTextWidth(self.max_w)
        self.title_item.setPos(self.pad, self.pad)

        if description:
            self.desc_item.setVisible(True)
            self.desc_item.setPlainText(description)
            self.desc_item.setTextWidth(-1)
            target_w = max(self.title_item.boundingRect().width(), min(self.max_w, self.desc_item.boundingRect().width()))
            if self.desc_item.boundingRect().width() > target_w:
                self.desc_item.setTextWidth(target_w)
            y_offset = self.pad + self.title_item.boundingRect().height() + self.gap
            self.desc_item.setPos(self.pad, y_offset)
        else:
            self.desc_item.setVisible(False)
            self.desc_item.setPlainText("")

        self.update()
        for e in self.edges:
            e.update_position()

    def box_rect(self):
        t_r = self.title_item.boundingRect()
        w = t_r.width()
        h = t_r.height()
        if self.description:
            d_r = self.desc_item.boundingRect()
            w = max(w, d_r.width())
            h += self.gap + d_r.height()
        return QRectF(0.0, 0.0, max(120.0, w + self.pad * 2), max(40.0, h + self.pad * 2))

    def boundingRect(self):
        # Добавляем запас 3px под толщину обводки, чтобы грани никогда не обрезались
        return self.box_rect().adjusted(-3.0, -3.0, 3.0, 3.0)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.box_rect()
        col = NODE_SELECTED if self.isSelected() else (DESC_INDICATOR if self.description else NODE_BORDER)
        painter.setPen(QPen(col, 2.0 if self.isSelected() else 1.5))
        painter.setBrush(QBrush(NODE_BG))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        # Тонкая разделительная линия между заголовком и описанием
        if self.description:
            line_y = self.pad + self.title_item.boundingRect().height() + (self.gap / 2.0)
            painter.setPen(QPen(QColor("#383e4a"), 1.0))
            painter.drawLine(QPointF(self.pad, line_y), QPointF(rect.width() - self.pad, line_y))

    def add_edge(self, edge):
        if edge not in self.edges:
            self.edges.append(edge)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for e in self.edges:
                e.update_position()
        return super().itemChange(change, value)


class IdeaCanvas(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        # FullViewportUpdate полностью убирает артефакты/шлейфы при перетаскивании блоков и зуме
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self._panning, self._pan_start, self.connect_source = False, QPointF(), None

    def drawBackground(self, painter, rect):
        painter.fillRect(rect, BG_COLOR)
        g = 40
        l, t = int(rect.left()) - (int(rect.left()) % g), int(rect.top()) - (int(rect.top()) % g)
        painter.setPen(QPen(GRID_COLOR, 1))
        for x in range(l, int(rect.right()), g):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(t, int(rect.bottom()), g):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

    def wheelEvent(self, event):
        f = 1.15 if event.angleDelta().y() > 0 else 1.0 / 1.15
        self.scale(f, f)

    def _node_at(self, pt):
        item = self.itemAt(pt)
        while item and not isinstance(item, NodeItem):
            item = item.parentItem()
        return item

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning, self._pan_start = True, event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if self.connect_source and event.button() == Qt.MouseButton.LeftButton:
            target = self._node_at(event.position().toPoint())
            if target and target != self.connect_source:
                lbl, ok = QInputDialog.getText(self, "Connection", "Arrow label:")
                if ok:
                    self.scene().addItem(EdgeItem(self.connect_source, target, lbl.strip()))
            self.connect_source = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning:
            d = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - d.y()))
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        node = self._node_at(event.position().toPoint())
        if node:
            self.edit_node(node)
        else:
            self.create_node_at(self.mapToScene(event.position().toPoint()))

    def contextMenuEvent(self, event):
        node, menu = self._node_at(event.pos()), QMenu(self)
        if node:
            menu.addAction("📝 Edit", lambda: self.edit_node(node))
            menu.addAction("🔗 Connect to...", lambda: self.start_connecting(node))
            menu.addAction("🗑️ Delete", lambda: self.delete_node(node))
        else:
            pos = self.mapToScene(event.pos())
            menu.addAction("➕ Create card", lambda: self.create_node_at(pos))
        menu.exec(event.globalPos())

    def start_connecting(self, node):
        self.connect_source = node
        self.setCursor(Qt.CursorShape.CrossCursor)

    def edit_node(self, node):
        dlg = NodeEditDialog(self, node.text, node.description)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            t, d = dlg.get_data()
            if t:
                node.set_content(t, d)

    def create_node_at(self, pos):
        dlg = NodeEditDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            t, d = dlg.get_data()
            if t:
                self.scene().addItem(NodeItem(t, pos.x(), pos.y(), d))

    def delete_node(self, node):
        for e in list(node.edges):
            for end in (e.source, e.dest):
                if e in end.edges:
                    end.edges.remove(e)
            self.scene().removeItem(e)
        self.scene().removeItem(node)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete:
            for item in list(self.scene().selectedItems()):
                if isinstance(item, NodeItem):
                    self.delete_node(item)
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Idea Map (MindMap)")
        self.resize(1280, 800)
        self.scene = QGraphicsScene(-10000.0, -10000.0, 20000.0, 20000.0)
        self.setCentralWidget(IdeaCanvas(self.scene))

        menu = self.menuBar().addMenu("File")
        save_act = QAction("Save (.json)", self)
        save_act.setShortcut("Ctrl+S")
        save_act.triggered.connect(self.save_graph)
        menu.addAction(save_act)

        load_act = QAction("Load (.json)", self)
        load_act.setShortcut("Ctrl+O")
        load_act.triggered.connect(self.load_graph)
        menu.addAction(load_act)

        n1 = NodeItem(
            "Hello",
            -110,
            -180,
            "Minimalist dark-mode node-based MindMap\n& idea canvas built with Python and PyQt6"
        )
        self.scene.addItem(n1)

    def save_graph(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save", "", "JSON (*.json)")
        if not path:
            return
        nodes, n_map = [], {}
        for i, it in enumerate(self.scene.items()):
            if isinstance(it, NodeItem):
                n_map[it] = i
                nodes.append({"id": i, "text": it.text, "desc": it.description, "x": it.pos().x(), "y": it.pos().y()})
        edges = [{"src": n_map[it.source], "dst": n_map[it.dest], "lbl": it.label_text} for it in self.scene.items() if isinstance(it, EdgeItem)]
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"nodes": nodes, "edges": edges}, f, ensure_ascii=False, indent=2)

    def load_graph(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load", "", "JSON (*.json)")
        if not path:
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.scene.clear()
        n_map = {}
        for n in data.get("nodes", []):
            node = NodeItem(n["text"], n["x"], n["y"], n.get("desc", n.get("description", "")))
            self.scene.addItem(node)
            n_map[n["id"]] = node
        for e in data.get("edges", []):
            s, d = n_map.get(e.get("src", e.get("source"))), n_map.get(e.get("dst", e.get("dest")))
            if s and d:
                self.scene.addItem(EdgeItem(s, d, e.get("lbl", e.get("label", ""))))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())