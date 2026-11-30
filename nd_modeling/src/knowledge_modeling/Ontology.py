from ..core.GraphModel import GraphModel

class Ontology(GraphModel):
    NODE_TYPES = ["Class","Individual","Property","Literal"]
    EDGE_TYPES = ["SubClassOf","InstanceOf","Property","Equivalent To"]
