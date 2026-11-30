from ..core.GraphModel import GraphModel

class KnowledgeGraph(GraphModel):
    NODE_TYPES = ["Entity","Literal","Concept"]
    EDGE_TYPES = ["Relation","Type","Property"]
