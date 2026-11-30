from ...core.ZoomableGraphicsView import ZoomableGraphicsView
from pathlib import Path
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QBrush, QColor, QPen, QFont, QPolygonF, QPainter
from PySide6.QtWidgets import (QMainWindow, QGraphicsScene, QGraphicsView,
    QFileDialog, QInputDialog, QMessageBox, QToolBar)
from ..RelationalSchema import RelationalSchema
from .AutoLayout import AutoLayout
from .EditableLabel import EditableLabel


class SchemaEditor(QMainWindow):
    def __init__(self, model=None):
        super().__init__()
        self.model=model or RelationalSchema()
        self.setWindowTitle('ND Modeling — Relational Schema')
        self.resize(1250,800)
        self.scene=QGraphicsScene(self)
        self.view=ZoomableGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setCentralWidget(self.view)
        toolbar=QToolBar('Schema',self)
        self.addToolBar(toolbar)
        for label, fn in [
            ('Open SQLite',self.open_database),('Open TikZ',self.open_tikz),('Import visual TikZ',self.import_visual_tikz),
            ('Export TikZ',self.export_tikz),('Apply to SQLite',self.apply_to_database),
            ('Create SQLite',self.create_database),('Add table',self.add_table),
            ('Add field',self.add_field),('Add FK field',self.add_foreign_key),
            ('Add index',self.add_index),('Advanced',self.advanced),('Auto layout',self.draw),
            ('Zoom +',lambda:self.view.zoom(1.2)),
            ('Zoom −',lambda:self.view.zoom(1/1.2)),
            ('Fit',self.fit)]:
            toolbar.addAction(label,fn)
        self.draw()

    def run(self, fn):
        try:
            fn()
        except Exception as exc:
            QMessageBox.critical(self,'Schema operation',str(exc))
        finally:
            self.draw()

    def choose_file(self, title, pattern, save=False):
        fn=QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
        return fn(self,title,'',pattern)[0]

    def confirm_discard(self):
        if not self.model.operations:
            return True
        return QMessageBox.question(self,'Pending edits',
            'Pending offline changes may be lost. Continue?') == QMessageBox.StandardButton.Yes

    def open_database(self):
        if not self.confirm_discard(): return
        path=self.choose_file('Open database','SQLite (*.db *.sqlite *.sqlite3);;All files (*)')
        if path: self.run(lambda:self.model.open_database(path))

    def open_tikz(self):
        if not self.confirm_discard(): return
        path=self.choose_file('Open diagram','TikZ (*.tex *.tikz);;All files (*)')
        if path: self.run(lambda:self.model.open_tikz(path))

    def import_visual_tikz(self):
        if not self.confirm_discard(): return
        path=self.choose_file('Import visual TikZ as NEW schema','TikZ (*.tex *.tikz)')
        if not path: return
        if QMessageBox.question(self,'Lossy visual import','Only supported tabular drawings can be imported. Defaults, constraints, triggers, composite key order and other hidden details cannot be recovered. Create a NEW approximate schema?')!=QMessageBox.StandardButton.Yes: return
        self.run(lambda:self.model.import_visual_tikz(path))

    def export_tikz(self):
        path=self.choose_file('Export diagram','TikZ (*.tex *.tikz)',True)
        if path:
            if not Path(path).suffix: path += '.tex'
            self.run(lambda:self.model.export_tikz(path))

    def apply_to_database(self):
        if self.model.database_path:
            QMessageBox.information(self,'Live database','Changes are already saved automatically.')
            return
        path=self.choose_file('Apply pending changes to matching database','SQLite (*.db *.sqlite *.sqlite3);;All files (*)')
        if path: self.run(lambda:self.model.apply_to_database(path))

    def create_database(self):
        if self.model.database_path:
            QMessageBox.information(self,'Live database','Use an offline TikZ document to create a new schema-only database.')
            return
        path=self.choose_file('Create new database','SQLite (*.sqlite3 *.db)',True)
        if path:
            if not Path(path).suffix: path += '.sqlite3'
            self.run(lambda:self.model.create_database(path))

    def prompt(self,title,label,value=''):
        text,ok=QInputDialog.getText(self,title,label,text=value)
        return text.strip() if ok and text.strip() else None

    def choose(self,title,label,items):
        if not items:
            QMessageBox.information(self,title,'No available choices.')
            return None
        value,ok=QInputDialog.getItem(self,title,label,items,0,False)
        return value if ok else None

    def choose_table(self):
        return self.choose('Table','Select table',[t['name'] for t in self.model.snapshot['tables']])

    def edit(self,op):
        self.run(lambda:self.model.edit(op))

    def add_table(self):
        name=self.prompt('Add table','Table name (created with an INTEGER primary key named id)')
        if name: self.edit(dict(kind='add_table',table=name))

    def add_field(self):
        table=self.choose_table()
        if table is None: return
        name=self.prompt('Add field','Column name')
        if name is None: return
        datatype=self.prompt('Add field','SQLite data type','TEXT')
        if datatype: self.edit(dict(kind='add_field',table=table,field=name,type=datatype))

    def add_foreign_key(self):
        table=self.choose_table()
        if table is None: return
        name=self.prompt('Foreign key','New column name')
        if name is None: return
        target=self.choose('Foreign key','Referenced table',[t['name'] for t in self.model.snapshot['tables']])
        if target is None: return
        parent=next(t for t in self.model.snapshot['tables'] if t['name']==target)
        column=self.choose('Foreign key','Referenced column',[f['name'] for f in parent['fields']])
        if column is None: return
        default=next(f['type'] for f in parent['fields'] if f['name']==column) or 'BLOB'
        datatype=self.prompt('Foreign key','New column data type',default)
        if datatype: self.edit(dict(kind='add_field',table=table,field=name,type=datatype,reference=[target,column]))

    def add_index(self):
        table=self.choose_table()
        if table is None: return
        fields=[]
        available=[f['name'] for t in self.model.snapshot['tables'] if t['name']==table for f in t['fields']]
        while available:
            column=self.choose('Index','Select next indexed column',available)
            if column is None: return
            fields.append(column)
            available.remove(column)
            if not available or QMessageBox.question(self,'Index','Add another indexed column?') != QMessageBox.StandardButton.Yes:
                break
        if not fields: return
        name=self.prompt('Index','Index name','idx_'+table+'_'+'_'.join(fields))
        if not name: return
        unique=QMessageBox.question(self,'Index','Unique index?') == QMessageBox.StandardButton.Yes
        self.edit(dict(kind='add_index',table=table,name=name,fields=fields,unique=unique))

    def choose_fields(self,table,label):
        available=[f['name'] for t in self.model.snapshot['tables'] if t['name']==table for f in t['fields']]
        result=[]
        while available:
            field=self.choose(label,'Choose next column (ordered)',available)
            if field is None: return []
            result.append(field); available.remove(field)
            if not available or QMessageBox.question(self,label,'Add another column?') != QMessageBox.StandardButton.Yes: break
        return result

    def advanced(self):
        action=self.choose('Advanced schema changes','Operation',[
            'Add FK to existing columns','Remove foreign key','Change field type',
            'Drop field','Drop table','Drop index'])
        if not action: return
        table=self.choose_table()
        if table is None: return
        data=next(t for t in self.model.snapshot['tables'] if t['name']==table)
        op=dict(table=table)
        if action=='Add FK to existing columns':
            fields=self.choose_fields(table,'Source columns')
            if not fields: return
            target=self.choose_table()
            if target is None: return
            targets=self.choose_fields(target,'Referenced columns')
            if not targets: return
            actions=['NO ACTION','RESTRICT','CASCADE','SET NULL','SET DEFAULT']
            delete=self.choose('Foreign key','ON DELETE',actions)
            if delete is None: return
            update=self.choose('Foreign key','ON UPDATE',actions)
            if update is None: return
            op.update(kind='add_foreign_key',fields=fields,target=target,target_fields=targets,on_delete=delete,on_update=update)
        elif action=='Remove foreign key':
            ids=sorted({f['id'] for f in data['foreign_keys']})
            labels={str(i)+': '+', '.join(f["from"]+' → '+f['table']+'.'+str(f['to'] or 'PK') for f in data['foreign_keys'] if f['id']==i):i for i in ids}
            selected=self.choose('Remove FK','Foreign key',list(labels))
            if selected is None: return
            op.update(kind='drop_foreign_key',id=labels[selected])
        elif action=='Drop index':
            name=self.choose('Drop index','Explicit index',[i['name'] for i in data['indexes'] if i['origin']=='c'])
            if name is None: return
            op.update(kind='drop_index',name=name)
        elif action=='Drop table':
            op.update(kind='drop_table')
        else:
            field=self.choose(action,'Column',[f['name'] for f in data['fields'] if not f['hidden']])
            if field is None: return
            op.update(field=field)
            if action=='Drop field': op.update(kind='drop_field')
            else:
                datatype=self.prompt(action,'New data type',next(f['type'] for f in data['fields'] if f['name']==field))
                if not datatype: return
                op.update(kind='change_type',type=datatype)
        if QMessageBox.question(self,'Confirm schema migration',action+' on '+table+'? A live database is changed immediately. Dropping data is irreversible without a backup. Confirm?') != QMessageBox.StandardButton.Yes: return
        self.edit(op)

    def rename(self,table,field=None):
        old=field if field is not None else table
        name=self.prompt('Rename','New name',old)
        if name and name!=old:
            op=dict(kind='rename_field' if field is not None else 'rename_table',table=table,name=name)
            if field is not None: op['field']=field
            self.edit(op)

    def label(self,text,x,y,callback=None,bold=False,color='#17263b'):
        item=EditableLabel(text,callback)
        item.setDefaultTextColor(QColor(color))
        font=QFont('Sans Serif',10)
        font.setBold(bold)
        item.setFont(font)
        item.setTextWidth(AutoLayout.WIDTH-10)
        item.setPos(x+3,y)
        self.scene.addItem(item)

    def draw(self):
        self.scene.clear()
        tables=self.model.snapshot['tables']
        positions=AutoLayout.arrange(tables)
        by_name={t['name']:t for t in tables}
        width,row=AutoLayout.WIDTH,AutoLayout.ROW
        pen=QPen(QColor('#7890a8'))
        for t in tables:
            name=t['name']; x,y=positions[name]
            height=AutoLayout.height(t)
            self.scene.addRect(x,y,width,height,pen,QBrush(QColor('#ffffff')))
            self.scene.addRect(x,y,width,row,pen,QBrush(QColor('#dce9f5')))
            self.label(name,x,y,lambda n=name:self.rename(n),True)
            fks={f['from'] for f in t['foreign_keys']}
            for i,f in enumerate(t['fields'],1):
                prefix=('PK ' if f['pk'] else '')+('FK ' if f['name'] in fks else '')
                self.label(prefix+f['name']+' : '+f['type'],x,y+i*row,lambda n=name,c=f['name']:self.rename(n,c))
            for i,index in enumerate(t['indexes'],1+len(t['fields'])):
                cols=', '.join(str(c['name'] or 'expression') for c in index['columns'] if c['key'])
                self.label(('UQ ' if index['unique'] else 'IDX ')+index['name']+' ('+cols+')',x,y+i*row,color='#46627c')
        for t in tables:
            x,y=positions[t['name']]
            for f in t['foreign_keys']:
                target=f['table']
                if target not in positions: continue
                tx,ty=positions[target]
                source_row=next((i for i,c in enumerate(t['fields'],1) if c['name']==f['from']),0)
                dest_row=next((i for i,c in enumerate(by_name[target]['fields'],1) if c['name']==f['to'] or (f['to'] is None and c['pk']==f['seq']+1)),0)
                sy=y+(source_row+.5)*row; dy=ty+(dest_row+.5)*row
                if target==t['name']:
                    sx=ex=x+width
                    points=[(sx,sy),(sx+45,sy),(sx+45,dy if dy!=sy else dy-12),(ex,dy if dy!=sy else dy-12)]
                else:
                    sx=x if tx<x else x+width
                    ex=tx+width if tx<x else tx
                    mid=(sx+ex)/2
                    if sx==ex or tx==x: mid=max(x,tx)+width+45; sx=x+width; ex=tx+width
                    points=[(sx,sy),(mid,sy),(mid,dy),(ex,dy)]
                edgepen=QPen(QColor('#287c9b'),2)
                for a,b in zip(points,points[1:]):
                    self.scene.addLine(*a,*b,edgepen).setZValue(-1)
                ex,ey=points[-1]; prev=points[-2]
                sign=1 if ex>prev[0] else -1
                arrow=QPolygonF([QPointF(ex,ey),QPointF(ex-sign*9,ey-4),QPointF(ex-sign*9,ey+4)])
                self.scene.addPolygon(arrow,edgepen,QBrush(QColor('#287c9b')))
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-30,-30,30,30))
        mode=str(self.model.database_path) if self.model.database_path else f'Offline • {len(self.model.operations)} pending edits'
        self.statusBar().showMessage(mode+' | Double-click table or field to rename | '+str(self.model.tikz_path or 'No TikZ file selected')+(' | Backup: '+str(self.model.last_backup) if self.model.last_backup else ''))

    def fit(self):
        if self.scene.items(): self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)

    def closeEvent(self,event):
        if self.confirm_discard():
            self.model.close()
            event.accept()
        else: event.ignore()
