from ..core.GraphModel import GraphModel

class ObjectDiagram(GraphModel):
    NODE_TYPES = ["Object","Link Object"]
    EDGE_TYPES = ["Link","Dependency"]
