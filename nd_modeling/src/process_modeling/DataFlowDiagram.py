from ..core.GraphModel import GraphModel

class DataFlowDiagram(GraphModel):
    NODE_TYPES = ["External Entity","Process","Data Store"]
    EDGE_TYPES = ["Data Flow"]
