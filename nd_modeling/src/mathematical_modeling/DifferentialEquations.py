from ..core.GraphModel import GraphModel

class DifferentialEquations(GraphModel):
    NODE_TYPES = ["Variable","Equation","Parameter","Initial Condition"]
    EDGE_TYPES = ["Depends On","Defines"]
