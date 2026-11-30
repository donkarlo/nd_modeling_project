from ..core.GraphModel import GraphModel

class SequenceDiagram(GraphModel):
    NODE_TYPES = ["Lifeline","Activation","Interaction Fragment"]
    EDGE_TYPES = ["Message","Return","Async Message","Create","Destroy"]
