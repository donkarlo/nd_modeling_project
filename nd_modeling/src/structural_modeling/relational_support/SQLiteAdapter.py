import sqlite3
from contextlib import closing
import re
from .SQLiteMigration import SQLiteMigration
from pathlib import Path
from ...core.DatabaseAdapter import DatabaseAdapter


class SQLiteAdapter(DatabaseAdapter):
    def __init__(self, path=None, ddl=()):
        self.path = Path(path).resolve() if path is not None else None
        self.connection = sqlite3.connect(
            self.path.as_uri() + '?mode=rw', uri=True
        ) if self.path else sqlite3.connect(':memory:')
        self.connection.row_factory = sqlite3.Row
        if ddl:
            try:
                for sql in ddl:
                    if not re.match(r'^\s*CREATE\s', sql, re.I):
                        raise ValueError('Invalid schema definition')
                    self.connection.execute(sql)
                self.connection.commit()
            except Exception:
                self.connection.close()
                raise
        self.connection.execute('PRAGMA foreign_keys=ON')

    @staticmethod
    def quote(name):
        if not isinstance(name, str) or not name.strip() or '\x00' in name:
            raise ValueError('Invalid identifier')
        return '"' + name.replace('"', '""') + '"'

    @staticmethod
    def datatype(value):
        value = value.strip()
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_ ]*(?:\(\d+(?:\s*,\s*\d+)?\))?', value):
            raise ValueError('Invalid column type')
        if any(word.upper() in {'PRIMARY','KEY','REFERENCES','DEFAULT','UNIQUE','CHECK','NOT','NULL','COLLATE','CONSTRAINT','GENERATED','AS'} for word in re.findall(r'[A-Za-z_]+', value)):
            raise ValueError('Enter only the data type, without constraints')
        return value

    def snapshot(self):
        c = self.connection
        objects = [dict(r) for r in c.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 WHEN 'view' THEN 2 ELSE 3 END,name")]
        tables = []
        for obj in objects:
            if obj['type'] != 'table':
                continue
            name = obj['name']
            fields = [dict(r) for r in c.execute('SELECT * FROM pragma_table_xinfo(?)',(name,))]
            fks = [dict(r) for r in c.execute('SELECT * FROM pragma_foreign_key_list(?)',(name,))]
            indexes = []
            for row in c.execute('SELECT * FROM pragma_index_list(?)',(name,)):
                index = dict(row)
                index['columns'] = [dict(r) for r in c.execute('SELECT * FROM pragma_index_xinfo(?)',(index['name'],))]
                indexes.append(index)
            tables.append(dict(name=name, fields=fields, foreign_keys=fks, indexes=indexes))
        return dict(objects=objects, tables=tables)

    def apply(self, operations, expected=None):
        c = self.connection
        q = self.quote
        migration_kinds = {'drop_table','drop_field','change_type','add_foreign_key','drop_index','drop_foreign_key'}
        rebuilding = any(op['kind'] in migration_kinds for op in operations)
        if rebuilding:
            c.execute('PRAGMA foreign_keys=OFF')
        try:
            c.execute('BEGIN IMMEDIATE')
            if expected is not None and self.snapshot()['objects'] != expected:
                raise ValueError('Database schema has changed; reload before applying edits.')
            for op in operations:
                kind = op['kind']
                table = q(op['table'])
                if kind in migration_kinds:
                    SQLiteMigration(self).apply(op)
                    continue
                if kind == 'rename_table':
                    sql = f"ALTER TABLE {table} RENAME TO {q(op['name'])}"
                elif kind == 'rename_field':
                    sql = f"ALTER TABLE {table} RENAME COLUMN {q(op['field'])} TO {q(op['name'])}"
                elif kind == 'add_table':
                    sql = f"CREATE TABLE {table} ({q(op.get('field','id'))} {self.datatype(op.get('type','INTEGER'))} PRIMARY KEY)"
                elif kind == 'add_field':
                    sql = f"ALTER TABLE {table} ADD COLUMN {q(op['field'])} {self.datatype(op['type'])}"
                    if op.get('reference'):
                        target, column = op['reference']
                        # SQLite cannot retrofit a foreign key onto an existing column.
                        # Check that the parent key is a single-column primary/unique key.
                        parent = next((t for t in self.snapshot()['tables'] if t['name']==target), None)
                        if parent is None:
                            raise ValueError('Referenced table does not exist')
                        pk = [f['name'] for f in parent['fields'] if f['pk']]
                        unique = any(i['unique'] and not i['partial'] and [x['name'] for x in i['columns'] if x['key']]==[column] for i in parent['indexes'])
                        if pk != [column] and not unique:
                            raise ValueError('Reference must target a single-column primary or unique key')
                        sql += f' REFERENCES {q(target)} ({q(column)})'
                elif kind == 'add_index':
                    columns = ', '.join(q(x) for x in op['fields'])
                    if not columns:
                        raise ValueError('Choose at least one column')
                    unique = 'UNIQUE ' if op.get('unique') else ''
                    sql = f"CREATE {unique}INDEX {q(op['name'])} ON {table} ({columns})"
                else:
                    raise ValueError(f'Unsupported operation: {kind}')
                c.execute(sql)
            if rebuilding:
                violations=c.execute('PRAGMA foreign_key_check').fetchall()
                if violations:
                    raise ValueError('Migration violates foreign keys: '+str([tuple(r) for r in violations[:5]]))
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            if rebuilding:
                c.execute('PRAGMA legacy_alter_table=OFF')
                c.execute('PRAGMA foreign_keys=ON')
        return self.snapshot()

    def save_new(self, path):
        # Exclusive creation: never overwrite an existing database.
        path = Path(path)
        with path.open('xb'):
            pass
        try:
            with closing(sqlite3.connect(path)) as dest:
                self.connection.backup(dest)
        except Exception:
            path.unlink(missing_ok=True)
            raise

    def close(self):
        self.connection.close()
