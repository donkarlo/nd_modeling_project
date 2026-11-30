import re
from pathlib import Path
from .SQLiteAdapter import SQLiteAdapter
from .TikzCodec import TikzCodec

class VisualTikzImporter:
    """Import simple tabular ER drawings as a NEW schema, never an exact roundtrip."""
    NODE=re.compile(r'\\node\s*(?:\[[^\]]*\])?\s*\(([\w-]+)\)\s*(?:at\s*\([^)]*\))?\s*\{\s*\\begin\{tabular\}\{p\{[^}]+\}\}\s*(.*?)\s*\\end\{tabular\}\s*\}\s*;',re.S)
    EDGE=re.compile(r'\\draw\s*\[[^\]]*\]\s*\(([\w-]+)(?:\.[\w ]+)?\)\s*(?:--|edge\s*\[[^\]]*\])\s*node(?:\[[^\]]*\])?\s*\{(.*?)\}\s*\(([\w-]+)(?:\.[\w ]+)?\)\s*;',re.S)
    SPLIT=re.compile(r'\s*\\\\\s*\\hline\s*')

    @classmethod
    def unescape(cls,text):
        for raw,encoded in sorted(TikzCodec.ESCAPES.items(),key=lambda x:-len(x[1])):
            text=text.replace(encoded,raw)
        return text.strip()

    @classmethod
    def load(cls,path):
        text=Path(path).read_text(encoding='utf-8')
        q=SQLiteAdapter.quote
        tables={}
        for node,body in cls.NODE.findall(text):
            rows=cls.SPLIT.split(body)
            title=re.fullmatch(r'\\textbf\{(.*)\}',rows[0].strip(),re.S)
            if not title: raise ValueError('Table header must be a textbf title')
            table=cls.unescape(title.group(1))
            if node in tables or any(t['name'].casefold()==table.casefold() for t in tables.values()):
                raise ValueError('Duplicate table')
            fields=[]; indexes=[]
            for row in rows[1:]:
                row=cls.unescape(row)
                idx=re.fullmatch(r'(IDX|UQ) (.+?) \((.*)\)',row)
                if idx:
                    kind,name,cols=idx.groups()
                    indexes.append((kind,name,[x.strip() for x in cols.split(',')]))
                    continue
                m=re.fullmatch(r'(.*?)\s+:\s*(.*)',row)
                if not m: raise ValueError('Unsupported field row: '+row)
                name,datatype=m.groups()
                pk=name.startswith('PK ')
                if pk: name=name[3:]
                fk=name.startswith('FK ')
                if fk: name=name[3:]
                fields.append(dict(name=name,type=SQLiteAdapter.datatype(datatype) if datatype else '',pk=pk,fk=fk))
            if not fields or len({f['name'].casefold() for f in fields})!=len(fields):
                raise ValueError('Missing or duplicate fields')
            if sum(f['pk'] for f in fields)>1:
                raise ValueError('Composite PK order cannot be inferred from a visual diagram; use metadata')
            tables[node]=dict(name=table,fields=fields,indexes=indexes,refs={})
        if not tables: raise ValueError('No supported tabular TikZ table found')
        if len(re.findall(r'\\node\b',text))!=len(tables):
            raise ValueError('Unsupported node syntax present; import would omit information')
        pairs=set()
        for source,label,target in cls.EDGE.findall(text):
            if source not in tables or target not in tables:
                raise ValueError('Unknown relationship endpoint')
            if (source,target) in pairs:
                raise ValueError('Multiple relationships between the same tables may be composite; use metadata')
            pairs.add((source,target))
            label=cls.unescape(label.replace(r'$\to$','→'))
            if ' → ' not in label: raise ValueError('Relationship must be labelled source → target')
            field,parent=label.split(' → ',1)
            local=tables[source]; remote=tables[target]
            if field not in {f['name'] for f in local['fields']}:
                raise ValueError('Unknown source field '+field)
            if parent=='PK':
                keys=[f['name'] for f in remote['fields'] if f['pk']]
                if len(keys)!=1: raise ValueError('Ambiguous target primary key')
                parent=keys[0]
            if parent not in {f['name'] for f in remote['fields']} or field in local['refs']:
                raise ValueError('Ambiguous relationship')
            local['refs'][field]=(remote['name'],parent)
        if len(re.findall(r'\\draw\b',text))!=len(pairs):
            raise ValueError('Unsupported or ambiguous relationship drawing')
        ddl=[]; index_ddl=[]
        for t in tables.values():
            parts=[]
            for f in t['fields']:
                if f['fk'] != (f['name'] in t['refs']):
                    raise ValueError('Foreign-key label and drawing disagree')
                part=q(f['name'])+(' '+f['type'] if f['type'] else '')
                if f['pk']: part+=' PRIMARY KEY'
                if f['fk']:
                    target,col=t['refs'][f['name']]
                    part+=' REFERENCES '+q(target)+' ('+q(col)+')'
                parts.append(part)
            for kind,name,columns in t['indexes']:
                if not columns or not set(columns)<={f['name'] for f in t['fields']}:
                    raise ValueError('Expression/ambiguous index requires metadata')
                cols=', '.join(map(q,columns))
                if name.startswith('sqlite_autoindex_'):
                    if kind!='UQ': raise ValueError('Invalid implicit index')
                    if columns != [f['name'] for f in t['fields'] if f['pk']]:
                        parts.append('UNIQUE ('+cols+')')
                else:
                    index_ddl.append('CREATE '+('UNIQUE ' if kind=='UQ' else '')+'INDEX '+q(name)+' ON '+q(t['name'])+' ('+cols+')')
            ddl.append('CREATE TABLE '+q(t['name'])+' ('+', '.join(parts)+')')
        adapter=SQLiteAdapter(ddl=ddl+index_ddl)
        try:
            adapter.connection.execute('PRAGMA foreign_key_check').fetchall()
        except Exception:
            adapter.close(); raise
        return adapter
