from ..core.GraphModel import GraphModel

class InteractionOverviewDiagram(GraphModel):
    NODE_TYPES = ["Initial","Interaction","Decision","Fork","Join","Final"]
    EDGE_TYPES = ["Control Flow"]
