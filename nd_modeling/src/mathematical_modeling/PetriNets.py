from ..core.GraphModel import GraphModel

class PetriNets(GraphModel):
    NODE_TYPES = ["Place","Transition"]
    EDGE_TYPES = ["Arc","Inhibitor Arc"]
