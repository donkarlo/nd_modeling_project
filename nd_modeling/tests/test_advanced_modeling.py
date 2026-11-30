import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from src.structural_modeling.RelationalSchema import RelationalSchema
from src.structural_modeling.relational_support.SQLiteAdapter import SQLiteAdapter
from src.core.ModelRegistry import ModelRegistry

class TestAdvancedModeling(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.db=self.root/'advanced.db'
        self.tex=self.root/'advanced.tex'
        with closing(sqlite3.connect(self.db)) as c, c:
            c.executescript("""
            CREATE TABLE p(a INTEGER,b INTEGER,PRIMARY KEY(a,b));
            CREATE TABLE c(id INTEGER PRIMARY KEY AUTOINCREMENT,a INTEGER,b INTEGER,note TEXT,keep TEXT DEFAULT 'x,y');
            CREATE INDEX ix_c ON c(a);
            CREATE VIEW vc AS SELECT a,b FROM c;
            CREATE TABLE audit(val INTEGER);
            CREATE TRIGGER tr AFTER INSERT ON c BEGIN INSERT INTO audit VALUES(new.a); END;
            INSERT INTO p VALUES(1,2);
            INSERT INTO c(id,a,b,note) VALUES(14,1,2,'remove');
            """)
        self.model=RelationalSchema()
        self.addCleanup(self.model.close)
        self.model.open_database(self.db)
        self.model.export_tikz(self.tex)

    def test_advanced_offline_roundtrip(self):
        m=self.model
        m.open_tikz(self.tex)
        for op in [
            dict(kind='rename_table',table='p',name='parent'),
            dict(kind='add_foreign_key',table='c',fields=['a','b'],target='parent',target_fields=['a','b'],on_delete='CASCADE'),
            dict(kind='change_type',table='c',field='keep',type='VARCHAR(30)'),
            dict(kind='drop_field',table='c',field='note'),
            dict(kind='drop_index',table='c',name='ix_c')]:
            m.edit(op)
        m.open_tikz(self.tex)
        m.apply_to_database(self.db)
        self.assertTrue(m.last_backup.exists())
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertEqual(c.execute('SELECT * FROM c').fetchall(),[(14,1,2,'x,y')])
            self.assertEqual(c.execute('SELECT * FROM vc').fetchall(),[(1,2)])
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
            self.assertEqual(len(c.execute('PRAGMA foreign_key_list(c)').fetchall()),2)
            c.execute('INSERT INTO c(a,b) VALUES(1,2)')
            self.assertEqual(c.execute('SELECT max(id) FROM c').fetchone()[0],15)
            self.assertEqual(c.execute('SELECT count(*) FROM audit').fetchone()[0],2)
        m.edit(dict(kind='drop_foreign_key',table='c',id=0))
        m.edit(dict(kind='drop_table',table='parent'))
        self.assertFalse(m.snapshot['tables'][0]['foreign_keys'])

    def test_inline_fk_remove(self):
        a=SQLiteAdapter(ddl=['CREATE TABLE p(id INTEGER PRIMARY KEY)','CREATE TABLE c(id INTEGER PRIMARY KEY,pid INTEGER REFERENCES p(id) ON DELETE SET NULL, other INTEGER CONSTRAINT fk REFERENCES p(id) NOT NULL)'])
        self.addCleanup(a.close)
        a.apply([dict(kind='drop_foreign_key',table='c',id=0)])
        fks=a.snapshot()['tables'][0]['foreign_keys']
        self.assertEqual([x['from'] for x in fks],['pid'])
        self.assertEqual(a.snapshot()['tables'][0]['fields'][2]['notnull'],1)

    def test_invalid_fk_rolls_back(self):
        m=self.model
        with closing(sqlite3.connect(self.db)) as c, c: c.execute('UPDATE c SET a=999')
        before=m.snapshot
        with self.assertRaises(ValueError):
            m.edit(dict(kind='add_foreign_key',table='c',fields=['a','b'],target='p',target_fields=['a','b']))
        self.assertEqual(m.adapter.snapshot(),before)
        self.assertEqual(m.adapter.connection.execute('PRAGMA foreign_keys').fetchone()[0],1)

    def test_visual_import(self):
        a=SQLiteAdapter(ddl=['CREATE TABLE parent(id INTEGER PRIMARY KEY)','CREATE TABLE child(id INTEGER PRIMARY KEY,parent_id INTEGER REFERENCES parent(id))','CREATE INDEX ix ON child(parent_id)'])
        self.addCleanup(a.close)
        from src.structural_modeling.relational_support.TikzCodec import TikzCodec
        snap=a.snapshot()
        TikzCodec.save(self.tex,snap,snap['objects'],[])
        self.tex.write_text('\n'.join(line for line in self.tex.read_text().splitlines() if not line.startswith(TikzCodec.MARKER)))
        self.model.import_visual_tikz(self.tex)
        self.assertEqual(len(self.model.snapshot['tables']),2)
        self.assertEqual(self.model.snapshot['tables'][0]['foreign_keys'][0]['table'],'parent')
        self.assertIsNone(self.model.database_path)

    def test_all_graph_model_roundtrips(self):
        for names in ModelRegistry.GROUPS.values():
            for name in names:
                with self.subTest(model=name):
                    m=ModelRegistry.create(name)
                    a=m.add_node(m.NODE_TYPES[0],'Alpha','description')
                    b=m.add_node(m.NODE_TYPES[1],'Beta')
                    m.add_edge(a,b,m.EDGE_TYPES[0],'test')
                    for ext in ('.tex','.json'):
                        path=self.root/(name+ext)
                        m.save(path)
                        other=ModelRegistry.create(name); other.load(path)
                        self.assertEqual(m.snapshot(),other.snapshot())
                    self.assertEqual(len(m.layout()),2)
                    m.remove_node(a)
                    self.assertFalse(m.edges)
