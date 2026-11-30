from PySide6.QtWidgets import QGraphicsTextItem
from PySide6.QtCore import QTimer

class EditableLabel(QGraphicsTextItem):
    def __init__(self, text, callback=None):
        super().__init__(text)
        self.callback = callback
        if callback:
            self.setToolTip('Double-click to rename')

    def mouseDoubleClickEvent(self,event):
        if self.callback:
            callback=self.callback
            event.accept()
            QTimer.singleShot(0,callback)
        else:
            super().mouseDoubleClickEvent(event)
