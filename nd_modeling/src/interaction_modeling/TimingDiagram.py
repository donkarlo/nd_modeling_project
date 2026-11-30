from ..core.GraphModel import GraphModel

class TimingDiagram(GraphModel):
    NODE_TYPES = ["Lifeline","State","Time Event"]
    EDGE_TYPES = ["Transition","Message"]
