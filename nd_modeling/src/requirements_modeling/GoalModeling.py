from ..core.GraphModel import GraphModel

class GoalModeling(GraphModel):
    NODE_TYPES = ["Goal","Soft Goal","Task","Actor"]
    EDGE_TYPES = ["AND","OR","Contribution","Dependency"]
