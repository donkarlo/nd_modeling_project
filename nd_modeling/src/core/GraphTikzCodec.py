import json

class GraphTikzCodec:
    @classmethod
    def save(cls,model,path):
        from ..structural_modeling.relational_support.TikzCodec import TikzCodec
        esc=TikzCodec.escape
        ids={n:'n'+str(i) for i,n in enumerate(model.nodes)}
        lines=[r'\documentclass[tikz,border=10pt]{standalone}',r'\usepackage{fontspec}',r'\usetikzlibrary{arrows.meta,shapes.geometric}',model.MARKER+json.dumps(model.snapshot(),ensure_ascii=True),r'\begin{document}',r'\begin{tikzpicture}[x=1pt,y=-1pt,>=Stealth,font=\small]']
        for id,(x,y) in model.layout().items():
            n=model.nodes[id]
            shape='rectangle'
            if n['kind'] in ('Decision','Gateway','Choice','Relationship'): shape='diamond'
            elif n['kind'] in ('Place','Initial','Final','Start Event','End Event','Use Case'): shape='ellipse'
            label=r'\textbf{'+esc(n['name'])+'}'+r'\\{\footnotesize '+esc(n['kind'])+'}'
            if n['details']: label+=r'\\'+esc(n['details'])
            lines.append(fr'\node[draw,rounded corners=2pt,{shape},align=center,text width=180pt,minimum height=48pt] ({ids[id]}) at ({x},{y}) {{{label}}};')
        for e in model.edges.values():
            a,b=ids[e['source']],ids[e['target']]
            label=esc(e['kind']+(': '+e['label'] if e['label'] else ''))
            option='loop above' if a==b else 'bend left=12'
            lines.append(fr'\draw[->] ({a}) edge[{option}] node[above,sloped,font=\scriptsize] {{{label}}} ({b});')
        lines.extend([r'\end{tikzpicture}',r'\end{document}',''])
        model.atomic_write(path,'\n'.join(lines))
