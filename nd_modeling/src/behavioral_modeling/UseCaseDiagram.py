from ..core.GraphModel import GraphModel

class UseCaseDiagram(GraphModel):
    NODE_TYPES = ["Actor","Use Case","System"]
    EDGE_TYPES = ["Association","Include","Extend","Generalization"]
