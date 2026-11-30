from ..core.GraphModel import GraphModel

class CommunicationDiagram(GraphModel):
    NODE_TYPES = ["Object","Actor"]
    EDGE_TYPES = ["Message","Link"]
