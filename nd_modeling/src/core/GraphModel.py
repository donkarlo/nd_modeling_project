import json
import uuid
import os
import tempfile
from pathlib import Path

class GraphModel:
    NODE_TYPES=('Node',)
    EDGE_TYPES=('Relation',)
    MARKER='% ND_GRAPH_V1 '

    def __init__(self):
        self.nodes={}
        self.edges={}
        self.path=None

    def add_node(self,kind,name,details=''):
        if kind not in self.NODE_TYPES or not name.strip(): raise ValueError('Invalid node')
        id=uuid.uuid4().hex
        self.nodes[id]=dict(id=id,kind=kind,name=name,details=details)
        return id

    def add_edge(self,source,target,kind,label=''):
        if source not in self.nodes or target not in self.nodes or kind not in self.EDGE_TYPES:
            raise ValueError('Invalid relationship')
        if type(self).__name__=='PetriNets' and self.nodes[source]['kind']==self.nodes[target]['kind']:
            raise ValueError('Petri net arcs must connect a place and transition')
        id=uuid.uuid4().hex
        self.edges[id]=dict(id=id,source=source,target=target,kind=kind,label=label)
        return id

    def remove_node(self,id):
        del self.nodes[id]
        self.edges={k:e for k,e in self.edges.items() if id not in (e['source'],e['target'])}

    def remove_edge(self,id):
        del self.edges[id]

    def snapshot(self):
        return dict(version=1,model=type(self).__name__,nodes=list(self.nodes.values()),edges=list(self.edges.values()))

    def restore(self,data):
        if data['version']!=1 or data['model']!=type(self).__name__:
            raise ValueError('Document belongs to another diagram type')
        nodes={n['id']:n for n in data['nodes']}
        edges={e['id']:e for e in data['edges']}
        if len(nodes)!=len(data['nodes']) or len(edges)!=len(data['edges']): raise ValueError('Duplicate ID')
        for n in nodes.values():
            if n['kind'] not in self.NODE_TYPES or not isinstance(n['name'],str) or not n['name'].strip() or not isinstance(n['details'],str):
                raise ValueError('Invalid node')
        for e in edges.values():
            if e['source'] not in nodes or e['target'] not in nodes or e['kind'] not in self.EDGE_TYPES or not isinstance(e['label'],str):
                raise ValueError('Invalid edge')
            if type(self).__name__=='PetriNets' and nodes[e['source']]['kind']==nodes[e['target']]['kind']:
                raise ValueError('Invalid Petri net arc')
        self.nodes,self.edges=nodes,edges

    def layout(self):
        # Dependency layout with deterministic SCC handling, using NetworkX.
        import networkx as nx
        graph=nx.DiGraph()
        graph.add_nodes_from(self.nodes)
        graph.add_edges_from((e['source'],e['target']) for e in self.edges.values())
        if not graph: return {}
        condensed=nx.condensation(graph)
        positions={}
        for x,layer in enumerate(nx.topological_generations(condensed)):
            y=0
            for group in layer:
                for n in sorted(condensed.nodes[group]['members']):
                    positions[n]=(x*330,y*145)
                    y+=1
        return positions

    @staticmethod
    def atomic_write(path,text):
        path=Path(path)
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,delete=False) as out:
            temp=Path(out.name); out.write(text)
        try: os.replace(temp,path)
        finally: temp.unlink(missing_ok=True)

    def save(self,path):
        path=Path(path)
        if path.suffix.lower() in ('.tex','.tikz'):
            self.export_tikz(path)
        else:
            self.atomic_write(path,json.dumps(self.snapshot(),ensure_ascii=False,indent=2))
        self.path=path

    @classmethod
    def read(cls,path):
        text=Path(path).read_text(encoding='utf-8')
        if Path(path).suffix.lower() in ('.tex','.tikz'):
            line=next((x for x in text.splitlines() if x.startswith(cls.MARKER)),None)
            if line is None: raise ValueError('Missing ND graph metadata')
            return json.loads(line[len(cls.MARKER):])
        return json.loads(text)

    def load(self,path):
        self.restore(self.read(path))
        self.path=Path(path)

    def autosave(self):
        if self.path: self.save(self.path)

    def export_tikz(self,path):
        from .GraphTikzCodec import GraphTikzCodec
        GraphTikzCodec.save(self,path)
