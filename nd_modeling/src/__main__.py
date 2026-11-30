import sys
from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from .core.ModelingWindow import ModelingWindow

def main():
    app=QApplication(sys.argv)
    icon=QIcon(str(Path(__file__).resolve().parents[1] / "assets" / "app_icon.svg"))
    app.setWindowIcon(icon)
    window=ModelingWindow()
    window.setWindowIcon(icon)
    window.show()
    if len(sys.argv)>1: window.open_path(sys.argv[1])
    else: window.new('RelationalSchema')
    return app.exec()

if __name__=='__main__':
    sys.exit(main())
