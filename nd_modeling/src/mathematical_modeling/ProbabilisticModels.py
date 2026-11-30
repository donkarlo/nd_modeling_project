from ..core.GraphModel import GraphModel

class ProbabilisticModels(GraphModel):
    NODE_TYPES = ["Random Variable","Observed Variable","Factor","Distribution"]
    EDGE_TYPES = ["Conditional Dependency","Factor Link"]
