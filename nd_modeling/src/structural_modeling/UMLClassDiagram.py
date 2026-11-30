from ..core.GraphModel import GraphModel

class UMLClassDiagram(GraphModel):
    NODE_TYPES = ["Class","Interface","Enumeration","Abstract Class"]
    EDGE_TYPES = ["Association","Aggregation","Composition","Generalization","Realization","Dependency"]
