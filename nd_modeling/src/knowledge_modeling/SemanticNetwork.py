from ..core.GraphModel import GraphModel

class SemanticNetwork(GraphModel):
    NODE_TYPES = ["Concept","Instance","Attribute"]
    EDGE_TYPES = ["Is A","Part Of","Has Property","Relation"]
