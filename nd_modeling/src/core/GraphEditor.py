from .ZoomableGraphicsView import ZoomableGraphicsView
from pathlib import Path
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QBrush,QColor,QPen,QFont,QPainterPath,QPolygonF,QPainter
from PySide6.QtWidgets import (QMainWindow,QGraphicsScene,QGraphicsView,QTreeWidget,QTreeWidgetItem,
    QSplitter,QToolBar,QInputDialog,QMessageBox,QFileDialog,QGraphicsTextItem)
from .GraphModel import GraphModel
from ..structural_modeling.relational_support.EditableLabel import EditableLabel

class GraphEditor(QMainWindow):
    def __init__(self,model):
        super().__init__()
        self.model=model
        self.dirty=False
        self.setWindowTitle(type(model).__name__)
        self.resize(1250,800)
        self.scene=QGraphicsScene(self)
        self.view=ZoomableGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels(['Elements','Type'])
        self.tree.itemDoubleClicked.connect(lambda item,col:self.edit_item(item))
        split=QSplitter()
        split.addWidget(self.tree); split.addWidget(self.view); split.setSizes([280,970])
        self.setCentralWidget(split)
        bar=QToolBar('Model'); self.addToolBar(bar)
        for label,fn in [('Open',self.open),('Save',self.save),('Save as',self.save_as),('Export TikZ',self.export),('Add node',self.add_node),('Add relation',self.add_edge),('Edit',self.edit_selected),('Delete',self.delete_selected),('Auto layout',self.draw),('Fit',self.fit),('Zoom +',lambda:self.view.zoom(1.2)),('Zoom −',lambda:self.view.zoom(1/1.2))]:
            bar.addAction(label,fn)
        self.draw()

    def choose(self,title,label,items):
        if not items:
            QMessageBox.information(self,title,'No available choices.')
            return None
        result,ok=QInputDialog.getItem(self,title,label,list(items),0,False)
        return result if ok else None

    def prompt(self,title,label,value=''):
        text,ok=QInputDialog.getText(self,title,label,text=value)
        return text.strip() if ok else None

    def details(self,value=''):
        text,ok=QInputDialog.getMultiLineText(self,'Properties','Details / expression / attributes:',value)
        return text if ok else None

    def run(self,fn):
        try: return fn()
        except Exception as exc: QMessageBox.critical(self,'Model',str(exc))

    def changed(self):
        self.dirty=True
        if self.model.path:
            try: self.model.autosave(); self.dirty=False
            except Exception as exc: QMessageBox.critical(self,'Auto-save failed',str(exc))
        self.draw()

    def add_node(self):
        kind=self.choose('Node','Type',self.model.NODE_TYPES)
        if not kind: return
        name=self.prompt('Node','Name')
        if not name: return
        details=self.details()
        if details is None: return
        self.model.add_node(kind,name,details); self.changed()

    def node_choice(self,label):
        choices={f"{n['name']} [{n['kind']}] — {id[:8]}":id for id,n in self.model.nodes.items()}
        selected=self.choose('Relation',label,choices)
        return choices.get(selected)

    def add_edge(self):
        source=self.node_choice('Source')
        if source is None: return
        target=self.node_choice('Target')
        if target is None: return
        kind=self.choose('Relation','Type',self.model.EDGE_TYPES)
        if not kind: return
        label=self.prompt('Relation','Label / cardinality / guard')
        if label is None: return
        try: self.model.add_edge(source,target,kind,label); self.changed()
        except ValueError as exc: QMessageBox.warning(self,'Relation',str(exc))

    def edit_item(self,item):
        if item is None: return
        data=item.data(0,Qt.ItemDataRole.UserRole)
        if data: self.edit_element(*data)

    def edit_selected(self):
        self.edit_item(self.tree.currentItem())

    def edit_element(self,kind,id):
        if kind=='node':
            n=self.model.nodes.get(id)
            if not n: return
            name=self.prompt('Edit node','Name',n['name'])
            if not name: return
            details=self.details(n['details'])
            if details is None: return
            n.update(name=name,details=details)
        else:
            e=self.model.edges.get(id)
            if not e: return
            label=self.prompt('Edit relation','Label / cardinality / guard',e['label'])
            if label is None: return
            e['label']=label
        self.changed()

    def delete_selected(self):
        item=self.tree.currentItem()
        data=item.data(0,Qt.ItemDataRole.UserRole) if item else None
        if not data: return
        if QMessageBox.question(self,'Delete','Delete this element and any incident relations?')!=QMessageBox.StandardButton.Yes: return
        kind,id=data
        (self.model.remove_node if kind=='node' else self.model.remove_edge)(id)
        self.changed()

    def draw(self):
        self.scene.clear(); self.tree.clear()
        nodes=QTreeWidgetItem(self.tree,['Nodes']); edges=QTreeWidgetItem(self.tree,['Relations'])
        positions=self.model.layout()
        w,h=230,100
        pen=QPen(QColor('#7890a8'),1.4)
        for id,n in self.model.nodes.items():
            item=QTreeWidgetItem(nodes,[n['name'],n['kind']]); item.setData(0,Qt.ItemDataRole.UserRole,('node',id))
            x,y=positions[id]
            shape=n['kind']
            brush=QBrush(QColor('#f0f5fa'))
            if shape in ('Decision','Gateway','Choice','Relationship'):
                self.scene.addPolygon(QPolygonF([QPointF(x+w/2,y),QPointF(x+w,y+h/2),QPointF(x+w/2,y+h),QPointF(x,y+h/2)]),pen,brush)
            elif shape in ('Place','Initial','Final','Start Event','End Event','Use Case'):
                self.scene.addEllipse(x,y,w,h,pen,brush)
            else:
                self.scene.addRect(x,y,w,h,pen,brush)
            label=EditableLabel(n['name']+'\n'+n['kind']+('\n'+n['details'][:100] if n['details'] else ''),lambda i=id:self.edit_element('node',i))
            label.setDefaultTextColor(QColor('#17263b')); label.setTextWidth(w-24)
            label.setPos(x+12,y+10); self.scene.addItem(label)
        for id,e in self.model.edges.items():
            a,b=e['source'],e['target']
            text=self.model.nodes[a]['name']+' → '+self.model.nodes[b]['name']
            item=QTreeWidgetItem(edges,[text,e['kind']]); item.setData(0,Qt.ItemDataRole.UserRole,('edge',id))
            x,y=positions[a]; tx,ty=positions[b]
            path=QPainterPath()
            if a==b:
                path.moveTo(x+w,y+h/2); path.cubicTo(x+w+80,y-60,x+w+80,y+h+60,x+w,y+h*.75)
            else:
                sx=x+w if tx>=x else x; ex=tx if tx>=x else tx+w
                sy=y+h/2; ey=ty+h/2
                if x==tx: sx=ex=x+w
                mx=(sx+ex)/2 if x!=tx else sx+65
                path.moveTo(sx,sy); path.cubicTo(mx,sy,mx,ey,ex,ey)
            self.scene.addPath(path,QPen(QColor('#287c9b'),2)).setZValue(-1)
            end=path.pointAtPercent(1); prev=path.pointAtPercent(.96)
            dx=end.x()-prev.x(); dy=end.y()-prev.y(); mag=max((dx*dx+dy*dy)**.5,1)
            ux,uy=dx/mag,dy/mag
            poly=QPolygonF([end,QPointF(end.x()-ux*10-uy*5,end.y()-uy*10+ux*5),QPointF(end.x()-ux*10+uy*5,end.y()-uy*10-ux*5)])
            self.scene.addPolygon(poly,QPen(QColor('#287c9b')),QBrush(QColor('#287c9b')))
            midpoint=path.pointAtPercent(.5)
            label=EditableLabel(e['kind']+(': '+e['label'] if e['label'] else ''),lambda i=id:self.edit_element('edge',i))
            label.setDefaultTextColor(QColor('#287c9b'))
            label.setPos(midpoint.x(),midpoint.y()-23); self.scene.addItem(label)
        self.tree.expandAll()
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-30,-30,30,30))
        self.statusBar().showMessage(str(self.model.path or 'Unsaved')+(' *' if self.dirty else '')+' | Double-click a node or relation to edit')

    def fit(self):
        if self.scene.items(): self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)

    def save(self):
        if not self.model.path: return self.save_as()
        try: self.model.save(self.model.path); self.dirty=False; self.draw(); return True
        except Exception as exc: QMessageBox.critical(self,'Save failed',str(exc)); return False

    def save_as(self):
        path=QFileDialog.getSaveFileName(self,'Save model','','ND Model (*.json);;TikZ (*.tex)')[0]
        if not path: return False
        if not Path(path).suffix: path+='.json'
        try: self.model.save(path); self.dirty=False; self.draw(); return True
        except Exception as exc: QMessageBox.critical(self,'Save failed',str(exc)); return False

    def export(self):
        path=QFileDialog.getSaveFileName(self,'Export TikZ','','TikZ (*.tex)')[0]
        if path: self.run(lambda:self.model.export_tikz(path if Path(path).suffix else path+'.tex'))

    def can_close(self):
        if not self.dirty: return True
        response=QMessageBox.question(self,'Unsaved model','Save before closing?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
        if response==QMessageBox.StandardButton.Save: return bool(self.save())
        return response==QMessageBox.StandardButton.Discard

    def open(self):
        if not self.can_close(): return
        path=QFileDialog.getOpenFileName(self,'Open model','','ND Model (*.json *.tex *.tikz)')[0]
        if path:
            try: self.model.load(path); self.dirty=False; self.draw()
            except Exception as exc: QMessageBox.critical(self,'Open failed',str(exc))
