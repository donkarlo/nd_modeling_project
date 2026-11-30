from ..core.GraphModel import GraphModel

class DynamicSystems(GraphModel):
    NODE_TYPES = ["State","Input","Output","Equation","Parameter"]
    EDGE_TYPES = ["Dynamics","Feedback","Dependency"]
