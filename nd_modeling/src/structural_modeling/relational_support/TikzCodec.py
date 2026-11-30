import json
import os
import tempfile
from pathlib import Path
from .AutoLayout import AutoLayout

class TikzCodec:
    MARKER = '% ND_MODELING_SCHEMA_V1 '
    ESCAPES = {'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}

    @classmethod
    def escape(cls, value):
        return ''.join(cls.ESCAPES.get(c,c) for c in str(value).replace('\n',' '))

    @classmethod
    def save(cls, path, snapshot, baseline, operations):
        path = Path(path)
        metadata = dict(snapshot=snapshot, baseline=baseline, operations=operations)
        lines = [r'\documentclass[tikz,border=10pt]{standalone}',
                 r'\usepackage{fontspec}',r'\usetikzlibrary{arrows.meta,positioning}',
                 cls.MARKER+json.dumps(metadata,ensure_ascii=True,separators=(',',':')),
                 r'\begin{document}',r'\begin{tikzpicture}[x=1pt,y=-1pt,font=\small,>=Stealth]']
        tables = snapshot['tables']
        positions = AutoLayout.arrange(tables)
        ids = {t['name']:f't{i}' for i,t in enumerate(tables)}
        for t in tables:
            name = t['name']; x,y = positions[name]; node = ids[name]
            rows = [r'\textbf{'+cls.escape(name)+'}']
            fk_names = {f['from'] for f in t['foreign_keys']}
            for f in t['fields']:
                prefix = ('PK ' if f['pk'] else '')+('FK ' if f['name'] in fk_names else '')
                rows.append(cls.escape(prefix+f['name']+' : '+f['type']))
            for i in t['indexes']:
                fields = ', '.join(str(c['name'] or 'expression') for c in i['columns'] if c['key'])
                rows.append(cls.escape(('UQ ' if i['unique'] else 'IDX ')+i['name']+' ('+fields+')'))
            body = r' \\ \hline '.join(rows)
            lines.append(fr'\node[draw,anchor=north west,inner sep=0pt] ({node}) at ({x},{y}) {{\begin{{tabular}}{{p{{310pt}}}} {body} \end{{tabular}}}};')
        for t in tables:
            for f in t['foreign_keys']:
                if f['table'] in ids:
                    a,b=ids[t['name']],ids[f['table']]
                    label=cls.escape(f["from"]+' → '+str(f["to"] or 'PK')).replace('→',r'$\to$')
                    if a==b:
                        lines.append(fr'\draw[->] ({a}.east) edge[loop right] node[right,font=\tiny] {{{label}}} ({b}.east);')
                    else:
                        lines.append(fr'\draw[->] ({a}.west) -- node[above,sloped,font=\tiny] {{{label}}} ({b}.east);')
        lines.extend([r'\end{tikzpicture}',r'\end{document}',''])
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,delete=False) as out:
            temp=Path(out.name)
            out.write('\n'.join(lines))
        try:
            os.replace(temp,path)
        finally:
            temp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        with Path(path).open(encoding='utf-8') as stream:
            for line in stream:
                if line.startswith(cls.MARKER):
                    data=json.loads(line[len(cls.MARKER):])
                    if not all(k in data for k in ('snapshot','baseline','operations')):
                        raise ValueError('Incomplete schema metadata')
                    return data
        raise ValueError('Only TikZ files exported by ND Modeling are supported.')
