import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from src.structural_modeling.RelationalSchema import RelationalSchema

class TestRelationalSchema(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'demo.db'
        self.tex=Path(self.temp.name)/'demo.tex'
        with closing(sqlite3.connect(self.db)) as c, c:
            c.executescript('CREATE TABLE parent(id INTEGER PRIMARY KEY, label TEXT); CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id)); CREATE INDEX idx_child ON child(parent_id); INSERT INTO parent VALUES(1, "kept"); INSERT INTO child VALUES(1,1);')
        self.model=RelationalSchema()
        self.addCleanup(self.model.close)
        self.model.open_database(self.db)
        self.model.export_tikz(self.tex)

    def test_roundtrip(self):
        m=self.model
        m.open_tikz(self.tex)
        for op in [
            dict(kind='rename_table',table='parent',name='parents'),
            dict(kind='rename_field',table='parents',field='label',name='title'),
            dict(kind='add_table',table='extra'),
            dict(kind='add_field',table='extra',field='parent_id',type='INTEGER',reference=['parents','id']),
            dict(kind='add_index',table='extra',name='idx_extra',fields=['parent_id'])]:
            m.edit(op)
        m.open_tikz(self.tex)
        self.assertEqual(len(m.operations),5)
        m.apply_to_database(self.db)
        m.edit(dict(kind='add_field',table='parents',field='note',type='TEXT'))
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertEqual(c.execute('SELECT title FROM parents').fetchone(),('kept',))
            self.assertEqual(c.execute('SELECT parent_id FROM child').fetchone(),(1,))
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
            self.assertEqual(c.execute('PRAGMA index_list(extra)').fetchone()[1],'idx_extra')
        m.open_tikz(self.tex)
        self.assertFalse(m.operations)

    def test_conflict(self):
        m=self.model
        m.open_tikz(self.tex)
        m.edit(dict(kind='add_table',table='offline'))
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute('CREATE TABLE external(id INTEGER)')
        with self.assertRaises(ValueError):
            m.apply_to_database(self.db)
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertFalse(c.execute("SELECT name FROM sqlite_master WHERE name='offline'").fetchall())

    def test_rollback(self):
        m=self.model
        with self.assertRaises(sqlite3.OperationalError):
            m.adapter.apply([dict(kind='add_table',table='good'),dict(kind='add_table',table='parent')])
        self.assertNotIn('good',[t['name'] for t in m.adapter.snapshot()['tables']])

    def test_new_database(self):
        m=self.model
        m.open_tikz(self.tex)
        target=Path(self.temp.name)/'new.db'
        m.create_database(target)
        with closing(sqlite3.connect(target)) as c, c:
            self.assertEqual(c.execute('SELECT count(*) FROM parent').fetchone(),(0,))
        with self.assertRaises(FileExistsError):
            m.adapter.save_new(target)

if __name__=='__main__':
    unittest.main()
