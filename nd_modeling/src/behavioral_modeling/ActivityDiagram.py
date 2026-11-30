from ..core.GraphModel import GraphModel

class ActivityDiagram(GraphModel):
    NODE_TYPES = ["Initial","Action","Decision","Merge","Fork","Join","Final"]
    EDGE_TYPES = ["Control Flow","Object Flow"]
