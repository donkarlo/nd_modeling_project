from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QGraphicsView

class ZoomableGraphicsView(QGraphicsView):
    """Shared bounded, cursor-centred zoom for all modeling canvases."""
    MIN_SCALE = 0.05
    MAX_SCALE = 8.0
    ZOOM_STEP = 1.2

    def zoom(self, factor, position=None):
        current = self.transform().m11()
        if current <= 0 or factor <= 0:
            return
        target = max(self.MIN_SCALE, min(self.MAX_SCALE, current * factor))
        if abs(target-current) < 1e-10:
            return
        pos = position if position is not None else self.viewport().rect().center()
        before = self.mapToScene(pos)
        anchor = self.transformationAnchor()
        try:
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
            self.scale(target/current, target/current)
            after = self.mapToScene(pos)
            delta = after-before
            self.translate(delta.x(), delta.y())
        finally:
            self.setTransformationAnchor(anchor)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if not delta:
                delta = event.pixelDelta().y() * 3
            if delta:
                self.zoom(self.ZOOM_STEP ** (delta/120.0), event.position().toPoint())
            event.accept()
            return
        super().wheelEvent(event)
