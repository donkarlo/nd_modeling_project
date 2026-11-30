from pathlib import Path
from PySide6.QtWidgets import QMainWindow,QTabWidget,QMessageBox,QFileDialog
from .ModelRegistry import ModelRegistry
from .GraphModel import GraphModel
from .GraphEditor import GraphEditor
from ..structural_modeling.relational_support.SchemaEditor import SchemaEditor

class ModelingWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1450,900)
        self.setWindowTitle('ND Modeling')
        self.tabs=QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.setCentralWidget(self.tabs)
        file=self.menuBar().addMenu('File')
        file.addAction('Open model / database',self.open)
        file.addAction('New relational schema',lambda:self.new('RelationalSchema'))
        for folder,names in ModelRegistry.GROUPS.items():
            menu=self.menuBar().addMenu(folder.replace('_',' ').title())
            for name in (['RelationalSchema']+names if folder=='structural_modeling' else names):
                menu.addAction(name,lambda checked=False,n=name:self.new(n))

    def new(self,name,model=None):
        editor=SchemaEditor(model) if name=='RelationalSchema' else GraphEditor(model or ModelRegistry.create(name))
        self.tabs.addTab(editor,name)
        self.tabs.setCurrentWidget(editor)
        return editor

    def open(self):
        path=QFileDialog.getOpenFileName(self,'Open model / database','','Models (*.json *.tex *.tikz *.db *.sqlite *.sqlite3);;All files (*)')[0]
        if path: self.open_path(path)

    def open_path(self,path):
        try:
            path=Path(path)
            if path.suffix.lower() in ('.tex','.tikz','.json'):
                if path.suffix.lower()=='.json' or GraphModel.MARKER in path.read_text(encoding='utf-8'):
                    data=GraphModel.read(path)
                    model=ModelRegistry.create(data['model']); model.load(path)
                    return self.new(data['model'],model)
                from ..structural_modeling.RelationalSchema import RelationalSchema
                model=RelationalSchema()
                try: model.open_tikz(path)
                except Exception: model.close(); raise
                return self.new('RelationalSchema',model)
            from ..structural_modeling.RelationalSchema import RelationalSchema
            model=RelationalSchema()
            try: model.open_database(path)
            except Exception: model.close(); raise
            return self.new('RelationalSchema',model)
        except Exception as exc:
            QMessageBox.critical(self,'Open failed',str(exc))

    def close_tab(self,index):
        editor=self.tabs.widget(index)
        if isinstance(editor,SchemaEditor):
            if not editor.confirm_discard(): return
            editor.model.close()
        elif not editor.can_close(): return
        self.tabs.removeTab(index); editor.deleteLater()

    def closeEvent(self,event):
        for i in range(self.tabs.count()):
            editor=self.tabs.widget(i)
            if isinstance(editor,SchemaEditor):
                if not editor.confirm_discard(): event.ignore(); return
            elif not editor.can_close(): event.ignore(); return
        for i in range(self.tabs.count()):
            editor=self.tabs.widget(i)
            if isinstance(editor,SchemaEditor): editor.model.close()
        event.accept()
