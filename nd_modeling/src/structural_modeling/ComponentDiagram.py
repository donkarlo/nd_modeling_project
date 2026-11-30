from ..core.GraphModel import GraphModel

class ComponentDiagram(GraphModel):
    NODE_TYPES = ["Component","Interface","Port"]
    EDGE_TYPES = ["Dependency","Realization","Assembly"]
