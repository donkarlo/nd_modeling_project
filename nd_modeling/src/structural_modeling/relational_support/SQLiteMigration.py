import re
import uuid


class SQLiteMigration:
    """Transactional table rebuilding for SQLite versions without DROP COLUMN."""
    TOKEN = re.compile(r"""--[^\n]*|/\*[\s\S]*?\*/|'(?:''|[^'])*'|"(?: ""|[^"])*"|\x60(?:\x60\x60|[^\x60])*\x60|\[[^\]]*\]|[A-Za-z_][\w$]*|[(),]|\S""".replace('(?: ""','(?:""'))
    CONSTRAINTS = {'CONSTRAINT','PRIMARY','UNIQUE','CHECK','FOREIGN','NOT','NULL','DEFAULT','COLLATE','REFERENCES','GENERATED','AS'}
    TABLE_CONSTRAINTS = {'CONSTRAINT','PRIMARY','UNIQUE','CHECK','FOREIGN'}

    def __init__(self, adapter):
        self.adapter=adapter
        self.c=adapter.connection
        self.q=adapter.quote

    @classmethod
    def tokens(cls, text):
        return [m for m in cls.TOKEN.finditer(text) if not m.group().startswith(('--','/*'))]

    @staticmethod
    def ident(value):
        if value.startswith('['): return value[1:-1]
        if value[:1] in ('"', "'", '\x60'):
            return value[1:-1].replace(value[0]*2,value[0])
        return value

    @classmethod
    def parts(cls, sql):
        depth=0; start=None; pieces=[]
        for m in cls.tokens(sql):
            token=m.group()
            if token=='(':
                if depth==0: start=m.end()
                depth+=1
            elif token==')':
                depth-=1
                if depth==0:
                    pieces.append(sql[start:m.start()].strip())
                    return pieces,sql[m.end():].strip().rstrip(';')
            elif token==',' and depth==1:
                pieces.append(sql[start:m.start()].strip()); start=m.end()
        raise ValueError('Unsupported CREATE TABLE syntax')

    @classmethod
    def field_name(cls, part):
        ts=cls.tokens(part)
        if not ts or ts[0].group().upper() in cls.TABLE_CONSTRAINTS: return None
        return cls.ident(ts[0].group())

    @classmethod
    def replace_type(cls, part, datatype):
        ts=cls.tokens(part)
        first=ts[0].end(); depth=0; end=len(part)
        for t in ts[1:]:
            v=t.group()
            if v=='(': depth+=1
            elif v==')': depth-=1
            elif depth==0 and v.upper() in cls.CONSTRAINTS:
                end=t.start(); break
        return part[:first]+' '+datatype+' '+part[end:].lstrip()

    def table(self,name):
        t=next((x for x in self.adapter.snapshot()['tables'] if x['name']==name),None)
        if t is None: raise ValueError('Unknown table: '+name)
        return t

    def referenced(self,table,field=None):
        for t in self.adapter.snapshot()['tables']:
            for f in t['foreign_keys']:
                if f['table'].casefold()==table.casefold() and (field is None or f['to'] is None or f['to'].casefold()==field.casefold()):
                    if t['name']!=table or field is not None:
                        raise ValueError('Referenced by foreign key in '+t['name']+'; remove the dependent relationship first.')

    def external_dependencies(self,table,field=None):
        for obj in self.adapter.snapshot()['objects']:
            if obj['type'] not in ('view','trigger'): continue
            if obj['type']=='trigger' and obj['tbl_name']==table and field is None: continue
            names={self.ident(t.group()).casefold() for t in self.tokens(obj['sql'])}
            if table.casefold() in names and (field is None or field.casefold() in names):
                raise ValueError('Dependent '+obj['type']+': '+obj['name'])

    def remove_foreign_key(self, name, parts, suffix, fk_id):
        # Build a scratch schema for every candidate, and verify exactly the
        # requested PRAGMA FK group disappeared. Never guess on ambiguous SQL.
        import sqlite3
        from contextlib import closing
        before=self.table(name)['foreign_keys']
        selected=[f for f in before if f['id']==fk_id]
        if not selected: raise ValueError('Unknown foreign key')
        def groups(rows):
            from collections import Counter
            by={}
            for f in rows:
                by.setdefault(f['id'],[]).append((f['seq'],f['table'],f['from'],f['to'],f['on_update'],f['on_delete'],f['match']))
            return Counter(tuple(sorted(v)) for v in by.values())
        expected=groups([f for f in before if f['id']!=fk_id])
        candidates=[]
        for i,part in enumerate(parts):
            tokens=self.tokens(part)
            # Table-level foreign key (including named constraints).
            if self.field_name(part) is None:
                if any(t.group().upper()=='FOREIGN' for t in tokens):
                    candidates.append(parts[:i]+parts[i+1:])
                continue
            # Inline REFERENCES clauses: test the end at token boundaries.
            # Only consume legal FK syntax, not following column constraints.
            for j,tok in enumerate(tokens):
                if tok.group().upper()!='REFERENCES': continue
                start=tok.start()
                if j>=2 and tokens[j-2].group().upper()=='CONSTRAINT':
                    start=tokens[j-2].start()
                depth=0
                for k,token in enumerate(tokens[j+1:],j+1):
                    v=token.group().upper()
                    if v=='(': depth+=1
                    elif v==')': depth-=1
                    if k>j+1 and depth==0:
                        if v in {'CONSTRAINT','PRIMARY','UNIQUE','CHECK','COLLATE','DEFAULT','GENERATED','AS','REFERENCES'} or (v=='NOT' and k+1<len(tokens) and tokens[k+1].group().upper()=='NULL'):
                            end=token.start()
                            candidates.append(parts[:i]+[(part[:start]+' '+part[end:]).strip()]+parts[i+1:])
                            break
                else:
                    candidates.append(parts[:i]+[part[:start].strip()]+parts[i+1:])
        valid=[]
        for candidate in candidates:
            try:
                with closing(sqlite3.connect(':memory:')) as probe:
                    probe.row_factory=sqlite3.Row
                    probe.execute('CREATE TABLE '+self.q(name)+' ('+', '.join(candidate)+') '+suffix)
                    rows=[dict(r) for r in probe.execute('SELECT * FROM pragma_foreign_key_list(?)',(name,))]
                    if groups(rows)==expected: valid.append(candidate)
            except sqlite3.Error:
                pass
        if not valid: raise ValueError('Could not isolate this foreign-key clause safely')
        if any(v!=valid[0] for v in valid[1:]): raise ValueError('Ambiguous duplicate foreign-key clauses')
        return valid[0]

    def apply(self,op):
        kind=op['kind']; name=op['table']; t=self.table(name)
        if kind=='drop_table':
            self.referenced(name); self.external_dependencies(name)
            self.c.execute('DROP TABLE '+self.q(name)); return
        if kind=='drop_index':
            index=next((i for i in t['indexes'] if i['name']==op['name']),None)
            if not index or index['origin']!='c': raise ValueError('Only explicit indexes can be dropped')
            self.c.execute('DROP INDEX '+self.q(op['name'])); return
        schema=self.adapter.snapshot()['objects']
        obj=next(o for o in schema if o['type']=='table' and o['name']==name)
        if not re.match(r'\s*CREATE\s+TABLE\b',obj['sql'],re.I):
            raise ValueError('Virtual tables cannot be rebuilt safely')
        parts,suffix=self.parts(obj['sql'])
        if kind in ('drop_field','change_type'):
            field=op['field']
            indexes=[i for i,p in enumerate(parts) if self.field_name(p)==field]
            if len(indexes)!=1: raise ValueError('Column definition not found')
            idx=indexes[0]
            current=next(f for f in t['fields'] if f['name']==field)
            if current['hidden']: raise ValueError('Generated/hidden column changes not supported')
            if kind=='drop_field':
                if current['pk']: raise ValueError('Remove primary-key constraints before dropping this column')
                self.referenced(name,field); self.external_dependencies(name,field)
                if any(f['from']==field for f in t['foreign_keys']):
                    raise ValueError('Remove the foreign key before dropping the column')
                # SQLite will reject remaining constraints or indexes referencing it.
                del parts[idx]
                if not any(self.field_name(p) is not None for p in parts):
                    raise ValueError('Cannot drop the last column')
            else:
                parts[idx]=self.replace_type(parts[idx],self.adapter.datatype(op['type']))
        elif kind=='drop_foreign_key':
            parts=self.remove_foreign_key(name,parts,suffix,op['id'])
        elif kind=='add_foreign_key':
            fields=op['fields']; target=op['target']; targets=op['target_fields']
            if not fields or len(fields)!=len(targets) or len(set(fields))!=len(fields):
                raise ValueError('Foreign key requires equally sized distinct column lists')
            parent=self.table(target)
            if not set(fields)<={f['name'] for f in t['fields']} or not set(targets)<={f['name'] for f in parent['fields']}:
                raise ValueError('Unknown foreign key column')
            pk=[f['name'] for f in sorted(parent['fields'],key=lambda f:f['pk']) if f['pk']]
            unique=any(i['unique'] and not i['partial'] and [x['name'] for x in i['columns'] if x['key']]==targets for i in parent['indexes'])
            if pk!=targets and not unique: raise ValueError('Referenced columns must be an ordered primary or unique key')
            actions={'NO ACTION','RESTRICT','CASCADE','SET NULL','SET DEFAULT'}
            delete=op.get('on_delete','NO ACTION'); update=op.get('on_update','NO ACTION')
            if delete not in actions or update not in actions: raise ValueError('Unsupported FK action')
            parts.append('FOREIGN KEY ('+', '.join(map(self.q,fields))+') REFERENCES '+self.q(target)+' ('+', '.join(map(self.q,targets))+') ON DELETE '+delete+' ON UPDATE '+update)
        else:
            raise ValueError('Unsupported migration '+kind)
        self.rebuild(name,t,parts,suffix,schema)

    def rebuild(self,name,t,parts,suffix,schema):
        q=self.q; c=self.c
        temp='nd_migration_'+uuid.uuid4().hex
        original_sql=next(o['sql'] for o in schema if o['type']=='table' and o['name']==name)
        sequence=None
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'").fetchone():
            r=c.execute('SELECT seq FROM sqlite_sequence WHERE name=?',(name,)).fetchone()
            if r: sequence=r[0]
        c.execute('CREATE TABLE '+q(temp)+' ('+', '.join(parts)+') '+suffix)
        new_fields={f[1] for f in c.execute('PRAGMA table_xinfo('+q(temp)+')') if f[6]==0}
        cols=[f['name'] for f in t['fields'] if f['hidden']==0 and f['name'] in new_fields]
        all_names={f['name'].casefold() for f in t['fields']}|{x.casefold() for x in new_fields}
        if 'WITHOUT ROWID' not in suffix.upper():
            alias=next((x for x in ('rowid','_rowid_','oid') if x not in all_names),None)
            if alias is None: raise ValueError('All rowid aliases are shadowed; rebuild cannot preserve rowids')
            # Include hidden rowid to preserve identifiers even for non-INTEGER primary keys.
            cols.insert(0,alias)
        if not cols: raise ValueError('No common writable columns')
        selected=', '.join(map(q,cols))
        c.execute('INSERT INTO '+q(temp)+' ('+selected+') SELECT '+selected+' FROM '+q(name))
        if c.execute('SELECT count(*) FROM '+q(temp)).fetchone()[0]!=c.execute('SELECT count(*) FROM '+q(name)).fetchone()[0]:
            raise ValueError('Migration row count mismatch')
        c.execute('DROP TABLE '+q(name))
        c.execute('PRAGMA legacy_alter_table=ON')
        try:
            c.execute('ALTER TABLE '+q(temp)+' RENAME TO '+q(name))
        finally:
            c.execute('PRAGMA legacy_alter_table=OFF')
        for obj in schema:
            if obj['tbl_name']==name and obj['type'] in ('index','trigger'):
                c.execute(obj['sql'])
        if sequence is not None:
            current=c.execute('SELECT seq FROM sqlite_sequence WHERE name=?',(name,)).fetchone()
            if current: c.execute('UPDATE sqlite_sequence SET seq=? WHERE name=?',(max(sequence,current[0]),name))
            else: c.execute('INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)',(name,sequence))
        for obj in schema:
            if obj['type']=='view':
                c.execute('SELECT * FROM '+q(obj['name'])+' LIMIT 0')
