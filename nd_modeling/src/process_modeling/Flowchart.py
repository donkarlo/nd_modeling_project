from ..core.GraphModel import GraphModel

class Flowchart(GraphModel):
    NODE_TYPES = ["Start","Process","Decision","Input/Output","End"]
    EDGE_TYPES = ["Flow"]
