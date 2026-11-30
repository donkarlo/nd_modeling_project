from ..core.GraphModel import GraphModel

class ConceptMap(GraphModel):
    NODE_TYPES = ["Concept","Example"]
    EDGE_TYPES = ["Relation","Includes","Causes"]
