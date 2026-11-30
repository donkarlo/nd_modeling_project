from ..core.GraphModel import GraphModel

class ERDiagram(GraphModel):
    NODE_TYPES = ["Entity","Weak Entity","Attribute","Relationship"]
    EDGE_TYPES = ["Association","Identifying Relationship","ISA"]
