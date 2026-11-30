from ..core.GraphModel import GraphModel

class FeatureModeling(GraphModel):
    NODE_TYPES = ["Feature","Root Feature","Feature Group"]
    EDGE_TYPES = ["Mandatory","Optional","Alternative","OR","Requires","Excludes"]
