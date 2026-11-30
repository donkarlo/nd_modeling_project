from ..core.GraphModel import GraphModel

class StateMachineDiagram(GraphModel):
    NODE_TYPES = ["Initial","State","Composite State","Choice","Final"]
    EDGE_TYPES = ["Transition"]
